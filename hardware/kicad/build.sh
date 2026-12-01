#!/bin/sh
# Rebuild everything from circuit.py: schematic, PCB placement, routing, fab files.
#   FREEROUTING=/path/to/freerouting-cli ./build.sh        (Freerouting 2.x CLI)
#   ./build.sh --no-route                                  keep the existing routing
set -eu
set -o pipefail
cd "$(dirname "$0")"
PY=${KICAD_PY:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}
python3 ../design_calc.py > /dev/null || { python3 ../design_calc.py; exit 1; }
python3 gen_schematic.py
if [ "${1:-}" != "--no-route" ]; then
  "$PY" gen_pcb.py 2>&1 | grep -v -E "stdpbase|memory leak"
  "$PY" route.py 2>&1 | grep -E "finished with state|routed and saved|failed"
fi
./make_fab.sh
