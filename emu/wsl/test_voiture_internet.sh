#!/usr/bin/env bash
cd ~/smeg/repo; P=artifacts/phase3
bash /mnt/c/SMEG/emu/wsl/wait_c4_ready.sh 200 | head -1; grep -a "logo" $P/c4_late.log
bash /mnt/c/SMEG/emu/wsl/press_shot.sh tv_Voiture 0x1a
python3 emulation/ui_control.py --socket $P/interactive.qmp --click 265 235 >/dev/null
bash /mnt/c/SMEG/emu/wsl/shot_stable.sh tv_Perso
bash /mnt/c/SMEG/emu/wsl/press_shot.sh tv_Internet 0x1b
