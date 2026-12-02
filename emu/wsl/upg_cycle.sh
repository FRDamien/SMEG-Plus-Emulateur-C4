#!/usr/bin/env bash
# Enchaîne les démarrages d'une mise à jour native (QEMU lancé avec -no-reboot : chaque reboot demandé = arrêt).
#   upg_cycle.sh <MB1,MB2,DB1> [nb_max=8] [délai_max_par_boot_s=3600]
# Version du micro de façade simulé (SMEG_BENCH_MCU_RELEASE) = celle de RENESAS/FPComSMEG.mot.inf (05.e3.01) :
# sans elle le micro répond FF.FF.FF -> « communication avec le Renesas impossible » -> reboot en boucle.
# Garde la NAND (FRESH=0) et la clé USB de travail (KEEP_USB=1). Journaux : /mnt/c/SMEG/logs/upg_cycle_bootN.log
P=~/smeg/repo/artifacts/phase3
for n in $(seq 1 ${2:-8}); do
  export SMEG_BENCH_MCU_RELEASE=${MCU_REL:-05.e3.01} SMEG_BENCH_HW_IDENTITY=$1 SMEG_BENCH_MCU_UPG_CONFIG=80300000000000000000000000000000 FRESH=0 KEEP_USB=1
  cd ~; setsid bash /mnt/c/SMEG/emu/wsl/run_c4_usb.sh ${USB_IMG:-$HOME/smeg/usb/upg_c4.raw} >/dev/null 2>&1 &
  sleep 10
  for i in $(seq 1 $(( ${3:-3600} / 10 ))); do pgrep -f qemu-system >/dev/null || break; sleep 10; done
  pgrep -f qemu-system >/dev/null && { echo "boot $n : toujours en marche apres delai"; exit 0; }
  tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log > /mnt/c/SMEG/logs/upg_cycle_boot$n.log
  echo "boot $n termine : $(grep -a -c '' /mnt/c/SMEG/logs/upg_cycle_boot$n.log) lignes ; $(grep -a -o -E 'End of upgrade[^>]*|Phase [0-9]|must restart[^>]*|not correct to launch[^>]*|UPDATE_KO|FAILED!!' /mnt/c/SMEG/logs/upg_cycle_boot$n.log | sort -u | tr '\n' ' ')"
  grep -a -q -E "End of upgrade|must restart" /mnt/c/SMEG/logs/upg_cycle_boot$n.log && { echo "FIN DE MISE A JOUR"; exit 0; }
  pkill -f "c4_panel.py|launch_c4.sh|launch_vehicle.sh" 2>/dev/null; sleep 3
done
