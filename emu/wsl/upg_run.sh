#!/usr/bin/env bash
# Mise à jour native comme dans la voiture, clé laissée jusqu'au bout :
#   upg_run.sh [MB1,MB2,DB1=5,9,4] [nb_boots_max=6]
# - chaque démarrage se fait AVEC la clé (même NAND, même clé de travail) ;
# - « End of upgrade » ne prouve rien (affiché aussi après un échec : l'étape est effacée et tout recommence) ;
# - la mise à jour est finie quand l'APPLICATION démarre (abs_symbols_nav) : la clé est alors retirée À CHAUD
#   (QMP device_del benchusb), comme l'utilisateur devant l'écran ; la fenêtre « Continuer ? » éventuelle n'est
#   jamais validée.
# Carte 5,9,4 (index 0x10) : la Phase 5 n'accepte qu'une SD > 8 Go (ManageSDMultiPartitions) -> sd-c4.raw agrandie.
# Journaux : /mnt/c/SMEG/logs/upg_run_bootN.log ; captures logs/screens/upg_run_*.ppm
export SMEG_UPGRADE_GL_AUTO=${SMEG_UPGRADE_GL_AUTO:-1}  # écran bleu de mise à jour (patch_pvr_frame_done)
P=$HOME/smeg/repo/artifacts/phase3; L=/mnt/c/SMEG/logs; HW=${1:-5,9,4}
export SMEG_BENCH_HW_IDENTITY=$HW SMEG_BENCH_MCU_RELEASE=05.e3.01 SMEG_BENCH_MCU_UPG_CONFIG=80300000000000000000000000000000 FRESH=0 KEEP_USB=1
( bash /mnt/c/SMEG/emu/wsl/upg_disp_fix.sh >> /tmp/upg_disp_fix.log 2>&1 ) &
for n in $(seq 1 ${2:-6}); do
  ( cd ~; setsid bash /mnt/c/SMEG/emu/wsl/run_c4_usb.sh $HOME/smeg/usb/upg_full.raw >/dev/null 2>&1 & )
  sleep 20
  APP=0
  while pgrep -f qemu-system >/dev/null; do
    if grep -qa "DownloadAllSymbol(.*abs_symbols_nav" $P/interactive.serial.log 2>/dev/null; then APP=1; break; fi
    sleep 15
  done
  tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log > $L/upg_run_boot$n.log
  if [ $APP = 1 ]; then
    echo "$(date +%T) boot $n : APPLICATION DEMARREE -> retrait de la cle"
    python3 /mnt/c/SMEG/emu/wsl/qmp_cmd.py $P/interactive.qmp device_del '{"id":"benchusb"}'
    break
  fi
  echo "$(date +%T) boot $n : $(grep -a -o -E 'End of upgrade at [0-9]+ seconds|SW upgrade required' $L/upg_run_boot$n.log | sort -u | tr '\n' ' ')"
  pkill -f "c4_panel.py|launch_c4.sh|launch_vehicle.sh"; sleep 3
done
[ "${APP:-0}" = 1 ] || { echo "application jamais demarree apres $n boots"; exit 1; }
cd ~/smeg/repo
for t in 60 120 180; do sleep 60; python3 emulation/ui_control.py --socket $P/interactive.qmp --screenshot $L/screens/upg_run_$t.ppm >/dev/null 2>&1; done
tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log > $L/upg_run_app.log
echo "$(date +%T) captures faites ; relance de mise a jour ? $(grep -a -c 'UpgradeStart' $L/upg_run_app.log)"
