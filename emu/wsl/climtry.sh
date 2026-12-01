#!/usr/bin/env bash
# climtry.sh <nom> <payload14hex> : envoie ETAT_CLIM_AV simulé, rouvre la clim (0x10), capture.
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp
python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q bench-can "28:$2" >/dev/null
sleep ${PRE:-4}
python3 emulation/ui_control.py --socket $Q --key 0x10 1 >/dev/null; sleep 0.3
python3 emulation/ui_control.py --socket $Q --key 0x10 2 >/dev/null
python3 emulation/ui_control.py --socket $Q --settle ${SETTLE:-25} --screenshot artifacts/phase3/$1.ppm >/dev/null
cp artifacts/phase3/$1.ppm /mnt/c/SMEG/logs/screens/ && echo "ok $1 $2"
