"""OpenTherm gateway: the circuit, as data. Source of truth for the schematic,
the PCB and the BOM (see gen_schematic.py, gen_pcb.py).

Every part: ref -> Part(symbol, value, footprint, lcsc, pins{pin: net}, block, fit)
  fit = 'jlc'  assembled by JLCPCB
        'diy'  through-hole, soldered by hand (connectors, the ESP module)
        'dnp'  footprint only, fitted if you want it
        'pcb'  copper only (solder jumpers)
Values are explained and checked in ../design_calc.py.
"""
from collections import namedtuple

Part = namedtuple('Part', 'symbol value footprint lcsc pins block fit')

R0805 = 'Resistor_SMD:R_0805_2012Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
C1206 = 'Capacitor_SMD:C_1206_3216Metric'
SOT23 = 'Package_TO_SOT_SMD:SOT-23'
PLUG2 = 'Connector_Phoenix_MC_HighVoltage:PhoenixContact_MC_1,5_2-G-5.08_1x02_P5.08mm_Horizontal'
PLUG3 = 'Connector_Phoenix_MC:PhoenixContact_MC_1,5_3-G-3.81_1x03_P3.81mm_Horizontal'

# LCSC numbers of the JLCPCB Basic 0805 passives, filled in by lcsc.py
from lcsc import RES, CAP

def R(value, a, b, block, fp=R0805):
    return Part('Device:R', value, fp, RES[value], {'1': a, '2': b}, block, 'jlc')
def C(value, a, b, block, fp=C0805):
    return Part('Device:C', value, fp, CAP[value], {'1': a, '2': b}, block, 'jlc')

BOILER, THERM, BOOST, ESP, IO = 'Boiler port', 'Thermostat port', '24 V boost', 'ESP32', 'I/O'

