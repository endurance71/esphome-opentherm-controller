/*
  ot_master.cpp – minimal OpenTherm master driver for ESP32 (Arduino core)

  Original implementation written from the OpenTherm Protocol Specification v2.2.
  (c) 2026 endurance71 - https://github.com/endurance71. CC BY-NC-SA 4.0 (see LICENSE in the repo root).

  Line code: Manchester / Bi-phase-L, 1000 bit/s. Each bit has a transition in its middle:
    '1' = active -> idle,  '0' = idle -> active.
  Frame: start bit '1', 32 data bits MSB first, stop bit '1'.

  Transmit: bit-banged from the calling task with absolute timestamps (esp_timer), so interrupt
  jitter does not accumulate over the 34 ms frame.
  Receive: CHANGE interrupt on the IN pin. Each edge is time-stamped and compared with the last
  mid-bit transition: edges close to it are bit-boundary transitions and are ignored; an edge
  roughly one bit time later is the next mid-bit transition and its direction gives the bit value.
  Every mid-bit transition re-synchronises the decoder.
*/
#include "ot_master.h"

#include <driver/gpio.h>
#include <esp_timer.h>
#include <soc/gpio_reg.h>
#include <soc/soc.h>

// Reads an input pin straight from the GPIO input registers (safe inside an ISR placed in IRAM).
static inline bool IRAM_ATTR readPinFromIsr(uint8_t pin) {
  if (pin < 32) return (REG_READ(GPIO_IN_REG) >> pin) & 1;
  return (REG_READ(GPIO_IN1_REG) >> (pin - 32)) & 1;
}

OtMaster::OtMaster(uint8_t inPin, uint8_t outPin) : inPin_(inPin), outPin_(outPin) {}

void OtMaster::begin() {
  // Idle = OUT HIGH. The pin has an external pull-up; preset the output latch before enabling the driver
  // so the line never sees a low glitch.
  gpio_set_level((gpio_num_t)outPin_, 1);
  pinMode(outPin_, OUTPUT);
  setLineActive(false);

  pinMode(inPin_, INPUT);
  rxState_ = RxState::Off;
  attachInterruptArg(digitalPinToInterrupt(inPin_), onEdgeIsr, this, CHANGE);

  beginMs_ = millis();
  hadConversation_ = false;
}

uint32_t OtMaster::buildFrame(OtMsgType type, uint8_t dataId, uint16_t value) {
  uint32_t frame = ((uint32_t)type & 0x7) << 28  // bits 30..28 message type
                   | (uint32_t)dataId << 16      // bits 23..16 data ID (27..24 spare = 0)
                   | value;                      // bits 15..0 value
  if (__builtin_parity(frame)) frame |= 0x80000000UL;  // bit 31: make the count of ones even
  return frame;
}

void OtMaster::setLineActive(bool active) {
  digitalWrite(outPin_, active ? LOW : HIGH);
}

void OtMaster::waitForBusFree() {
  // At start-up the line must stay idle for a while before the first frame.
  while (millis() - beginMs_ < kStartupIdleMs) delay(1);
  // Pause between the end of one conversation and the next request.
  if (hadConversation_) {
    while (millis() - lastConversationEndMs_ < kInterFrameGapMs) delay(1);
  }
}

void OtMaster::sendFrame(uint32_t frame) {
  int64_t edgeAt = esp_timer_get_time();

  // Bi-phase-L: '1' = first half active, second half idle; '0' = the reverse.
  auto sendBit = [&](bool one) {
    setLineActive(one);
    edgeAt += kHalfBitUs;
    while (esp_timer_get_time() < edgeAt) {
    }
    setLineActive(!one);
    edgeAt += kHalfBitUs;
    while (esp_timer_get_time() < edgeAt) {
    }
  };

  sendBit(true);                                        // start bit
  for (int i = 31; i >= 0; --i) sendBit((frame >> i) & 1);  // data, MSB first
  sendBit(true);                                        // stop bit (ends idle)
  setLineActive(false);
}

