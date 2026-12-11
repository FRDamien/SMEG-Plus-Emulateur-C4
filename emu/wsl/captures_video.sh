#!/usr/bin/env bash
# Captures d'écran rapprochées pendant une alimentation à <ips> i/s (mires) : logs/screens/vid5_<k>.png + planche
W=/mnt/c/SMEG/emu/wsl; Q=$HOME/smeg/repo/artifacts/phase3/interactive.qmp
cd /tmp; python3 $W/alimente_nfs.py ${1:-5} 30 /mnt/c/SMEG/pi/test_video/img/f0.raw /mnt/c/SMEG/pi/test_video/img/f1.raw >/dev/null 2>&1 &
sleep 5; cd $HOME/smeg/repo
for k in 1 2 3 4 5 6; do python3 emulation/ui_control.py --socket $Q --screenshot /tmp/vid5_$k.ppm >/dev/null 2>&1; sleep 0.3; done
cp /tmp/vid5_*.ppm /mnt/c/SMEG/logs/screens/   # planche : py (PIL côté Windows)
