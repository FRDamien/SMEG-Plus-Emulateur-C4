#!/usr/bin/env bash
# Arrête l'enchaînement mirror en cours (installation figée) et le relance depuis la NAND d'origine.
for p in $(pgrep -f "emu/wsl/(enchainer_mirror|etape_finale|upg_full|upg_run|upg_confirm|upg_shots|upg_disp_fix).sh"); do [ $p != $$ ] && kill $p; done
pkill -f qemu-system-ppc; sleep 5
mkdir -p /mnt/c/SMEG/logs; :
cp /tmp/upg_full_mirror.log /mnt/c/SMEG/logs/upg_mirror_v1.log
: > /tmp/enchainer_mirror.log
nohup bash /mnt/c/SMEG/emu/wsl/enchainer_mirror.sh > /tmp/enchainer_mirror.log 2>&1 &
sleep 30; tail -2 /tmp/upg_full_mirror.log