PARTS = {
    # ---- Boiler port: OpenTherm master PHY, isolated (BN = local ground) -------------
    'J1':  Part('Connector_Generic:Conn_01x02', 'Boiler OT', PLUG2, 'C3697', {'1': 'BL1', '2': 'BL2'}, BOILER, 'diy'),
    'D1':  Part('Device:D_TVS', 'SMAJ33CA', 'Diode_SMD:D_SMA', 'C19077549', {'1': 'BL1', '2': 'BL2'}, BOILER, 'jlc'),
    'D2':  Part('Diode:BAS40-04', 'BAS40-04', SOT23, 'C7502688', {'3': 'BL1', '1': 'BN', '2': 'BP'}, BOILER, 'jlc'),
    'D3':  Part('Diode:BAS40-04', 'BAS40-04', SOT23, 'C7502688', {'3': 'BL2', '1': 'BN', '2': 'BP'}, BOILER, 'jlc'),
    'R1':  R('22', 'LGND', 'BN', BOILER),                     # line-current shunt
    'U3':  Part('opentherm-gateway:CJ431', 'CJ431', SOT23, 'C3113', {'2': 'BP', '1': 'REF', '3': 'LGND'}, BOILER, 'jlc'),
    'R2':  R('51k', 'BP', 'REF', BOILER),                      # clamp divider: 16 V
    'R3':  R('10k', 'REF', 'LGND', BOILER),
    'R4':  R('10k', 'BP', 'TXC', BOILER),                      # switched in by U1: 5 V (idle)
    'U1':  Part('Isolator:LTV-817S', 'LTV-817S', 'Package_DIP:SMDIP-4_W9.53mm', 'C109227',
                {'1': 'TXLA', '2': 'TXLK', '3': 'REF', '4': 'TXC'}, BOILER, 'jlc'),
    'R5':  R('200k', 'REF', 'CMPN', BOILER),                   # current threshold reference
    'R6':  R('22k', 'CMPN', 'BN', BOILER),
    'R7':  R('10k', 'LGND', 'CMPP', BOILER),                   # shunt voltage, filtered
    'C1':  C('1n', 'CMPP', 'BN', BOILER),
    'R8':  R('470k', 'CMPO', 'CMPP', BOILER),                  # hysteresis
    'R9':  R('1k', 'BP', 'VCMP', BOILER),
    'C2':  C('4.7n', 'VCMP', 'BN', BOILER),
    'U4':  Part('Comparator:LM393', 'LM393', 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm', 'C7955',
                {'8': 'VCMP', '4': 'BN', '3': 'CMPP', '2': 'CMPN', '1': 'CMPO',
                 '5': 'BN', '6': 'CMPN', '7': None}, BOILER, 'jlc'),
    'R10': R('47k', 'BP', 'CMPO', BOILER),
    'Q1':  Part('Transistor_BJT:MMBT3904', 'MMBT3904', SOT23, 'C20526', {'1': 'CMPO', '2': 'LGND', '3': 'RXLK'}, BOILER, 'jlc'),
    'R11': R('1.5k', 'BP', 'RXLA', BOILER),
    'U2':  Part('Isolator:LTV-817S', 'LTV-817S', 'Package_DIP:SMDIP-4_W9.53mm', 'C109227',
                {'1': 'RXLA', '2': 'RXLK', '3': 'OT_RX', '4': '+3V3'}, BOILER, 'jlc'),
    # ESP side of the boiler port
    'R12': R('4.7k', 'OT_RX', 'GND', BOILER),
    'R13': R('330', '+3V3', 'TXLA', BOILER),
    'Q2':  Part('Transistor_FET:AO3400A', 'AO3400A', SOT23, 'C20917', {'1': 'OT_TX', '2': 'GND', '3': 'TXLK'}, BOILER, 'jlc'),
    'R14': R('10k', '+3V3', 'OT_TX', BOILER),                  # idle (low line voltage) until the ESP drives it

    # ---- Thermostat port: OpenTherm slave PHY (switched current sink from 24 V) -------
    'J2':  Part('Connector_Generic:Conn_01x02', 'Thermostat OT', PLUG2, 'C3697', {'1': 'TP', '2': 'TN'}, THERM, 'diy'),
    'F1':  Part('Device:Polyfuse', '50mA', 'Fuse:Fuse_1206_3216Metric', 'C2830235', {'1': '+24V', '2': 'TP'}, THERM, 'jlc'),
    'D4':  Part('Device:D_TVS', 'SMAJ33CA', 'Diode_SMD:D_SMA', 'C19077549', {'1': 'TP', '2': 'TN'}, THERM, 'jlc'),
    'Q3':  Part('Transistor_FET:AO3400A', 'AO3400A', SOT23, 'C20917', {'1': 'TGATE', '2': 'TSNS', '3': 'TN'}, THERM, 'jlc'),
    'R15': R('100', 'TSNS', 'GND', THERM),
    'U5':  Part('Amplifier_Operational:MCP6002-xSN', 'MCP6002', 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm', 'C7377',
                {'8': '+3V3', '4': 'GND', '3': 'TSET', '2': 'TFB', '1': 'TOUT',
                 '5': 'TREF', '6': 'TDIV', '7': 'TRXC'}, THERM, 'jlc'),
    'R16': R('100', 'TOUT', 'TGATE', THERM),
    'R17': R('1k', 'TSNS', 'TFB', THERM),
    'C3':  C('1n', 'TOUT', 'TFB', THERM),
    'R18': R('6.8k', '+3V3', 'TSET', THERM),                   # 20 mA (active)
    'R19': R('10k', 'TSET', 'GND', THERM),
    'R20': R('2.2k', 'TSET', 'TSW', THERM),                    # switched to GND: 7 mA (idle)
    'C4':  C('1n', 'TSET', 'GND', THERM),
    'Q4':  Part('Transistor_FET:AO3400A', 'AO3400A', SOT23, 'C20917', {'1': 'TH_TX', '2': 'GND', '3': 'TSW'}, THERM, 'jlc'),
    'R21': R('10k', '+3V3', 'TH_TX', THERM),                   # idle (low current) until the ESP drives it
    'R22': R('100k', 'TN', 'TDIV', THERM),                     # thermostat voltage sense
    'R23': R('10k', 'TDIV', 'GND', THERM),
    'R24': R('20k', '+3V3', 'TREF', THERM),
    'R25': R('10k', 'TREF', 'GND', THERM),
    'R26': R('1M', 'TRXC', 'TREF', THERM),                     # hysteresis
    'R27': R('1k', 'TRXC', 'TH_RX', THERM),
    'C5':  C('100n', '+3V3', 'GND', THERM),

    # ---- 24 V boost for the thermostat line --------------------------------------------
    'U6':  Part('Regulator_Switching:TPS61040DBV', 'TPS61040', 'Package_TO_SOT_SMD:SOT-23-5', 'C7722',
                {'1': 'SW24', '2': 'GND', '3': 'FB24', '4': '+5V', '5': '+5V'}, BOOST, 'jlc'),
    'L1':  Part('Device:L', '22uH', 'Inductor_SMD:L_Sunlord_SWPA4030S', 'C83472', {'1': '+5V', '2': 'SW24'}, BOOST, 'jlc'),
    'D5':  Part('Device:D_Schottky', 'B5819W', 'Diode_SMD:D_SOD-123', 'C8598', {'1': '+24V', '2': 'SW24'}, BOOST, 'jlc'),
    'R28': R('220k', '+24V', 'FB24', BOOST),
    'R29': R('12k', 'FB24', 'GND', BOOST),
    'C6':  C('22p', '+24V', 'FB24', BOOST),
    'C7':  C('10u', '+5V', 'GND', BOOST),
    'C8':  C('4.7u 50V', '+24V', 'GND', BOOST, C1206),
    'C9':  C('4.7u 50V', '+24V', 'GND', BOOST, C1206),

    # ---- ESP32 D1 mini module --------------------------------------------------------
    'U8':  Part('opentherm-gateway:ESP32_D1_mini', 'ESP32 D1 mini', 'opentherm-gateway:ESP32_D1_mini', None,
                {'RST': None, 'A0': 'IO36', 'D0': 'OT_TX', 'D5': 'SSR', 'D6': 'LED_IO', 'D7': 'OT_RX',
                 'D8': 'OW_IO', '3V3': '+3V3', 'TX': None, 'RX': None, 'D1': 'SCL', 'D2': 'SDA',
                 'D3': 'TH_RX', 'D4': 'TH_TX', 'G': 'GND', '5V': '+5V'}, ESP, 'diy'),
    'C10': C('10u', '+3V3', 'GND', ESP),
    'C11': C('100n', '+3V3', 'GND', ESP),

    # ---- On/off output, 1-Wire, I2C, status LED ----------------------------------------
    'U7':  Part('Relay_SolidState:CPC1017N', 'GAQY212GS', 'Package_SO:SO-4_4.4x4.3mm_P2.54mm', 'C7435107',
                {'1': 'SSRA', '2': 'GND', '3': 'SW1', '4': 'SW2'}, IO, 'jlc'),
    'R30': R('330', 'SSR', 'SSRA', IO),
    'R31': R('100k', 'SSR', 'GND', IO),
    'J3':  Part('Connector_Generic:Conn_01x02', 'On/Off', PLUG2, 'C3697', {'1': 'SW1', '2': 'SW2'}, IO, 'diy'),
    'J4':  Part('Connector_Generic:Conn_01x03', '1-Wire', PLUG3, 'C8406', {'1': '+3V3', '2': 'OW', '3': 'GND'}, IO, 'diy'),
    'R32': R('4.7k', '+3V3', 'OW_IO', IO),
    'R33': R('33', 'OW_IO', 'OW', IO),
    'J5':  Part('Connector_Generic:Conn_01x04', 'Qwiic I2C', 'Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal',
                'C51940130', {'1': 'GND', '2': '+3V3', '3': 'SDA', '4': 'SCL'}, IO, 'jlc'),
    # DISPLAY: cable to a 0.96" SSD1306 I2C OLED (128x64) mounted in the enclosure lid.
    # OLED modules come with GND,VCC,... or VCC,GND,... pin order: JP1/JP2 pick it (default GND,VCC).
    'J6':  Part('Connector_Generic:Conn_01x04', 'DISPLAY', 'Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical',
                'C144395', {'1': 'OLED1', '2': 'OLED2', '3': 'SCL', '4': 'SDA'}, IO, 'diy'),
    # BUTTON: momentary push button in the enclosure (display pages / functions), to GND.
    'J7':  Part('Connector_Generic:Conn_01x02', 'BUTTON', 'Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical',
                'C158012', {'1': 'BTN', '2': 'GND'}, IO, 'diy'),
    'R37': R('10k', '+3V3', 'IO36', IO),                       # GPIO36 has no internal pull-up
    'R38': R('1k', 'BTN', 'IO36', IO),
    'C13': C('100n', 'IO36', 'GND', IO),                       # 1 ms debounce
    'JP1': Part('Jumper:SolderJumper_3_Bridged12', 'OLED pin 1', 'Jumper:SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm',
                None, {'1': 'GND', '2': 'OLED1', '3': '+3V3'}, IO, 'pcb'),
    'JP2': Part('Jumper:SolderJumper_3_Bridged12', 'OLED pin 2', 'Jumper:SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm',
                None, {'1': '+3V3', '2': 'OLED2', '3': 'GND'}, IO, 'pcb'),
    'R34': R('4.7k', '+3V3', 'SDA', IO),
    'R35': R('4.7k', '+3V3', 'SCL', IO),
    'D6':  Part('LED:WS2812B', 'WS2812B', 'LED_SMD:LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm', 'C2843785',
                {'1': 'VLED', '2': None, '3': 'GND', '4': 'LED_DI'}, IO, 'jlc'),
    'D7':  Part('Diode:1N4148W', '1N4148W', 'Diode_SMD:D_SOD-123', 'C81598', {'1': 'VLED', '2': '+5V'}, IO, 'jlc'),
    'C12': C('100n', 'VLED', 'GND', IO),
    'R36': R('33', 'LED_IO', 'LED_DI', IO),
}

