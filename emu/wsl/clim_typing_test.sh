#!/usr/bin/env bash
# Menu CLIMATISATION : Soft, capture ; Fast, capture ; Normal, capture.
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp
bash /mnt/c/SMEG/emu/wsl/wait_c4_ready.sh 200 | head -1
bash /mnt/c/SMEG/emu/wsl/press_shot.sh typ0 0x18 >/dev/null
python3 emulation/ui_control.py --socket $Q --click 25 255 >/dev/null; sleep 8
for b in "Soft 195 145" "Fast 625 145" "Normal 410 145"; do
  set -- $b; bash /mnt/c/SMEG/emu/wsl/clim_click.sh $2 $3 4 | grep -a "bench clim" || echo "($1: pas de reponse)"
  bash /mnt/c/SMEG/emu/wsl/shot_stable.sh typ_$1
done
