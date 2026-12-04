#!/usr/bin/env bash
# Attend la fin du traceur, puis capture l'écran et vérifie que le système tourne encore.
while pgrep -f trace_mirror.py >/dev/null; do sleep 3; done
sleep 15
cd ~/smeg/repo; P=artifacts/phase3; O=/mnt/c/SMEG/logs/screens/mir2
python3 emulation/ui_control.py --socket $P/interactive.qmp --screenshot ${O}_apres_inject.ppm >/dev/null 2>&1 && echo capture
python3 /mnt/c/SMEG/emu/wsl/vxsh.py $P/interactive.serial.sock 10 'i' 2>/dev/null | tr -cd '\11\12\15\40-\176' | grep -iE "susp|stop|exc" | head
tail -c 2000 $P/interactive.serial.log | tr -cd '\11\12\15\40-\176' | grep -iE "exception|fatal|crash|assert" | head
