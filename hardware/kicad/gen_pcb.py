#!/usr/bin/env python3
"""Build opentherm-gateway.kicad_pcb from circuit.py: footprints, nets,
placement, outline, keep-outs. Routing is done by route.sh (Freerouting).

Run with KiCad's Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 gen_pcb.py
"""
import os, sys
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from circuit import PARTS, ISOLATED
from schematic_ids import symbol_uuid

OUT = os.path.join(HERE, 'opentherm-gateway.kicad_pcb')
FPROOT = os.environ.get('KICAD_FP_DIR', '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints')
def V(x, y): return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
def mm(v): return pcbnew.ToMM(v)

# board: 92 x 60 mm, origin (100, 100)
X1, Y1, X2, Y2 = 100.0, 100.0, 192.0, 160.0

# ESP32 D1 mini: USB on the bottom edge, antenna towards the board centre over a cut-out
MOD_X, MOD_Y = 176.0, Y2 - 2.0 - 8.89          # module centre between the pin rows
LEFT = ['RST', 'A0', 'D0', 'D5', 'D6', 'D7', 'D8', '3V3']
RIGHT = ['TX', 'RX', 'D1', 'D2', 'D3', 'D4', 'G', '5V']
USB_END = 8.89 + 2.6                            # LOLIN D1 mini: USB edge 2.6 mm past the 3V3/5V pins
MOD_TOP = USB_END - 39.0                        # ESP32 D1 mini is 39 x 31 mm
ANT = (MOD_X - 9.0, MOD_Y + MOD_TOP, MOD_X + 9.0, MOD_Y + MOD_TOP + 6.5)   # WROOM antenna area

board = pcbnew.BOARD()
board.GetDesignSettings().SetCopperLayerCount(2)
nets = {}
def net(name):
    if name not in nets:
        ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); nets[name] = ni
    return nets[name]

def load(fpid):
    lib, name = fpid.split(':')
    fp = pcbnew.FootprintLoad(os.path.join(FPROOT, lib + '.pretty'), name)
    if fp is None:
        sys.exit(f'footprint not found: {fpid}')
    return fp

def module_fp():
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID('opentherm-gateway', 'ESP32_D1_mini'))
    fp.SetAttributes(pcbnew.FP_THROUGH_HOLE)
    for side, names in ((-1, LEFT), (1, RIGHT)):
        for i, n in enumerate(names):
            pad = pcbnew.PAD(fp)
            pad.SetNumber(n); pad.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            pad.SetShape(pcbnew.PAD_SHAPE_RECT if n == 'RST' else pcbnew.PAD_SHAPE_CIRCLE)
            pad.SetSize(V(1.7, 1.7)); pad.SetDrillSize(V(1.0, 1.0)); pad.SetLayerSet(pad.PTHMask())
            pad.SetPosition(V(side * 11.43, -8.89 + i * 2.54))
            fp.Add(pad)
            t = pcbnew.PCB_TEXT(fp); t.SetText(n); t.SetLayer(pcbnew.F_SilkS)
            t.SetTextSize(V(0.8, 0.8)); t.SetTextThickness(pcbnew.FromMM(0.13))
            t.SetPosition(V(side * (11.43 - 2.3), -8.89 + i * 2.54)); fp.Add(t)
    def rect(layer, x1, y1, x2, y2, w=0.12):
        s = pcbnew.PCB_SHAPE(fp); s.SetShape(pcbnew.SHAPE_T_RECT)
        s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2)); s.SetLayer(layer); s.SetWidth(pcbnew.FromMM(w)); fp.Add(s)
    rect(pcbnew.F_SilkS, -12.8, USB_END - 34.2, 12.8, USB_END - 1.5)        # LOLIN D1 mini outline
    rect(pcbnew.F_Fab, -15.5, MOD_TOP, 15.5, USB_END, 0.1)                   # ESP32 D1 mini outline
    rect(pcbnew.F_CrtYd, -15.75, MOD_TOP - 0.25, 15.75, USB_END + 0.25, 0.05)
    m = pcbnew.FP_3DMODEL(); m.m_Filename = '${KIPRJMOD}/3d/esp32_d1_mini.wrl'; fp.Models().push_back(m)
    return fp

CUSTOM = {'opentherm-gateway:ESP32_D1_mini': module_fp}

