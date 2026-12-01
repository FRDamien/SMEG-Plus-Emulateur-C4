#!/usr/bin/env bash
# shot_stable.sh <nom> [max] : capture quand l'écran ne change plus pendant 20 s.
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp; N=$1; prev=; same=0
for i in $(seq 1 ${2:-30}); do
  python3 emulation/ui_control.py --socket $Q --screenshot artifacts/phase3/$N.ppm >/dev/null 2>&1
  h=$(md5sum < artifacts/phase3/$N.ppm); if [ "$h" = "$prev" ]; then same=$((same+1)); else same=0; fi; prev=$h
  [ $same -ge 2 ] && break; sleep 10
done
cp artifacts/phase3/$N.ppm /mnt/c/SMEG/logs/screens/ && cd /mnt/c/SMEG/logs/screens && python3 /mnt/c/SMEG/emu/wsl/ppm2png.py $N.ppm && echo "stable ($i) -> $N.png"
