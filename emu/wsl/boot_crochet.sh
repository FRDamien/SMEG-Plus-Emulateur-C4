#!/usr/bin/env bash
# Redémarre l'émulateur C4 (FRESH) et écrit le crochet du bandeau dès que le code NAV est en RAM,
# avant l'envoi de l'état véhicule (temp. ext., clim) : le cache du crochet reçoit les valeurs initiales.
#   boot_crochet.sh <hook.json> [TEMP_EXT=14]
R=~/smeg/repo; P=$R/artifacts/phase3; J=$1
bash /mnt/c/SMEG/emu/wsl/stop_emu.sh >/dev/null 2>&1
rm -f $P/interactive.serial.log
if [ "${USB:-0}" = 1 ]; then   # comme direct_eem.sh : clé USB + branchement à chaud (carte réseau usb-eem possible)
  export SMEG_BENCH_HW_IDENTITY=5,9,4 SMEG_BENCH_MCU_RELEASE=05.e3.01 SMEG_BENCH_MCU_UPG_CONFIG=80300000000000000000000000000000
  export FRESH=0 KEEP_USB=1 SMEG_USB_HOTPLUG=1
  TEMP_EXT=${TEMP_EXT:-14} setsid nohup bash /mnt/c/SMEG/emu/wsl/run_c4_usb.sh $HOME/smeg/usb/upg_full.raw >/dev/null 2>&1 < /dev/null &
else
  TEMP_EXT=${TEMP_EXT:-14} setsid nohup bash /mnt/c/SMEG/emu/wsl/run_c4_bg.sh >/dev/null 2>&1 < /dev/null &
fi
for i in $(seq 1 300); do grep -qa "DownloadAllSymbol(.*abs_symbols_nav" $P/interactive.serial.log 2>/dev/null && break; sleep 2; done
echo "NAV chargé après $((i*2)) s"
cd $R
for i in $(seq 1 30); do
  out=$(python3 /mnt/c/SMEG/emu/wsl/ecrit_ram.py $J 2>&1); echo "$out" | grep -q INATTENDU || ! echo "$out" | grep -q repris || break; sleep 2
done
echo "$out"
# option : sonde des messages d'une fenêtre dès le crochet posé (SONDE="17,10" SONDE_S=150)
[ -n "$SONDE" ] && FILTRE=$SONDE python3 /mnt/c/SMEG/emu/wsl/sonde_smg.py ${SONDE_S:-150} 5000