# ------------------------------------------------------------------ placement
# fixed parts: ref -> (x, y, rotation)
FIXED = {
    'J1': (108.2, 103.5, 270), 'J2': (108.2, 124.0, 270), 'J3': (108.2, 136.0, 270), 'J4': (108.2, 148.5, 270),
    'U1': (141.0, 118.4, None), 'U2': (150.0, 118.4, None),
    'U8': (MOD_X, MOD_Y, 0),
    'D6': (182.2, 105.2, 0), 'J5': (172.0, 103.3, 180),
    'J6': (123.0, 154.0, 0), 'J7': (136.5, 154.0, 0), 'JP1': (145.6, 151.4, 0), 'JP2': (150.4, 151.4, 0),
}
# blocks: rectangle and parts in signal-flow order, packed in rows
BLOCKS = [
    ((112.6, 100.5, 153.0, 111.3), ['D1', 'D2', 'D3', 'U3', 'U4', 'Q1', 'R1', 'R2', 'R3', 'R4',
                                    'R9', 'C2', 'R5', 'R6', 'R7', 'C1', 'R8', 'R10', 'R11']),
    ((126.0, 125.0, 158.5, 129.2), ['R13', 'Q2', 'R14', 'R12', 'C10', 'C11']),
    ((112.6, 122.5, 125.0, 141.0), ['F1', 'D4', 'Q3', 'R15', 'R16']),
    ((126.0, 130.0, 158.5, 142.4), ['U5', 'Q4', 'R17', 'C3', 'R18', 'R19', 'R20', 'C4', 'R21',
                                    'R22', 'R23', 'R24', 'R25', 'R26', 'R27', 'C5']),
    ((119.5, 143.0, 158.5, 149.4), ['U7', 'R30', 'R31', 'R32', 'R33', 'D7', 'C12', 'R36', 'R34', 'R35']),
    ((143.6, 153.2, 153.0, 157.6), ['R37', 'R38', 'C13']),
    ((159.5, 108.3, 191.5, 119.0), ['C7', 'L1', 'U6', 'D5', 'C8', 'C9', 'R28', 'R29', 'C6']),
]
ROT = {'D1': 90, 'D4': 90, 'U4': 0, 'U5': 0, 'L1': 0}
for r, p in PARTS.items():                     # passives stand upright: rows pack tighter
    if p.symbol in ('Device:R', 'Device:C') and r not in ('C8', 'C9'):
        ROT.setdefault(r, 90)

placed = {}
for ref, part in PARTS.items():
    fp = CUSTOM[part.footprint]() if part.footprint in CUSTOM else load(part.footprint)
    fp.SetReference(ref); fp.SetValue(part.value)
    lib, name = part.footprint.split(':')
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetPath(pcbnew.KIID_PATH('/' + symbol_uuid(ref)))          # link to the schematic symbol
    for k, v in (('LCSC', part.lcsc or ''), ('Fit', part.fit)):
        fp.SetField(k, v)
        f = fp.GetField(k); f.SetVisible(False); f.SetLayer(pcbnew.F_Fab)
    fp.Value().SetVisible(False)
    fp.Reference().SetTextSize(V(0.8, 0.8)); fp.Reference().SetTextThickness(pcbnew.FromMM(0.13))
    board.Add(fp)
    for pad in fp.Pads():
        n = part.pins.get(pad.GetNumber())
        if n:
            pad.SetNet(net(n))
    if part.symbol in ('Device:R', 'Device:C') or ref.startswith('JP'):   # designator on the fab layer only
        fp.Reference().SetLayer(pcbnew.F_Fab)
    if part.fit == 'dnp':
        fp.SetDNP(True); fp.SetExcludedFromBOM(True)
    if part.fit != 'jlc':
        fp.SetExcludedFromPosFiles(True)
    placed[ref] = fp

def courtyard(fp):
    fp.BuildCourtyardCaches()
    r = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
    if r.GetWidth() <= 0:
        r = fp.GetBoundingBox(False)
    return r

def opto_rot(fp, led_up):
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        y = {n: mm(fp.FindPadByNumber(n).GetPosition().y) for n in '1234'}
        if (y['1'] < y['3']) == led_up and abs(y['1'] - y['2']) < 0.1:
            return rot
    sys.exit('no opto rotation')
for ref, (x, y, rot) in FIXED.items():
    fp = placed[ref]
    if rot is None:              # U1: LED on the ESP side (below), U2: LED on the boiler side (above)
        rot = opto_rot(fp, led_up=(ref == 'U2'))
    fp.SetOrientationDegrees(rot)
    if ref.startswith('J') and ref in ('J1', 'J2', 'J3', 'J4'):
        fp.SetPosition(V(0, 0))                      # put pad 1 on (x, y)
        p1 = fp.FindPadByNumber('1').GetPosition()
        fp.SetPosition(V(x - mm(p1.x), y - mm(p1.y)))
    else:
        fp.SetPosition(V(x, y))

