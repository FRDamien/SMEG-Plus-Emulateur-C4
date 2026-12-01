#!/usr/bin/env bash
# Page Ventilation : capture, puis clic sur l'onglet gauche (menu secondaire), capture.
cd ~/smeg/repo
bash /mnt/c/SMEG/emu/wsl/wait_c4_ready.sh 200 | head -1
bash /mnt/c/SMEG/emu/wsl/press_shot.sh climm0 0x18
python3 emulation/ui_control.py --socket artifacts/phase3/interactive.qmp --click 25 255 >/dev/null
bash /mnt/c/SMEG/emu/wsl/shot_stable.sh climm1
