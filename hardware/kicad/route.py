#!/usr/bin/env python3
"""Route opentherm-gateway.kicad_pcb with Freerouting, then pour GND and save.
Run with KiCad's Python. FREEROUTING=/path/to/freerouting-cli (v2.x)."""
import os, subprocess, sys
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, 'opentherm-gateway.kicad_pcb')
TMP = os.environ.get('TMPDIR', '/tmp')
FR = os.environ.get('FREEROUTING') or sys.exit('set FREEROUTING to the freerouting-cli binary')
def V(x, y): return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))

board = pcbnew.LoadBoard(PCB)            # loads the project's net classes and rules
for t in list(board.GetTracks()):
    board.Remove(t)
dsn, ses = os.path.join(TMP, 'otgw.dsn'), os.path.join(TMP, 'otgw.ses')
if not pcbnew.ExportSpecctraDSN(board, dsn):
    sys.exit('DSN export failed')
passes = os.environ.get('PASSES', '60')
r = subprocess.run([FR, '-de', dsn, '-do', ses, '-mp', passes], capture_output=True, text=True)
print('\n'.join(l for l in r.stdout.splitlines() if 'INFO' in l and ('pass' in l.lower() or 'unrouted' in l.lower() or 'completed' in l.lower()))[-2500:])
if not os.path.exists(ses):
    print(r.stdout[-3000:], r.stderr[-2000:]); sys.exit('no session file')
if not pcbnew.ImportSpecctraSES(board, ses):
    sys.exit('SES import failed')

# GND pour on both layers over the non-isolated part (rule areas keep it out of the gaps)
bb = board.GetBoardEdgesBoundingBox()
X1, Y1 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop())
X2, Y2 = pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())
gnd = board.FindNet('GND')
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer); z.SetNet(gnd); z.SetZoneName('GND')
    z.SetLocalClearance(pcbnew.FromMM(0.3)); z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ol = z.Outline(); ol.NewOutline()
    # everything except the isolated boiler block (top left) and the isolation gap
    for x, y in ((X1, 119.4), (158.5, 119.4), (158.5, Y1), (X2, Y1), (X2, Y2), (X1, Y2)):
        ol.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(z)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
print('routed and saved', PCB)
