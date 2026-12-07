#!/usr/bin/env bash
# Essai en direct : SMEG émulé (NAND avec le paquet installé) <-> faux téléphone (TestServer) par usb-eem.
#   direct_eem.sh            relance QEMU (binaire avec usb-eem), attend l'appli, branche la carte réseau
# Pré-requis : TestServer sous Windows (port 8080) + relais_8080.py dans WSL (slirp : 192.168.0.2:8080 -> 127.0.0.1:8080).
# Retour au binaire d'origine : mv -f ~/smeg/repo/build/qemu/qemu-system-ppc.sans-eem ~/smeg/repo/build/qemu/qemu-system-ppc
R=$HOME/smeg/repo; B=$R/build/qemu; P=$R/artifacts/phase3
pkill -f "c4_panel.py|launch_c4.sh|launch_vehicle.sh"; pkill -f qemu-system-ppc; sleep 4
[ -f $R/artifacts/c4/nand-c4.06.raw ] || cp $R/artifacts/c4/nand-c4.raw $R/artifacts/c4/nand-c4.06.raw   # copie après install
if [ ! -L $B/qemu-system-ppc ]; then
  cp -p $B/qemu-system-ppc $B/qemu-system-ppc.sans-eem
  ln -sf $HOME/smeg/qemu-eem-build/qemu-system-ppc $B/qemu-system-ppc
fi
export SMEG_BENCH_HW_IDENTITY=5,9,4 SMEG_BENCH_MCU_RELEASE=05.e3.01 SMEG_BENCH_MCU_UPG_CONFIG=80300000000000000000000000000000
export FRESH=0 KEEP_USB=1 SMEG_USB_HOTPLUG=1
rm -f $P/interactive.serial.log
( cd ~; setsid bash /mnt/c/SMEG/emu/wsl/run_c4_usb.sh $HOME/smeg/usb/upg_full.raw >/dev/null 2>&1 & )
sleep 20
for i in $(seq 1 80); do
  grep -qa "DownloadAllSymbol(.*abs_symbols_nav" $P/interactive.serial.log 2>/dev/null && break
  pgrep -f qemu-system-ppc >/dev/null || { echo "QEMU arrete"; exit 1; }
  sleep 15
done
echo "$(date +%T) appli demarree"; sleep 90
DEBUG=${DEBUG:-0} bash /mnt/c/SMEG/emu/wsl/brancher_eem.sh
sleep 10; bash /mnt/c/SMEG/emu/wsl/brancher_eem.sh --etat
echo "$(date +%T) carte EEM branchee"
