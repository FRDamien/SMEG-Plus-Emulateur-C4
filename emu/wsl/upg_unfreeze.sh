#!/usr/bin/env bash
# Baisse tout de suite la priorité de tUpgDisp (gel du déballage, voir upg_disp_fix.sh) et montre l'état.
cd ~/smeg/repo
python3 /mnt/c/SMEG/emu/wsl/vxsh.py artifacts/phase3/interactive.serial.sock ${1:-20} 'taskPrioritySet(taskNameToId("tUpgDisp"),250)' 2>&1 | tr -cd '\11\12\15\40-\176' | grep -a "value\|UntarBlock" | head -4
pgrep -af "upg_|qemu-system" | grep -v pgrep | cut -c1-80
