#!/usr/bin/env bash
# Capture de l'écran de démarrage : quelques captures pendant les 60 premières secondes.
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp
for i in $(seq 1 60); do [ -S $Q ] && break; sleep 1; done
for t in 8 15 25; do sleep $t; python3 emulation/ui_control.py --socket $Q --screenshot artifacts/phase3/boot_$t.ppm >/dev/null 2>&1; done
cd artifacts/phase3 && cp boot_*.ppm /mnt/c/SMEG/logs/screens/ && cd /mnt/c/SMEG/logs/screens && python3 /mnt/c/SMEG/emu/wsl/ppm2png.py boot_8.ppm boot_15.ppm boot_25.ppm && echo ok
