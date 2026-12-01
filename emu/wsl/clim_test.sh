#!/usr/bin/env bash
# Test du calculateur de clim simulé : G+ x2, D-, pulseur + x2, A/C, recyclage, haut ; puis capture.
cd ~/smeg/repo
bash /mnt/c/SMEG/emu/wsl/press_shot.sh clim0 0x18 >/dev/null
for xy in "105 105" "105 105" "690 400" "500 255" "500 255" "290 390" "520 390" "290 120"; do
  set -- $xy; bash /mnt/c/SMEG/emu/wsl/clim_click.sh $1 $2 3 | grep -a "bench clim" || echo "($xy: pas de reponse clim)"
done
bash /mnt/c/SMEG/emu/wsl/shot_stable.sh clim1
