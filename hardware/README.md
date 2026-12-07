# OpenTherm Gateway – hardware v1.0

Designed by [endurance71](https://github.com/endurance71). © 2026 endurance71, [CC BY-NC-SA 4.0](../LICENSE): personal, non-commercial use with attribution; manufacturing or selling needs the author's permission.

An original two-layer board: an isolated OpenTherm **master** port for the boiler, an OpenTherm **slave** port for an existing room thermostat (gateway mode), an on/off output, a 1-Wire connector, a display header and a status LED, around a plug-in **ESP32 D1 mini** in two 1×10 female pin headers. Everything except the module, its headers and the connectors is SMD and assembled by JLCPCB.

![PCB, 3D view](kicad/img/perspective.png)

The OLED display and the push button sit in the 3D-printed enclosure and plug into the board with short cables (J6, J7). The version without a display is the same board with nothing plugged into J6.

| | |
|---|---|
| Board | 92 × 60 mm, 2 layers, 1.6 mm, four M3 holes for an enclosure |
| Power | 5 V from the ESP32 module's USB port, at the bottom edge |
| ESP32 | ESP32 D1 mini in 2 × 1×10 female headers, 2.54 mm, 8.5 mm high. The module sits about 11 mm above the board, its top about 15 mm |
| J1 BOILER | OpenTherm master, galvanically isolated, polarity-free |
| J2 THERMOSTAT | OpenTherm slave for the old room thermostat (hardware ready, firmware: see below) |
| J3 ON/OFF | dry contact, solid-state relay, 60 V / 0.8 A, low voltage only |
| J4 1-WIRE | 3V3 / DQ / GND, for DS18B20 pipe sensors |
| J6 DISPLAY | 1×4 pin header, 2.54 mm, to a 0.96" SSD1306 I2C OLED (128×64) in the enclosure lid. These modules come with the same 2.54 mm pin header, so a 4-wire female–female Dupont cable fits both ends. JP1/JP2 select the module's pin order (default GND, VCC, SCL, SDA; cut and re-bridge for VCC, GND modules), so a straight cable always works |
| J7 BUTTON | 1×2 pin header, 2.54 mm, to a momentary push button in the enclosure (to GND, GPIO36, 10 kΩ pull-up, 1 ms RC debounce). Panel buttons usually come with solder lugs or loose wires: solder or crimp a 2-pin Dupont plug on them |
| D6 | WS2812B status LED |

J1–J4 are pluggable 5.08 / 3.81 mm terminal blocks: the cables go into screw plugs, the plugs go into the board through the enclosure wall. All field connectors are on the left edge, the module's USB is at the bottom edge.

| Top | Bottom |
|---|---|
| ![top](kicad/img/top.png) | ![bottom](kicad/img/bottom.png) |

## How it works

The numbers are checked against the OpenTherm Protocol Specification v2.2 by [`design_calc.py`](design_calc.py). Run it after changing any value; it exits with an error if a level leaves the spec window.

### Boiler port (master PHY, isolated)

The boiler is a current source. The thermostat signals by switching the line voltage, and the boiler answers by switching its current.

- **Input protection:** a 33 V bidirectional TVS (D1), then a Schottky bridge (D2, D3, BAS40-04), so wire polarity does not matter.
- **Voltage clamp (transmit):** a CJ431 shunt regulator (U3) holds the line at about **16.7 V** (spec 15–18 V). When the TX optocoupler U1 conducts, R4 joins the divider and the clamp drops to about **5.8–6.3 V**, the idle level (spec ≤ 7 V). A precise clamp replaces the zener and transistor chain of the usual designs.
- **Current detector (receive):** the whole line current flows through a 22 Ω shunt (R1). Comparator U4 compares the shunt voltage with a fraction of the CJ431 reference. Thresholds are **13.2 mA rising and 12.2 mA falling** (spec 11.5–14.5 mA), set by resistors instead of an LED's forward voltage.
- **RX opto drive:** above the threshold Q1 turns the RX optocoupler U2 on. Its LED current comes from the line and returns through the shunt, so it does not shift the threshold.
- **Power budget:** the comparator runs straight from the clamp. There are no large capacitors on the line, so edges stay within 50 µs. The port takes about 1 mA for itself (spec ≤ 5 mA).
- **Isolation:** the boiler side (top left, no copper pour) meets the ESP32 side only through U1 and U2, across a 5.8 mm gap.

Logic levels match ESPHome's `opentherm` component:

- `out_pin` HIGH = idle (low line voltage).
- `in_pin` HIGH = high boiler current.
- A pull-up keeps the line idle until the ESP32 drives it.

### Thermostat port (slave PHY)

- **Power:** a TPS61040 boost converter makes **23.8 V** from USB 5 V.
- **Transmit:** op-amp U5A and MOSFET Q3 form a current sink for the thermostat loop. GPIO16 switches it between **6.9 mA idle** and **19.6 mA active** (spec 5–9 / 17–23 mA). A pull-up keeps it idle by default.
- **Receive:** U5B compares the thermostat's voltage with **11.5 V** (spec threshold 9.5–12.5 V) and drives GPIO17.
- **Protection:** a 50 mA PTC and a TVS.

### Rest of the board

- **On/off output:** a GAQY212GS photo-MOS relay on GPIO18. Use it for boilers or zones without OpenTherm, or as a fallback if OpenTherm turns out not to work.
- **1-Wire:** GPIO5 with a 4.7 kΩ pull-up.
- **I2C:** GPIO21 / GPIO22 with 4.7 kΩ pull-ups, for the OLED on J6.
- **WS2812B LED:** on GPIO19. It is powered through a diode from 5 V, so the 3.3 V data level is valid.
- **ESP32 antenna:** the module's antenna end (6 mm past pin 1) sits over a board cut-out, with no copper under it on either layer.

### GPIO map (ESP32 D1 mini)

| GPIO | D1 mini pin | Function |
|---|---|---|
| 26 | D0 | OT boiler TX (`out_pin`) |
| 23 | D7 | OT boiler RX (`in_pin`) |
| 16 | D4 | OT thermostat TX |
| 17 | D3 | OT thermostat RX |
| 18 | D5 | on/off output |
| 19 | D6 | status LED |
| 5 | D8 | 1-Wire |
| 21 / 22 | D2 / D1 | I2C SDA / SCL |
| 36 | A0 | enclosure push button (J7) |

The footprint uses the 16 inner D1-mini-compatible pins.

- Check that your module labels them as above, with 3V3 and 5V at the USB end.
- The layout is made for the common ESP32 D1 mini ("MINI32", MH-ET LIVE MiniKit design): 39 × 31 mm, ESP32-WROOM-32, inner rows of 10 pins of which the first 8 are D1-mini compatible (pins 9–10 sit in the sockets but are not connected), antenna end 6.1 mm past pin 1 (measured from vendor photos, ±1 mm). The whole module is over the board, its USB end 0.5 mm past the bottom edge; `MOD_TOP` and `MOD_Y` in `kicad/gen_pcb.py` set this.
- Checked listing (pinout compared against the vendor's pinout image): [AliExpress 1005006863845631](https://pl.aliexpress.com/item/1005006863845631.html), variant "CP2104 drive Type-C". Not suitable: ESP8266 D1 mini (GPIO15 strap is held high by the 1-Wire pull-up, so it does not boot), ESP32-C3 / C3 SuperMini boards (different GPIOs and size).
- An ESP8266 D1 mini does **not** fit this board's GPIO plan.

Firmware:

- [`firmware/esphome/gateway-board.yaml`](../firmware/esphome/gateway-board.yaml) sets up everything except the OpenTherm hub. Both ESPHome configs include it.
- **Display version:** also add [`gateway-display.yaml`](../firmware/esphome/gateway-display.yaml) to `packages:`. It shows flow and return temperature, flame, modulation and Wi-Fi state.

ESPHome's `opentherm` component is master-only, so the thermostat port stays idle with the stock firmware. Gateway mode (thermostat ↔ ESP32 ↔ boiler) needs an external component such as [sakrut/ESPHome-OpenTherm-Gateway](https://github.com/sakrut/ESPHome-OpenTherm-Gateway) (MIT). It is not integrated or tested here yet.

## Files

Everything is generated from [`kicad/circuit.py`](kicad/circuit.py) (parts, nets, LCSC numbers) by scripts. Edit the circuit there, not in KiCad, or your edits are overwritten on the next build.

| File | What |
|---|---|
| `design_calc.py` | component values checked against the OpenTherm spec |
| `kicad/circuit.py`, `kicad/lcsc.py` | the circuit and the JLCPCB part numbers |
| `kicad/opentherm-gateway.kicad_sch` / `.kicad_pcb` / `.kicad_pro` | KiCad 10 project (generated, opens in KiCad) |
| `kicad/gen_schematic.py`, `gen_pcb.py`, `route.py`, `fab_files.py` | generators: schematic, placement, Freerouting autoroute + GND pour, BOM/CPL |
| `kicad/build.sh` | runs everything; `FREEROUTING=/path/to/freerouting-cli ./build.sh` |
| `kicad/fab/opentherm-gateway-gerbers.zip` | **upload to JLCPCB** |
| `kicad/fab/bom-jlcpcb.csv`, `cpl-jlcpcb.csv` | assembly files |
| `kicad/fab/opentherm-gateway-schematic.pdf` | schematic |

Checks on the current files:

- ERC: clean.
- DRC: no errors and no unconnected pads. The remaining warnings are silkscreen clipped at the connector edge.
- The schematic netlist matches `circuit.py`, and the PCB is linked to the schematic.

## Ordering at JLCPCB

1. **PCB:** upload `fab/opentherm-gateway-gerbers.zip`. Keep the defaults: 2 layers, 1.6 mm, 5 pcs, any colour.
2. **PCB Assembly:** Economic, top side. Pick one BOM/CPL pair:
   - **Series** (`bom-jlcpcb.csv`, `cpl-jlcpcb.csv`): JLCPCB places all 71 parts. Four of them are Extended parts with a $3 loading fee each, per order (≈ 50 PLN per order, ≈ 2.5 PLN per board at 20 boards).
   - **Prototype** (`bom-jlcpcb-prototype.csv`, `cpl-jlcpcb-prototype.csv`): JLCPCB places 67 parts with no loading fees. You hand-solder the four Extended parts:

     | Ref | Part | LCSC | Package |
     |---|---|---|---|
     | F1 | PTC fuse 50 mA, 60 V (JK-nSMD005/60V) | C2830235 | 1206 |
     | L1 | 22 µH power inductor (SWPA4030S220MT) | C83472 | 4 × 4 mm |
     | U7 | photo-MOS relay GAQY212GS (AQY212GS) | C7435107 | SOP-4, 2.54 mm |
     | D6 | WS2812B RGB LED (XL-5050RGBC-2812B) | C2843785 | PLCC4 5050 |

     For 2–10 boards this is cheaper; for a series it isn't worth your time.
3. **Placement preview:** check the orientation of every part before paying. KiCad and JLCPCB rotation conventions differ for some packages; rotate in the preview where needed. Check especially:
   - U1–U7: pin 1 dot
   - D1–D7: cathode band; D6 is the LED corner marker
   - Q1–Q4 and L1
4. **Not assembled, solder these yourself:**
   - 2 × female pin header 1×10, 2.54 mm, 8.5 mm high (many ESP32 D1 mini come with them; otherwise any 1×40 strip cut to length)
   - J1–J3: pluggable header 2EDGRC-5.08-2P, LCSC C3697, plus plug 2EDGK-5.08-2P, C71370
   - J4: header 15EDGRC-3.81-3P, C8406, plus plug C8413
   - J6 DISPLAY and J7 BUTTON: male pin header 2.54 mm, 1×4 and 1×2 (cut from any 1×40 strip). The board has only the holes; nothing is placed by JLCPCB
   - in the enclosure: a 0.96" SSD1306 I2C OLED module and a momentary push button, each on a female–female Dupont cable. Check the OLED's pin order and set JP1/JP2 to match.

You can add the connectors to the same JLCPCB order as loose LCSC parts, or buy them at TME.

Before ordering, check the part classes in the JLCPCB BOM step. Promo-Extended status can change; a part that turns Extended adds $3.

## Cost estimate (December 2026, shipped to Poland, 1 USD = 4.08 PLN)

| Item | USD |
|---|---|
| 5 PCBs (92 × 60 mm, ≤ 100 × 100 tier), lead-free HASL | ≈ 5.10 |
| Economic PCBA setup + stencil | 9.71 |
| 166 SMD joints × 2 boards | 0.53 |
| 4 Extended part types (PTC, inductor, photo-MOS, WS2812B) × $3.07 | 12.28 |
| Parts for 2 boards (≈ $2.90 each) + JLC attrition / minimum quantities | ≈ 9 |
| Shipping (Global Direct Line) | ≈ 3 |
| **Subtotal** | **≈ 39.6** |
| + VAT 23 % | ≈ 48.7 (≈ 199 PLN) |
| + EU €3 duty and €2 handling on parcels ≤ €150 (since 2026) | ≈ 22 PLN |

| Per order of 2 complete gateways | PLN |
|---|---|
| JLCPCB: 2 assembled + 3 bare boards | ≈ 221 |
| 2 × ESP32 D1 mini (AliExpress ≈ 18–26 PLN, Polish shops ≈ 36 PLN) + 4 × 1×10 female headers (≈ 1 PLN each) | 34–76 |
| Connectors and plugs for 2 boards, J1–J4 (LCSC with the order, or TME + shipping) | 10–27 |
| Display version: 0.96" SSD1306 I2C OLED + push button + Dupont cables, per gateway | ≈ 15–25 |
| **Total for 2 gateways** | **≈ 270–320 (≈ 135–160 per gateway)** |

These are estimates from the published price lists. JLCPCB shows the exact price after the BOM/CPL upload.

The biggest single item is the four Extended loading fees ($12). Leaving out the WS2812B saves about $3.

## Assembly (your part)

1. **Connectors:** solder J1–J4 from the top. They are the tallest parts, and the board rests on them.
2. **ESP32 module:**
   - Solder the two 1×10 female headers into this board from the top. To keep them straight, plug them onto the module's male headers first, put the whole stack on the board and solder the board side.
   - Solder the male headers into the module (inner D1-mini rows, short side into the module) if it came without them.
   - Plug the module in with the USB end at the bottom board edge. Check the orientation against the silkscreen labels (3V3 and 5V at the USB end) before powering up: a module plugged in rotated by 180° gets the board's 5 V on its RST pin.
   - The enclosure needs room for the module's height (top about 15 mm above the board) and a USB cut-out about 11–14 mm above the board.
3. **Check before the first power-up:** with a multimeter, J1 must have no continuity to GND or to J2.
4. **First power-up:** connect USB with nothing on J1–J4. Flash `firmware/esphome/opentherm-diagnostic.yaml`. Expected:
   - the status LED appears in Home Assistant
   - J2 measures about 23–24 V open-circuit
   - J1 stays at 0 V: the boiler port is powered by the boiler
