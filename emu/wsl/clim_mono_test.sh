#!/usr/bin/env bash
# Dans le menu secondaire : Mono, retour, puis G+ x2 (D doit suivre) ; capture.
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp
bash /mnt/c/SMEG/emu/wsl/clim_click.sh 410 345 4 | grep -a "bench clim" || echo "(mono: pas de reponse)"
bash /mnt/c/SMEG/emu/wsl/shot_stable.sh climm2 >/dev/null
python3 emulation/ui_control.py --socket $Q --click 25 255 >/dev/null; sleep 6
for i in 1 2; do bash /mnt/c/SMEG/emu/wsl/clim_click.sh 105 105 3 | grep -a "bench clim"; done
bash /mnt/c/SMEG/emu/wsl/shot_stable.sh climm3
