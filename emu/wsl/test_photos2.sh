#!/usr/bin/env bash
# Comparaison avec les photos du 2026-12-01 13 h 36 : Voiture, menu VEHICULE, Radio, logo.
cd ~/smeg/repo; P=artifacts/phase3
bash /mnt/c/SMEG/emu/wsl/wait_c4_ready.sh 200 | head -1; grep -a "logo" $P/c4_late.log
bash /mnt/c/SMEG/emu/wsl/press_shot.sh p2_Voiture 0x1a >/dev/null
python3 emulation/ui_control.py --socket $P/interactive.qmp --click 25 255 >/dev/null
bash /mnt/c/SMEG/emu/wsl/shot_stable.sh p2_Vehicule >/dev/null
bash /mnt/c/SMEG/emu/wsl/press_shot.sh p2_Radio 0x15 >/dev/null
echo fini
