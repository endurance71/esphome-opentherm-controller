#!/bin/sh
# Fab outputs for JLCPCB from the KiCad project in this folder.
#   fab/opentherm-gateway-gerbers.zip   upload this (Gerbers + Excellon drill)
#   fab/bom-jlcpcb.csv, fab/cpl-jlcpcb.csv   for JLCPCB assembly
#   fab/opentherm-gateway-schematic.pdf, img/*.png
# Run gen_schematic.py, gen_pcb.py and route.py first (see README).
set -eu
cd "$(dirname "$0")"
PY=${KICAD_PY:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}
PCB=opentherm-gateway.kicad_pcb
rm -rf fab/gerbers && mkdir -p fab/gerbers img

kicad-cli sch erc --exit-code-violations -o "${TMPDIR:-/tmp}/otgw-erc.rpt" opentherm-gateway.kicad_sch
kicad-cli pcb drc --severity-error --exit-code-violations --schematic-parity \
  -o "${TMPDIR:-/tmp}/otgw-drc.rpt" "$PCB" || kicad-cli pcb drc --severity-error --exit-code-violations \
  -o "${TMPDIR:-/tmp}/otgw-drc.rpt" "$PCB"

kicad-cli pcb export gerbers -o fab/gerbers \
  -l F.Cu,B.Cu,F.Paste,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts --subtract-soldermask "$PCB"
kicad-cli pcb export drill -o fab/gerbers/ --format excellon -u mm --excellon-separate-th "$PCB"
rm -f fab/opentherm-gateway-gerbers.zip
(cd fab/gerbers && zip -q ../opentherm-gateway-gerbers.zip ./*)
"$PY" fab_files.py 2>&1 | grep -v -E "stdpbase|memory leak"
kicad-cli sch export pdf -o fab/opentherm-gateway-schematic.pdf opentherm-gateway.kicad_sch >/dev/null
kicad-cli sch export svg -o img/ --exclude-drawing-sheet opentherm-gateway.kicad_sch >/dev/null
mv img/opentherm-gateway.svg img/schematic.svg

kicad-cli pcb render --side top --quality high -w 2000 -h 1400 --background opaque -o img/top.png "$PCB" >/dev/null
kicad-cli pcb render --side bottom --quality high -w 2000 -h 1400 --background opaque -o img/bottom.png "$PCB" >/dev/null
kicad-cli pcb render --perspective --rotate '-40,0,-25' --zoom 0.9 --quality high -w 2000 -h 1500 \
  --background opaque -o img/perspective.png "$PCB" >/dev/null
echo "done"