GAP = 0.8
for (bx1, by1, bx2, by2), refs in BLOCKS:
    cx, cy, rowh = bx1, by1, 0.0
    for ref in refs:
        fp = placed[ref]
        fp.SetOrientationDegrees(ROT.get(ref, 0))
        fp.SetPosition(V(0, 0))
        r = courtyard(fp)
        w, h = mm(r.GetWidth()), mm(r.GetHeight())
        ox, oy = -mm(r.GetLeft()), -mm(r.GetTop())
        if cx + w > bx2 + 0.01:
            cx, cy, rowh = bx1, cy + rowh + GAP, 0.0
        if cy + h > by2 + 0.01:
            print(f'WARNING: block {refs[0]}.. overflows at {ref}')
        fp.SetPosition(V(cx + ox, cy + oy))
        cx += w + GAP; rowh = max(rowh, h)

missing = [r for r, fp in placed.items() if mm(fp.GetPosition().x) < X1]
if missing:
    sys.exit(f'not placed: {missing}')

# ------------------------------------------------------------ outline, cut-out
def seg_rect(x1, y1, x2, y2, layer=pcbnew.Edge_Cuts, w=0.1):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2)); s.SetLayer(layer); s.SetWidth(pcbnew.FromMM(w)); board.Add(s)
seg_rect(X1, Y1, X2, Y2)
seg_rect(ANT[0] + 1.0, ANT[1] + 0.8, ANT[2] - 1.0, ANT[3] - 0.5)        # antenna cut-out
for i, (hx, hy) in enumerate([(115.5, Y2 - 3.2), (X2 - 3.2, Y1 + 3.2), (156.5, Y2 - 3.2), (156.5, Y1 + 3.2)]):
    mh = load('MountingHole:MountingHole_3.2mm_M3')
    mh.SetReference(f'H{i + 1}'); mh.Reference().SetVisible(False); mh.Value().SetVisible(False)
    mh.SetPosition(V(hx, hy)); board.Add(mh); placed[f'H{i + 1}'] = mh

def keepout(name, x1, y1, x2, y2, tracks=True, pads=False):
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetZoneName(name)
    z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(pads)
    z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowFootprints(False)
    z.SetLayerSet(pcbnew.LSET.AllCuMask())
    ol = z.Outline(); ol.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        ol.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(z)
E = 0.45                                       # keep tracks off the board edge (Freerouting ignores edge clearance)
for i, r in enumerate([(X1, Y1, X2, Y1 + E), (X1, Y2 - E, X2, Y2), (X1, Y1, X1 + E, Y2), (X2 - E, Y1, X2, Y2)]):
    keepout(f'edge {i}', *r, pads=True)
keepout('antenna keep-out', ANT[0] - 3, ANT[1] - 3, ANT[2] + 3, ANT[3] + 3, pads=True)
# isolation gap between the boiler side and the rest: nothing may cross it except U1/U2
ISO_Y1, ISO_Y2 = 113.6, 119.4
keepout('isolation gap', X1 + 11.5, ISO_Y1, 136.0, ISO_Y2)
keepout('isolation gap 2', 145.0, ISO_Y1, 146.0, ISO_Y2)
keepout('isolation gap 3', 152.6, ISO_Y1, 158.5, ISO_Y2)
keepout('isolation gap 4', 153.6, Y1, 158.5, ISO_Y1)
keepout('isolation gap J', X1, 112.2, X1 + 11.5, 120.3)

# --------------------------------------------------------------- silkscreen
def text(s, x, y, size=1.0, layer=pcbnew.F_SilkS, bold=False, just=0, angle=0):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(V(x, y)); t.SetLayer(layer)
    t.SetTextSize(V(size, size)); t.SetTextThickness(pcbnew.FromMM(size * (0.2 if bold else 0.15)))
    if just: t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT if just < 0 else pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    if angle: t.SetTextAngleDegrees(angle)
    if layer == pcbnew.B_SilkS: t.SetMirrored(True)
    board.Add(t)
def line(xa, ya, xb, yb, layer=pcbnew.F_SilkS, w=0.15):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(V(xa, ya)); s.SetEnd(V(xb, yb)); s.SetLayer(layer); s.SetWidth(pcbnew.FromMM(w)); board.Add(s)
x = X1 + 1
while x < 157.5:                                      # dashed isolation line
    if not (136.5 < x < 154.5):
        line(x, (ISO_Y1 + ISO_Y2) / 2, min(x + 1.2, X2 - 1), (ISO_Y1 + ISO_Y2) / 2)
    x += 2.2
