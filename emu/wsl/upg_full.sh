#!/usr/bin/env bash
# Mise à jour native complète dans l'émulateur, de la clé à l'application, comme dans la voiture :
#   upg_full.sh <paquet.zip> [MB1,MB2,DB1=5,9,4]
# 1) image clé USB  2) appli + clé : fenêtre « Continuer ? » -> Oui (FRESH=0 par défaut : part de la NAND actuelle)
# 3) redémarrages AVEC la clé jusqu'au démarrage de l'application, puis clé retirée à chaud (upg_run.sh)
# Prérequis carte 5,9,4 : SD de travail > 8 Gio (upg_restart16.sh l'agrandit). Journaux : /mnt/c/SMEG/logs/upg_full_*.log
set -u
export SMEG_UPGRADE_GL_AUTO=${SMEG_UPGRADE_GL_AUTO:-1}  # écran bleu de mise à jour (patch_pvr_frame_done)
ZIP=$1; HW=${2:-5,9,4}; IMG=$HOME/smeg/usb/upg_full.raw; L=/mnt/c/SMEG/logs
P=$HOME/smeg/repo/artifacts/phase3
SD=$HOME/smeg/repo/artifacts/c4/sd-c4.raw
bash /mnt/c/SMEG/emu/wsl/make_usb_upg.sh "$ZIP" "$IMG" > $L/upg_full_usb.log 2>&1 || { echo "image USB KO"; exit 1; }
echo "$(date +%T) image USB OK ($ZIP)"
export FRESH=${FRESH:-0} KEEP_USB=0 TAG=full
[ "$FRESH" = 0 ] && [ $(stat -c %s $SD) -le 8589934592 ] && { truncate -s 16G $SD; echo "SD agrandie a 16 Gio"; }
( bash /mnt/c/SMEG/emu/wsl/upg_disp_fix.sh >> /tmp/upg_disp_fix.log 2>&1 ) &
bash /mnt/c/SMEG/emu/wsl/run_upg_test.sh "$IMG" "$HW" >/dev/null 2>&1
bash /mnt/c/SMEG/emu/wsl/upg_confirm.sh 90 || { echo "fenetre de confirmation non vue"; exit 1; }
echo "$(date +%T) Oui appuye"
while pgrep -f qemu-system >/dev/null; do sleep 10; done
pkill -f upg_shots.sh 2>/dev/null
tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log > $L/upg_full_boot0.log
echo "$(date +%T) boot 0 (appli) : $(grep -a -o -E 'UPG_PLUGIN_[A-Z_]+|PluginWantToRebootSystem' $L/upg_full_boot0.log | sort -u | tr '\n' ' ')"
pkill -f "c4_panel.py|launch_c4.sh|launch_vehicle.sh"; sleep 3
bash /mnt/c/SMEG/emu/wsl/upg_run.sh "$HW" 6
