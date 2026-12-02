#!/usr/bin/env bash
# Fin d'une mise à jour, comme dans la voiture : la clé est RETIRÉE uniquement après « End of upgrade »
# (upgrade.out redémarre aussitôt après ce message ; clé laissée = mise à jour relancée).
#   upg_finish.sh [MB1,MB2,DB1=5,9,4]
# - QEMU s'arrête (reboot) SANS « End of upgrade » : reboot intermédiaire -> relance AVEC la clé (même NAND).
# - « End of upgrade » vu : relance SANS clé (variables USB supprimées), captures de l'écran.
P=$HOME/smeg/repo/artifacts/phase3; L=/mnt/c/SMEG/logs; HW=${1:-5,9,4}; IMG=$HOME/smeg/usb/upg_full.raw
export SMEG_BENCH_HW_IDENTITY=$HW SMEG_BENCH_MCU_RELEASE=05.e3.01 SMEG_BENCH_MCU_UPG_CONFIG=80300000000000000000000000000000 FRESH=0
for n in 2 3 4 5 6; do
  while pgrep -f qemu-system >/dev/null; do sleep 15; done
  tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log > $L/upg_full_boot$n.log
  pkill -f "c4_panel.py|launch_c4.sh|launch_vehicle.sh"; sleep 3
  if grep -aq "End of upgrade" $L/upg_full_boot$n.log; then
    echo "$(date +%T) boot $n : $(grep -a -o 'End of upgrade at [0-9]* seconds' $L/upg_full_boot$n.log) -> CLE RETIREE"
    break
  fi
  echo "$(date +%T) boot $n : arret sans fin de mise a jour -> relance AVEC la cle"
  ( export KEEP_USB=1; cd ~; setsid bash /mnt/c/SMEG/emu/wsl/run_c4_usb.sh $IMG >/dev/null 2>&1 & )
  sleep 20
done
grep -aq "End of upgrade" $L/upg_full_boot$n.log || { echo "pas de fin de mise a jour apres $n boots : arret"; exit 1; }
unset SMEG_USB_MEDIA SMEG_USB_WORKING_MEDIA
cd ~; setsid bash /mnt/c/SMEG/emu/wsl/run_c4_bg.sh >/dev/null 2>&1 &
for i in $(seq 1 120); do grep -qa "DownloadAllSymbol(.*abs_symbols_nav" $P/interactive.serial.log 2>/dev/null && break; sleep 5; done
cd ~/smeg/repo
grep -aq "/bd0" $P/interactive.serial.log && echo "ATTENTION : une cle USB est vue au demarrage"
for t in 60 90 120; do sleep 30; python3 emulation/ui_control.py --socket $P/interactive.qmp --screenshot $L/screens/apres_maj_$t.ppm >/dev/null 2>&1; done
tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log > $L/apres_maj_boot.log
echo "demarrage sans cle : $(grep -a -c '' $L/apres_maj_boot.log) lignes ; mise a jour relancee ? $(grep -a -c 'UpgradeStart' $L/apres_maj_boot.log)"
