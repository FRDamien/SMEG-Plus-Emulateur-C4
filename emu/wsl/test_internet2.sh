#!/usr/bin/env bash
cd ~/smeg/repo; P=artifacts/phase3
bash /mnt/c/SMEG/emu/wsl/press_shot.sh ti_1 0x15 >/dev/null
bash /mnt/c/SMEG/emu/wsl/press_shot.sh ti_2 0x1b
python3 emulation/ui_control.py --socket $P/interactive.qmp --click 25 255 >/dev/null
bash /mnt/c/SMEG/emu/wsl/shot_stable.sh ti_3
