#!/usr/bin/env python3
"""Write opentherm-gateway.kicad_sch from circuit.py.

Each part is drawn from the KiCad library symbol; every pin gets a short
wire and a net label, and parts are grouped into the functional blocks.
Check it with:  kicad-cli sch erc opentherm-gateway.kicad_sch
"""
import math, os
from sexpr import Sym, dump, find, find_all, pins, symbol
from circuit import PARTS, GPIO

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'opentherm-gateway.kicad_sch')
S = Sym
from schematic_ids import uid, symbol_uuid
ROOT = uid('root')
G = 2.54
def snap(v): return round(v / 1.27) * 1.27
def font(size=1.27, hide=False, justify=None):
    e = [S('effects'), [S('font'), [S('size'), size, size]]]
    if justify: e.append([S('justify')] + [S(j) for j in justify])
    if hide: e.append([S('hide'), S('yes')])
    return e

# ------------------------------------------------------------- custom symbols
def cj431():
    s = symbol('Reference_Voltage:TL431DBZ')
    s[1] = 'opentherm-gateway:CJ431'
    renum = {'1': '2', '2': '1', '3': '3'}            # CJ431 SOT-23: 1 REF, 2 K, 3 A
    for sub in find_all(s, 'symbol'):
        sub[1] = sub[1].replace('TL431DBZ', 'CJ431')
        for p in find_all(sub, 'pin'):
            num = find(p, 'number'); num[1] = renum[num[1]]
    for p in find_all(s, 'property'):
        if p[1] == 'Value': p[2] = 'CJ431'
        if p[1] == 'Datasheet': p[2] = 'https://www.lcsc.com/datasheet/C3113.pdf'
    return s

LEFT = ['RST', 'A0', 'D0', 'D5', 'D6', 'D7', 'D8', '3V3', 'TCK', 'SD3']
RIGHT = ['TX', 'RX', 'D1', 'D2', 'D3', 'D4', 'G', '5V', 'TD0', 'SD0']
PIN_LABEL = {'A0': 'IO36', 'D0': 'IO26', 'D5': 'IO18', 'D6': 'IO19', 'D7': 'IO23', 'D8': 'IO5',
             'D1': 'IO22', 'D2': 'IO21', 'D3': 'IO17', 'D4': 'IO16', 'TX': 'TXD', 'RX': 'RXD',
             'RST': 'RST', '3V3': '3V3', 'G': 'GND', '5V': '5V', 'TCK': 'IO13', 'SD3': 'SD3', 'TD0': 'IO15', 'SD0': 'SD0'}
