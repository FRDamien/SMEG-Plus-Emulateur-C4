#!/usr/bin/env bash
# clim_set_shot.sh <hex14> <nom> : envoie ETAT_CLIM_AV puis capture stable.
cd ~/smeg/repo
python3 /mnt/c/SMEG/emu/wsl/qmp_set.py artifacts/phase3/interactive.qmp bench-can "28:$1" >/dev/null
bash /mnt/c/SMEG/emu/wsl/shot_stable.sh $2 12