text('BOILER  (isolated)', X1 + 12, ISO_Y1 + 1.6, 0.9, just=-1)
for ref, label in (('J1', 'BOILER'), ('J2', 'THERMOSTAT'), ('J3', 'ON/OFF'), ('J4', '3V3 DQ GND')):
    pads = [mm(pd.GetPosition().y) for pd in placed[ref].Pads()]
    text(label, X1 + 2.6, (min(pads) + max(pads)) / 2, 0.9, layer=pcbnew.B_SilkS, angle=90)
text('DISPLAY', 126.75, Y2 - 0.9, 0.8)
text('BUTTON', 137.75, Y2 - 0.9, 0.8)
text('OLED pin order JP1 JP2', 148.0, 149.6, 0.8)
text('JLCJLCJLCJLC', 140.0, 151.0, 1.0, layer=pcbnew.B_SilkS)   # JLCPCB prints its order number here
for k, (t_, sz) in enumerate([('OpenTherm Gateway v1.0', 1.8), ('Designed by endurance71', 1.2),
                              ('github.com/endurance71', 1.0), ('(c) 2026 endurance71 - CC BY-NC-SA 4.0', 0.9)]):
    text(t_, 140.0, 132.0 + k * 3.0, sz, layer=pcbnew.B_SilkS, bold=(k == 0))
text('OpenTherm', 163.2, 102.4, 1.0, bold=True)
text('Gateway v1.0', 163.2, 104.4, 0.8)
text('by endurance71', 163.2, 106.3, 0.8)

# box model of the module (ESP32 D1 mini on 2.5 mm header spacers), origin = footprint origin
def write_module_wrl(path):
    boxes = []
    def box(x1, y1, z1, x2, y2, z2, rgb): boxes.append(((x1, y1, z1, x2, y2, z2), rgb))
    for side in (-1, 1):
        x = side * 11.43
        box(x - 1.27, -8.89 - 1.27, 0, x + 1.27, 8.89 + 1.27, 2.5, (0.08, 0.08, 0.08))
        for i in range(8):
            y = -8.89 + i * 2.54
            box(x - 0.32, y - 0.32, -3.0, x + 0.32, y + 0.32, 4.6, (0.85, 0.7, 0.3))
    box(-15.5, MOD_TOP, 2.5, 15.5, USB_END, 3.5, (0.1, 0.25, 0.6))
    box(-9.0, MOD_TOP + 0.3, 3.5, 9.0, MOD_TOP + 6.6, 4.3, (0.05, 0.05, 0.05))
    box(-9.0, MOD_TOP + 6.6, 3.5, 9.0, MOD_TOP + 25.8, 6.6, (0.72, 0.72, 0.75))
    box(-3.75, USB_END - 5.0, 3.5, 3.75, USB_END + 0.8, 6.0, (0.75, 0.75, 0.78))
    box(6.0, 0.0, 3.5, 11.0, 5.0, 5.0, (0.1, 0.1, 0.1))
    out = ['#VRML V2.0 utf8', '# ESP32 D1 mini on header spacers, generated by gen_pcb.py']
    for (x1, y1, z1, x2, y2, z2), (r, gg, b) in boxes:
        f = lambda v: f'{v / 2.54:.4f}'
        pts = [(x, y, z) for z in (z1, z2) for y in (y1, y2) for x in (x1, x2)]
        coords = ', '.join(f'{f(x)} {f(-y)} {f(z)}' for x, y, z in pts)
        faces = '0,1,3,2,-1, 4,6,7,5,-1, 0,4,5,1,-1, 2,3,7,6,-1, 0,2,6,4,-1, 1,5,7,3,-1'
        out.append(f'Shape {{ appearance Appearance {{ material Material {{ diffuseColor {r} {gg} {b} '
                   f'specularColor 0.2 0.2 0.2 shininess 0.3 }} }} geometry IndexedFaceSet {{ solid FALSE '
                   f'coord Coordinate {{ point [ {coords} ] }} coordIndex [ {faces} ] }} }}')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w').write('\n'.join(out) + '\n')
write_module_wrl(os.path.join(HERE, '3d', 'esp32_d1_mini.wrl'))



board.SetFileName(OUT)
pcbnew.SaveBoard(OUT, board)
print('wrote', OUT)
