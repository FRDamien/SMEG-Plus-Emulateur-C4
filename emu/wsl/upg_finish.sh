#!/usr/bin/env bash
# Fin d'une mise à jour : attend l'arrêt de QEMU (reboot demandé après « End of upgrade »), sauve le journal,
# puis redémarre la C4 SANS clé USB sur la NAND mise à jour (FRESH=0) et prend des captures de l'écran.
#   upg_finish.sh [nom_journal=upg_full_boot2] [MB1,MB2,DB1=5,9,4]
P=$HOME/smeg/repo/artifacts/phase3; L=/mnt/c/SMEG/logs
while pgrep -f qemu-system >/dev/null; do sleep 15; done
tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log > $L/${1:-upg_full_boot2}.log
echo "${1:-upg_full_boot2} : $(grep -a -o -E 'End of upgrade[^>]*|UPDATE_KO|FAILED!!' $L/${1:-upg_full_boot2}.log | sort -u | tr '\n' ' ')"
pkill -f "c4_panel.py|launch_c4.sh|launch_vehicle.sh"; sleep 3
unset SMEG_USB_MEDIA SMEG_USB_WORKING_MEDIA
export SMEG_BENCH_HW_IDENTITY=${2:-5,9,4} SMEG_BENCH_MCU_RELEASE=05.e3.01 FRESH=0
cd ~; setsid bash /mnt/c/SMEG/emu/wsl/run_c4_bg.sh >/dev/null 2>&1 &
for i in $(seq 1 120); do grep -qa abs_symbols_nav $P/interactive.serial.log 2>/dev/null && break; sleep 5; done
cd ~/smeg/repo
for t in 60 90 120; do sleep 30; python3 emulation/ui_control.py --socket $P/interactive.qmp --screenshot $L/screens/apres_maj_$t.ppm >/dev/null 2>&1; done
tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log > $L/apres_maj_boot.log
echo "demarrage sans cle : $(grep -a -c '' $L/apres_maj_boot.log) lignes ; $(grep -a -o -E 'abs_symbols_nav|BCM_SOUND[^\n]{0,40}exception|Exception[^\n]{0,30}' $L/apres_maj_boot.log | sort -u | head -5 | tr '\n' ' ')"
