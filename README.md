# esphome-opentherm-controller

An OpenTherm thermostat and gateway for gas boilers, designed by [endurance71](https://github.com/endurance71): an original ESP32 board (JLCPCB-assembled), ESPHome and Home Assistant on top.

It goes further than turning the boiler on and off. The ESP32 sets the **flow temperature** continuously from a **weather curve** with a slow **room correction**, so a condensing boiler runs long, at a low flame and with a cool return. That is where condensing boilers save gas.

> **Status: work in progress, not field-tested yet.**
> - The board passes ERC and DRC, and its levels are checked against the OpenTherm spec (`hardware/design_calc.py`). It has not been manufactured yet.
> - The ESPHome configs compiled (ESPHome 2026.10.2) before the move to the new board. The new pins and the board package (`gateway-board.yaml`) have not been run through `esphome config` yet.
> - The first target boiler (ACV ILEA 18/25) is not yet confirmed to speak OpenTherm on its thermostat input.
>
> Results will be added under [`boilers/`](boilers/).

## What's inside

```
hardware/
  README.md                 the board: how it works, GPIO map, ordering at JLCPCB, cost, assembly
  design_calc.py            component values checked against the OpenTherm v2.2 spec
  kicad/                    KiCad 10 project generated from circuit.py, Gerbers + BOM/CPL in kicad/fab/
firmware/esphome/
  gateway-board.yaml        board peripherals (on/off output, 1-Wire, I2C for the display, status LED), included by both configs
  gateway-display.yaml      optional OLED page for the display version
  opentherm-diagnostic.yaml first test: reads everything, central heating starts OFF
  opentherm-weather-curve.yaml  target: weather curve + room P/I correction
  secrets.example.yaml
firmware/arduino/OpenThermScanner/
  OpenThermScanner.ino      deep scan of data IDs 1–255, safe write tests, TSP/FHB, web report
docs/
  control-plan.html         interactive control plan with a curve calculator
boilers/
  acv-ilea/                 notes for ACV ILEA (Atlantic Naia 2 platform)
```

Docs, firmware comments and Home Assistant entity names are in English. Open the HTML pages from a local clone, or with any static HTML preview.

## Hardware

![OpenTherm Gateway PCB](hardware/kicad/img/perspective.png)

The gateway board is an original design ([hardware/README.md](hardware/README.md)):

- **Boiler port (J1):** an OpenTherm master, galvanically isolated by two optocouplers, polarity-free.
  - A CJ431 precision clamp sends (16.7 V active, about 6 V idle).
  - A shunt and a comparator receive, with a 13 mA threshold and hysteresis.
- **Thermostat port (J2):** an OpenTherm slave (a 24 V switched current sink) for the existing room thermostat in gateway mode.
- **On/off output (J3):** a solid-state relay, as a fallback for boilers without OpenTherm.
- **1-Wire (J4)** for DS18B20 pipe sensors (any number on one bus), a **WS2812B** status LED.
- **Optional 0.96" OLED and a push button** in the enclosure, on Dupont cables to 2.54 mm pin headers (J6 DISPLAY, J7 BUTTON). With or without them, the board, Gerbers and JLCPCB BOM are the same.
- **ESP32 D1 mini** plugged into two 1×10 female pin headers (2.54 mm), so you can swap or reflash it off the board. Its USB powers the board.
- **Assembly and cost:**
  - JLCPCB places all SMD parts; you solder the connectors and the two female headers, and plug the module in.
  - About 135–160 PLN per complete gateway when ordering two. The breakdown is in the hardware README.

GPIOs: OpenTherm RX `GPIO23`, TX `GPIO26`. The full map is in [hardware/README.md](hardware/README.md).

## Firmware

1. **Diagnostic** (`opentherm-diagnostic.yaml`).
   - Exposes every sensor of ESPHome's `opentherm` component and logs the boiler's response type for each data ID.
   - Central heating starts **off** and domestic hot water stays on. Only the flow setpoint (ID 1) is written.
   - Do not leave it on the boiler permanently.
2. **Scan** (optional, Arduino).
   - Shows which data IDs the boiler answers and which writes it accepts.
   - Afterwards, delete the sensors your boiler does not support from the target config.
3. **Target** (`opentherm-weather-curve.yaml`). Every 30 s:

   ```
   curve      = target + slope × (target − outdoor) + offset
   correction = P × (target − room) + I        (slow integral, ±5 K)
   TSet       = clamp(curve + correction, min, max, 20–60 °C, boiler max CH setpoint)
   ```

   - The flow temperature rises at a limited rate and drops immediately.
   - Central heating stays enabled for the whole heating season. The ESP only turns it off above a summer threshold, or when the room is more than 1 K over target for 15 min.
   - Inputs come from Home Assistant: outdoor temperature, room temperature and the `temperature` attribute of a `climate` entity. Set them in `substitutions`.
   - The curve parameters are `number` entities that you can tune from Home Assistant.
   - **Without Home Assistant** the ESP does not reboot (`reboot_timeout: 0s`). After 10 minutes it keeps heating on the curve with the last known target. The outdoor temperature falls back to the boiler's sensor (ID 27), then to 0 °C.
   - The template switch "Central heating" is meant as the `heater` of an HA `generic_thermostat` with a wide hysteresis, which acts only as a safety cut-off.

Copy `secrets.example.yaml` to `secrets.yaml` and fill it in. Both configs use the same device name, so the target config replaces the diagnostic one over OTA.

## Safety rules

- **This drives a gas boiler.** The boiler's own electronics keep handling flame, overheat and pressure safety. The ESP32 is only the thermostat (OpenTherm master).
- The firmware writes **only** the CH flow setpoint (ID 1), within 20–60 °C. The DHW setpoint (ID 56) and max CH setpoint (ID 57) are read-only. The ESPHome configs write nothing else. The scanner additionally sets max modulation (ID 14) to 100 % and writes ID 56/57 back with the values it has just read.
- Connect the BOILER port only to the boiler's low-voltage room-thermostat / OpenTherm terminals. **Never to 230 V.** The same applies to the ON/OFF output (60 V max).
- Before the first test, write down the boiler's current settings and keep the old thermostat or relay wiring ready to put back.

## Compatibility

| Boiler | Status | Notes |
|---|---|---|
| ACV ILEA 18/25 (Atlantic Naia 2 platform) | 🟡 WIP: OpenTherm expected from the manual, not yet tested | [notes](boilers/acv-ilea/README.md) · [wiring diagram](boilers/acv-ilea/wiring.svg) |

Tested another boiler? Add a row, see below.

## Adding a boiler

1. Create `boilers/<brand-model>/README.md` with the terminals, how to confirm OpenTherm on that boiler and the scan results.
2. Note any changes to the configs, such as unsupported sensors or a different `max` for the curve.

Pull requests with results from other boilers are welcome.

## Credits and licenses

- The gateway hardware is an original design for this project, checked against the OpenTherm Protocol Specification v2.2.
- The Arduino scanner has its own OpenTherm driver, written from the same specification.
- Designed by [endurance71](https://github.com/endurance71). Licensed under [CC BY-NC-SA 4.0](LICENSE): free for personal, non-commercial use with attribution; commercial use (manufacturing, selling) needs permission from the author.

Use at your own risk. If in doubt, ask a heating engineer.
