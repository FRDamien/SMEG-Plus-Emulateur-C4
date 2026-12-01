#!/usr/bin/env bash
# press_shot.sh <nom> <code> : appui via c4_panel.Qmp, puis capture quand l'écran ne change plus (2 captures identiques à 8 s).
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp; N=$1; C=$2
python3 -c "import sys;sys.path.insert(0,'/mnt/c/SMEG/emu/wsl');import c4_panel as p;print(p.Qmp('$Q').key($C) or 'envoye')"
prev=; for i in $(seq 1 ${3:-12}); do
  sleep 8
  python3 emulation/ui_control.py --socket $Q --screenshot artifacts/phase3/$N.ppm >/dev/null 2>&1
  h=$(md5sum < artifacts/phase3/$N.ppm); [ "$h" = "$prev" ] && break; prev=$h
done
cp artifacts/phase3/$N.ppm /mnt/c/SMEG/logs/screens/ && cd /mnt/c/SMEG/logs/screens && python3 /mnt/c/SMEG/emu/wsl/ppm2png.py $N.ppm && echo "stable apres $i x 8 s -> $N.png"
