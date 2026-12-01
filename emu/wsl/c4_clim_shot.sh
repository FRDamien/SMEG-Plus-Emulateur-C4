#!/usr/bin/env bash
# Attend l'IHM, prépare l'état véhicule, ouvre la clim (avec réessais) et capture.
set -u
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp; N=${1:-c4clim}
bash /mnt/c/SMEG/emu/wsl/wait_ui.sh 6
python3 emulation/ui_control.py --socket $Q --vehicle-network healthy --stationary ${TEMP_EXT:+--temperature $TEMP_EXT} >/dev/null
python3 emulation/ui_control.py --socket $Q --panel climate >/dev/null; sleep 30
for t in 1 2 3; do
  python3 emulation/ui_control.py --socket $Q --key 0x10 1 >/dev/null; sleep 0.3
  python3 emulation/ui_control.py --socket $Q --key 0x10 2 >/dev/null
  python3 emulation/ui_control.py --socket $Q --settle 30 --screenshot artifacts/phase3/$N.ppm >/dev/null
  python3 -c "import sys;d=open('artifacts/phase3/$N.ppm','rb').read();sys.exit(0 if d.count(bytes([0x30,0x7a,0xd0]))>5 else 1)" 2>/dev/null && break
done
cp artifacts/phase3/$N.ppm /mnt/c/SMEG/logs/screens/ && echo "ok $N"