OtStatus OtMaster::transact(uint32_t request, uint32_t &response) {
  waitForBusFree();

  portENTER_CRITICAL(&mux_);
  rxState_ = RxState::Off;  // ignore anything the IN pin does while we transmit
  portEXIT_CRITICAL(&mux_);

  sendFrame(request);

  // Arm the receiver.
  portENTER_CRITICAL(&mux_);
  rxFrame_ = 0;
  rxBitCount_ = 0;
  rxState_ = RxState::WaitStart;
  portEXIT_CRITICAL(&mux_);

  const uint32_t armedMs = millis();
  for (;;) {
    RxState s = rxState_;
    if (s == RxState::Done || s == RxState::Error) break;
    uint32_t elapsed = millis() - armedMs;
    bool frameStarted = (s == RxState::Data);
    if (!frameStarted && elapsed > kResponseStartTimeoutMs) break;
    if (elapsed > kResponseHardTimeoutMs) break;
    delay(1);
  }

  // Take the result and stop listening in one step, so the ISR cannot change it under us.
  portENTER_CRITICAL(&mux_);
  RxState finalState = rxState_;
  uint32_t frame = rxFrame_;
  rxState_ = RxState::Off;
  portEXIT_CRITICAL(&mux_);

  lastConversationEndMs_ = millis();
  hadConversation_ = true;

  response = frame;
  switch (finalState) {
    case RxState::Done:
      return parityOk(frame) ? OtStatus::Ok : OtStatus::ParityError;
    case RxState::Data:   // frame began but never finished
    case RxState::Error:
      return OtStatus::FrameError;
    default:              // WaitStart / StartBit: nothing (or only a glitch) arrived
      return OtStatus::Timeout;
  }
}

// ---------------- receive interrupt ----------------

void IRAM_ATTR OtMaster::onEdgeIsr(void *arg) {
  static_cast<OtMaster *>(arg)->handleEdge();
}

void IRAM_ATTR OtMaster::handleEdge() {
  const uint32_t nowUs = (uint32_t)esp_timer_get_time();
  const bool active = readPinFromIsr(inPin_);  // IN HIGH = active (high current)

  portENTER_CRITICAL_ISR(&mux_);
  switch (rxState_) {
    case RxState::WaitStart:
      // The start bit is a '1': the line goes idle -> active at its beginning.
      if (active) {
        rxStartEdgeUs_ = nowUs;
        rxState_ = RxState::StartBit;
      }
      break;

    case RxState::StartBit: {
      uint32_t dt = nowUs - rxStartEdgeUs_;
      if (!active && dt >= kStartHalfMinUs && dt <= kStartHalfMaxUs) {
        // Mid-bit active -> idle of the start bit: synchronised.
        rxLastMidUs_ = nowUs;
        rxBitCount_ = 0;
        rxFrame_ = 0;
        rxState_ = RxState::Data;
      } else if (active) {
        rxStartEdgeUs_ = nowUs;  // another rising edge: treat it as the new candidate start
      } else {
        rxState_ = RxState::WaitStart;  // pulse too short or too long: a glitch, keep waiting
      }
      break;
    }

    case RxState::Data: {
      uint32_t dt = nowUs - rxLastMidUs_;
      if (dt < kBoundaryMaxUs) break;  // transition at a bit boundary: carries no data
      if (dt > kMidBitMaxUs) {         // lost a mid-bit transition
        rxState_ = RxState::Error;
        break;
      }
      rxLastMidUs_ = nowUs;            // re-synchronise on every mid-bit transition
      const bool bitIsOne = !active;   // active -> idle = '1', idle -> active = '0'
      if (rxBitCount_ < 32) {
        rxFrame_ = (rxFrame_ << 1) | (bitIsOne ? 1u : 0u);
        rxBitCount_ = rxBitCount_ + 1;
      } else {
        rxState_ = bitIsOne ? RxState::Done : RxState::Error;  // stop bit must be '1'
      }
      break;
    }

    default:  // Off / Done / Error: ignore edges
      break;
  }
  portEXIT_CRITICAL_ISR(&mux_);
}
