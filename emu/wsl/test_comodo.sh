#!/usr/bin/env bash
# Test du bouton comodo patché (touche façade 0x30) : part de Ventilation puis 0x30 x4, capture après chaque appui (8 s).
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp; O=/mnt/c/SMEG/logs/screens/${1:-comodo}
ev(){ python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-event $(( ($1 << 8) | $2 )) >/dev/null; }
shot(){ sleep 8; python3 emulation/ui_control.py --socket $Q --screenshot ${O}_$1.ppm >/dev/null 2>&1; echo "capture ${O}_$1.ppm"; }
bash /mnt/c/SMEG/emu/wsl/lire_ram.sh 0x024f9fe8 0x02521dc8
ev 0x18 1; ev 0x18 2; shot 0_ventilation
for i in 1 2 3 4; do ev 0x30 1; ev 0x30 2; shot ${i}_comodo; done
ev 0x30 1; sleep 2; ev 0x30 4; shot 5_comodo_long
