#!/usr/bin/env bash
# Mise à jour native complète dans l'émulateur, de la clé à la fin :
#   upg_full.sh <paquet.zip> [MB1,MB2,DB1=5,9,4]
# 1) image clé USB  2) NAND C4 neuve + clé, fenêtre « Continuer ? » -> Oui  3) redémarrages successifs (upg_cycle.sh)
# Journaux : /mnt/c/SMEG/logs/upg_full_*.log, upg_cycle_bootN.log
set -u
ZIP=$1; HW=${2:-5,9,4}; IMG=$HOME/smeg/usb/upg_full.raw; L=/mnt/c/SMEG/logs
P=$HOME/smeg/repo/artifacts/phase3
bash /mnt/c/SMEG/emu/wsl/make_usb_upg.sh "$ZIP" "$IMG" > $L/upg_full_usb.log 2>&1 || { echo "image USB KO"; exit 1; }
echo "image USB OK"
export KEEP_USB=0 TAG=full USB_IMG=$IMG
bash /mnt/c/SMEG/emu/wsl/run_upg_test.sh "$IMG" "$HW" >/dev/null 2>&1
bash /mnt/c/SMEG/emu/wsl/upg_confirm.sh 90 || { echo "fenetre de confirmation non vue"; exit 1; }
for i in $(seq 1 360); do pgrep -f qemu-system >/dev/null || break; sleep 10; done
pkill -f upg_shots.sh 2>/dev/null
tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log > $L/upg_full_boot0.log
echo "boot 0 (appli) : $(grep -a -o -E 'UPG_PLUGIN_[A-Z_]+|STEP [0-9]|PluginWantToRebootSystem' $L/upg_full_boot0.log | sort -u | tr '\n' ' ')"
( sleep 5; bash /mnt/c/SMEG/emu/wsl/upg_disp_fix.sh >> /tmp/upg_disp_fix.log 2>&1 ) &
bash /mnt/c/SMEG/emu/wsl/upg_cycle.sh "$HW" ${CYCLES:-8} 3600
