/*
  ot_master.h – minimal OpenTherm master (thermostat side) driver for ESP32 (Arduino core)

  Original implementation written from the OpenTherm Protocol Specification v2.2.
  (c) 2026 endurance71 - https://github.com/endurance71. CC BY-NC-SA 4.0 (see LICENSE in the repo root).

  Physical layer as seen by the ESP32 (adapter board of this project):
    OUT pin HIGH = line idle  (low line voltage)   OUT pin LOW = line active (high voltage)
    IN  pin HIGH = active     (high slave current) IN  pin LOW = idle (low current)

  Usage:
    OtMaster ot(IN_PIN, OUT_PIN);
    ot.begin();
    uint32_t resp;
    OtStatus st = ot.transact(OtMaster::buildFrame(OtMsgType::ReadData, 25, 0), resp);

  transact() blocks: ~34 ms sending + up to ~0.85 s waiting for the boiler's answer.
*/
#pragma once

#include <Arduino.h>

// Message types (bits 30..28 of the frame)
enum class OtMsgType : uint8_t {
  ReadData = 0,       // master -> slave
  WriteData = 1,      // master -> slave
  InvalidData = 2,    // master -> slave
  ReadAck = 4,        // slave -> master
  WriteAck = 5,       // slave -> master
  DataInvalid = 6,    // slave -> master
  UnknownDataId = 7,  // slave -> master
};

// Result of one request/response conversation
enum class OtStatus : uint8_t {
  Ok,           // complete frame received, parity correct
  Timeout,      // no response started within the allowed time
  FrameError,   // Manchester timing error, bad stop bit or frame cut short
  ParityError,  // frame complete but parity bit wrong
};

class OtMaster {
 public:
  OtMaster(uint8_t inPin, uint8_t outPin);

  // Configures the pins, puts the line in idle and attaches the receive interrupt.
  void begin();

  // Sends one request frame and waits for the slave's response.
  // `response` holds the received 32-bit frame when the result is Ok (or ParityError).
  // Enforces the protocol pauses itself: >=1 s idle after begin(), >=100 ms between conversations.
  OtStatus transact(uint32_t request, uint32_t &response);

  // ---- frame helpers ----
  static uint32_t buildFrame(OtMsgType type, uint8_t dataId, uint16_t value);
  static OtMsgType msgType(uint32_t frame) { return (OtMsgType)((frame >> 28) & 0x7); }
  static uint8_t dataId(uint32_t frame) { return (frame >> 16) & 0xFF; }
  static uint16_t dataValue(uint32_t frame) { return frame & 0xFFFF; }
  static bool parityOk(uint32_t frame) { return __builtin_parity(frame) == 0; }  // even parity over 32 bits

 private:
  enum class RxState : uint8_t {
    Off,        // not listening (idle, or we are transmitting)
    WaitStart,  // waiting for the idle->active edge that opens the start bit
    StartBit,   // saw that edge, waiting for the start bit's mid-bit transition
    Data,       // receiving data bits and the stop bit
    Done,       // full frame received
    Error,      // Manchester / stop-bit error
  };

  // Timing (microseconds unless noted)
  static constexpr uint32_t kHalfBitUs = 500;           // 1000 bit/s
  static constexpr uint32_t kStartHalfMinUs = 300;      // start bit: edge -> mid-bit transition
  static constexpr uint32_t kStartHalfMaxUs = 750;
  static constexpr uint32_t kBoundaryMaxUs = 750;       // closer than this to the last mid-bit = bit-boundary edge
  static constexpr uint32_t kMidBitMaxUs = 1250;        // spec 900..1150, plus margin for interrupt latency
  static constexpr uint32_t kResponseStartTimeoutMs = 820;  // spec: slave answers within 800 ms
  static constexpr uint32_t kResponseHardTimeoutMs = 900;   // start limit + one 34 ms frame + margin
  static constexpr uint32_t kInterFrameGapMs = 100;     // pause between conversations
  static constexpr uint32_t kStartupIdleMs = 1000;      // idle line before the first frame

  // Receive interrupt (both are placed in IRAM by IRAM_ATTR on their definitions in ot_master.cpp)
  static void onEdgeIsr(void *arg);
  void handleEdge();

  void setLineActive(bool active);
  void sendFrame(uint32_t frame);
  void waitForBusFree();

  const uint8_t inPin_;
  const uint8_t outPin_;

  // Shared with the ISR
  portMUX_TYPE mux_ = portMUX_INITIALIZER_UNLOCKED;
  volatile RxState rxState_ = RxState::Off;
  volatile uint32_t rxFrame_ = 0;
  volatile uint8_t rxBitCount_ = 0;     // data bits received so far (0..32)
  volatile uint32_t rxStartEdgeUs_ = 0;  // time of the edge that opened the start bit
  volatile uint32_t rxLastMidUs_ = 0;    // time of the last mid-bit transition

  // Task-side only
  uint32_t beginMs_ = 0;
  uint32_t lastConversationEndMs_ = 0;
  bool hadConversation_ = false;
};
