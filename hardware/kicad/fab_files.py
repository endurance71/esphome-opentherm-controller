#!/usr/bin/env python3
"""JLCPCB BOM and CPL for the JLC-assembled parts (fit == 'jlc'). Run with KiCad's Python."""
import csv, os, sys
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from circuit import PARTS, EXTENDED
OUT = os.path.join(HERE, 'fab')
board = pcbnew.LoadBoard(os.path.join(HERE, 'opentherm-gateway.kicad_pcb'))
def write(suffix, skip):
    jlc = {r: p for r, p in PARTS.items() if p.fit == 'jlc' and r not in skip}

    groups = {}
    for r, p in jlc.items():
        groups.setdefault((p.value, p.footprint.split(':')[1], p.lcsc), []).append(r)
    key = lambda r: (''.join(c for c in r if c.isalpha()), int(''.join(c for c in r if c.isdigit())))
    with open(os.path.join(OUT, f'bom-jlcpcb{suffix}.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
        for (v, fp, lc), refs in sorted(groups.items(), key=lambda g: key(sorted(g[1], key=key)[0])):
            w.writerow([v, ','.join(sorted(refs, key=key)), fp, lc])

    with open(os.path.join(OUT, f'cpl-jlcpcb{suffix}.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        for r in sorted(jlc, key=key):
            fp = board.FindFootprintByReference(r)
            xs = [pcbnew.ToMM(p.GetPosition().x) for p in fp.Pads()]
            ys = [pcbnew.ToMM(p.GetPosition().y) for p in fp.Pads()]
            cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            w.writerow([r, f'{cx:.3f}mm', f'{-cy:.3f}mm', 'Top', f'{fp.GetOrientationDegrees() % 360:.0f}'])
    print(f'BOM{suffix}: {len(groups)} lines, CPL: {len(jlc)} parts')

write('', set())                    # series: JLCPCB places everything
write('-prototype', set(EXTENDED))  # prototype: no loading fees, hand-solder EXTENDED
