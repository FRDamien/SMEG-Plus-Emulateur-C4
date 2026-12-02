#!/usr/bin/env bash
# Capture l'écran toutes les N s pendant une mise à jour (logs/screens/upg_<préfixe>_NNN.ppm) tant que QEMU tourne.
#   upg_shots.sh <préfixe> [intervalle_s=20] [nb_max=180]
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp
for i in $(seq -w 1 ${3:-180}); do
  pgrep -f qemu-system >/dev/null || break
  timeout 20 python3 emulation/ui_control.py --socket $Q --screenshot artifacts/phase3/s.ppm >/dev/null 2>&1 && cp artifacts/phase3/s.ppm /mnt/c/SMEG/logs/screens/upg_$1_$i.ppm
  sleep ${2:-20}
done