def module_symbol():
    body = [S('symbol'), 'ESP32_D1_mini_0_1',
            [S('rectangle'), [S('start'), -10.16, 11.43], [S('end'), 10.16, -16.51],
             [S('stroke'), [S('width'), 0.254], [S('type'), S('default')]], [S('fill'), [S('type'), S('background')]]]]
    pinsym = [S('symbol'), 'ESP32_D1_mini_1_1']
    for side, names in ((-1, LEFT), (1, RIGHT)):
        for i, n in enumerate(names):
            typ = {'3V3': 'power_out', '5V': 'power_out', 'G': 'power_in'}.get(n, 'bidirectional')
            label = f'{n}/{PIN_LABEL[n]}' if n.startswith(('D', 'A')) else PIN_LABEL[n]
            pinsym.append([S('pin'), S(typ), S('line'),
                           [S('at'), side * 15.24, 8.89 - i * G, 0 if side < 0 else 180], [S('length'), 5.08],
                           [S('name'), label, font()], [S('number'), n, font()]])
    def p(k, v, y, hide=False):
        return [S('property'), k, v, [S('at'), 0, y, 0], font(hide=hide)]
    return [S('symbol'), 'opentherm-gateway:ESP32_D1_mini', [S('pin_names'), [S('offset'), 1.016]],
            [S('exclude_from_sim'), S('no')], [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
            p('Reference', 'U', 13.97), p('Value', 'ESP32 D1 mini', -13.97),
            p('Footprint', 'opentherm-gateway:ESP32_D1_mini', -16.51, True),
            p('Datasheet', '', -19.05, True),
            p('Description', 'ESP32-WROOM-32 module board, LOLIN D1 mini footprint (inner rows)', -21.59, True),
            body, pinsym]

LIB = {}
def libsym(lib_id):
    if lib_id not in LIB:
        if lib_id == 'opentherm-gateway:CJ431':
            LIB[lib_id] = cj431()
        elif lib_id == 'opentherm-gateway:ESP32_D1_mini':
            LIB[lib_id] = module_symbol()
        else:
            LIB[lib_id] = symbol(lib_id)
    return LIB[lib_id]

# ------------------------------------------------------------------- layout
BLOCKS = [   # (name, x, y, columns, title)
    ('Boiler port', 30, 45, 11, 'BOILER PORT - OpenTherm master PHY, galvanically isolated (left of U1/U2)'),
    ('Thermostat port', 30, 175, 11, 'THERMOSTAT PORT - OpenTherm slave PHY, switched current sink from 24 V'),
    ('24 V boost', 30, 285, 5, '24 V BOOST for the thermostat line'),
    ('ESP32', 200, 285, 3, 'ESP32 D1 MINI'),
    ('I/O', 310, 285, 7, 'ON/OFF OUTPUT, 1-WIRE, DISPLAY, STATUS LED'),
]
DX, DY = 30.48, 27.94

items = []
def label(net, x, y, angle):
    # global labels: the net is called exactly NET (no sheet prefix), as on the PCB
    just = ['left'] if angle in (0, 90) else ['right']
    items.append([S('global_label'), net, [S('shape'), S('passive')], [S('at'), x, y, angle],
                  [S('fields_autoplaced'), S('yes')], font(justify=just), [S('uuid'), uid('lbl', net, x, y)],
                  [S('property'), 'Intersheetrefs', '${INTERSHEET_REFS}', [S('at'), x, y, 0], font(hide=True)]])
def wire(x1, y1, x2, y2):
    items.append([S('wire'), [S('pts'), [S('xy'), x1, y1], [S('xy'), x2, y2]],
                  [S('stroke'), [S('width'), 0], [S('type'), S('default')]], [S('uuid'), uid('w', x1, y1, x2, y2)]])
def noconnect(x, y):
    items.append([S('no_connect'), [S('at'), x, y], [S('uuid'), uid('nc', x, y)]])
def text(t, x, y, size=2.0):
    items.append([S('text'), t, [S('exclude_from_sim'), S('no')], [S('at'), x, y, 0],
                  font(size=size, justify=['left', 'bottom']), [S('uuid'), uid('t', t)]])

def place(ref, part, unit, x, y):
    ls = libsym(part.symbol)
    props = []
    def prop(k, v, dx, dy, hide=False):
        props.append([S('property'), k, v, [S('at'), x + dx, y + dy, 0], font(hide=hide)])
    if part.symbol in ('Device:R', 'Device:C', 'Device:L', 'Device:Polyfuse'):
        props.append([S('property'), 'Reference', ref, [S('at'), x + 2.54, y - 1.27, 0], font(justify=['left'])])
        props.append([S('property'), 'Value', part.value, [S('at'), x + 2.54, y + 1.27, 0], font(justify=['left'])])
    else:
        prop('Reference', ref, 0, -7.62)
        prop('Value', part.value, 0, 7.62)
    prop('Footprint', part.footprint, 0, 8.89, True)
    prop('Datasheet', '', 0, 11.43, True)
    prop('LCSC', part.lcsc or '', 0, 13.97, True)
    prop('Fit', part.fit, 0, 16.51, True)
    allpins = pins(ls)
    pinentries = [[S('pin'), n, [S('uuid'), uid('pin', ref, unit, n)]] for n, v in allpins.items() if v[5] in (unit, 0)]
    items.append([S('symbol'), [S('lib_id'), part.symbol], [S('at'), x, y, 0], [S('unit'), unit],
                  [S('exclude_from_sim'), S('no')], [S('in_bom'), S('yes' if part.fit in ('jlc', 'diy') else 'no')],
                  [S('on_board'), S('yes')], [S('dnp'), S('yes' if part.fit == 'dnp' else 'no')],
                  [S('uuid'), symbol_uuid(ref, unit)]] + props + pinentries +
                 [[S('instances'), [S('project'), 'opentherm-gateway',
                                    [S('path'), '/' + ROOT, [S('reference'), ref], [S('unit'), unit]]]]])
    # wires + labels on every pin of this unit
    for n, (name, px, py, ang, ln, u) in allpins.items():
        if u not in (unit, 0):
            continue
        cx, cy = x + px, y - py
        a = math.radians(ang)
        ox, oy = -math.cos(a), math.sin(a)        # outward, schematic y down
        ex, ey = snap(cx + ox * G), snap(cy + oy * G)
        net = part.pins.get(n)
        if net is None:
            noconnect(cx, cy)
            continue
        wire(cx, cy, ex, ey)
        langle = {(-1, 0): 180, (1, 0): 0, (0, -1): 90, (0, 1): 270}[(round(ox), round(oy))]
        label(net, ex, ey, langle)

units = lambda p: sorted({v[5] for v in pins(libsym(p.symbol)).values()} - {0}) or [1]
for bname, bx, by, cols, title in BLOCKS:
    text(title, bx - 10, by - 14)
    refs = [r for r, p in PARTS.items() if p.block == bname]
    k = 0
    for ref in refs:
        p = PARTS[ref]
        us = units(p)
        for u in us:
            span = 2 if p.symbol.endswith('ESP32_D1_mini') else 1
            col, row = k % cols, k // cols
            if span == 2 and col == cols - 1:
                k += 1; col, row = k % cols, k // cols
            place(ref, p, u, snap(bx + col * DX + (DX / 2 if span == 2 else 0)), snap(by + row * DY))
            k += span

# power flags on nets that feed power-input pins only through passives
for i, net in enumerate(['GND', 'VCMP', 'BN', 'VLED', '+24V']):
    x, y = snap(530 + (i % 3) * 15.24), snap(300 + (i // 3) * 15.24)
    pf = symbol('power:PWR_FLAG'); LIB.setdefault('power:PWR_FLAG', pf)
    items.append([S('symbol'), [S('lib_id'), 'power:PWR_FLAG'], [S('at'), x, y, 0], [S('unit'), 1],
                  [S('exclude_from_sim'), S('no')], [S('in_bom'), S('no')], [S('on_board'), S('no')], [S('dnp'), S('no')],
                  [S('uuid'), uid('pf', net)],
                  [S('property'), 'Reference', f'#FLG0{i + 1}', [S('at'), x, y - 3.81, 0], font(hide=True)],
                  [S('property'), 'Value', 'PWR_FLAG', [S('at'), x, y - 5.08, 0], font()],
                  [S('property'), 'Footprint', '', [S('at'), x, y, 0], font(hide=True)],
                  [S('property'), 'Datasheet', '', [S('at'), x, y, 0], font(hide=True)],
                  [S('pin'), '1', [S('uuid'), uid('pfp', net)]],
                  [S('instances'), [S('project'), 'opentherm-gateway',
                                    [S('path'), '/' + ROOT, [S('reference'), f'#FLG0{i + 1}'], [S('unit'), 1]]]]])
    wire(x, y, x, y + G)
    label(net, x, y + G, 270)
text('POWER FLAGS', 525, 288, 1.5)
gp = '  '.join(f'{n}=GPIO{g}' for n, g in GPIO.items())
text('GPIO (ESP32 D1 mini): ' + gp, 30, 395, 2.0)

title = [S('title_block'), [S('title'), 'OpenTherm gateway'], [S('date'), '2026-12-01'], [S('rev'), '1.0'],
         [S('company'), 'Designed by endurance71 - github.com/endurance71'],
         [S('comment'), 1, '(c) 2026 endurance71. Licensed under CC BY-NC-SA 4.0.'],
         [S('comment'), 2, 'Values and spec checks: hardware/design_calc.py']]
sch = [S('kicad_sch'), [S('version'), 20250114], [S('generator'), 'eeschema'], [S('generator_version'), '9.0'],
       [S('uuid'), ROOT], [S('paper'), 'A2'], title,
       [S('lib_symbols')] + list(LIB.values())] + items + \
      [[S('sheet_instances'), [S('path'), '/', [S('page'), '1']]], [S('embedded_fonts'), S('no')]]
open(OUT, 'w').write(dump(sch) + '\n')
print('wrote', OUT)
