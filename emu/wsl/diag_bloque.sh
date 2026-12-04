#!/usr/bin/env bash
cd ~/smeg/repo; P=artifacts/phase3
ls -la --time-style=+%T $P/interactive.*.log
tail -5 $P/interactive.window.log | tr -cd '\11\12\15\40-\176'; echo
tail -5 $P/interactive.qemu.log | tr -cd '\11\12\15\40-\176'; echo
python3 emulation/ui_control.py --socket $P/interactive.qmp --screenshot /mnt/c/SMEG/logs/screens/mir_bloque.ppm >/dev/null 2>&1 && echo capture ok
ls /mnt/c/SMEG/logs/ | grep -i "upg\|final" 