# JLCPCB "Extended" parts ($3 loading fee per part type per order). The prototype BOM leaves
# them out and you hand-solder them (all have visible leads/pads: 1206, 4x4 mm, SOP-4, PLCC4, JST-SH).
EXTENDED = ['F1', 'L1', 'U7', 'D6', 'J5']

# nets on the isolated boiler side; everything else shares GND with the ESP32
ISOLATED = {'BL1', 'BL2', 'BP', 'BN', 'LGND', 'REF', 'TXC', 'CMPN', 'CMPP', 'CMPO', 'VCMP', 'RXLA', 'RXLK'}
POWER = {'GND', '+3V3', '+5V', '+24V'}

# GPIO map of the ESP32 D1 mini (inner D1-mini-compatible rows)
GPIO = {'OT_TX': 26, 'OT_RX': 23, 'TH_TX': 16, 'TH_RX': 17, 'SSR': 18, 'LED_IO': 19,
        'OW_IO': 5, 'SDA': 21, 'SCL': 22, 'BUTTON': 36}


def nets():
    out = {}
    for ref, p in PARTS.items():
        for pin, n in p.pins.items():
            if n:
                out.setdefault(n, []).append((ref, pin))
    return out


if __name__ == '__main__':
    bad = {n: v for n, v in nets().items() if len(v) < 2}
    for n, v in sorted(nets().items()):
        print(f'{n:8s} {" ".join(f"{r}.{p}" for r, p in v)}')
    print('single-pin nets:', bad or 'none')
