#!/usr/bin/env bash
# presskey.sh <code> [nom_capture] : appui court robuste (variante 0, appui puis relâchement espacés), capture.
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp; K=$1; N=${2:-key_$1}
python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null
python3 emulation/ui_control.py --socket $Q --key $K 1 >/dev/null; sleep 0.6
python3 emulation/ui_control.py --socket $Q --key $K 2 >/dev/null
python3 emulation/ui_control.py --socket $Q --settle ${SETTLE:-30} --screenshot artifacts/phase3/$N.ppm >/dev/null
cp artifacts/phase3/$N.ppm /mnt/c/SMEG/logs/screens/ && echo "ok $N"
