#!/usr/bin/env bash
# Relance AVEC la clé (même NAND, même clé de travail) pour laisser la mise à jour reprendre à l'étape
# enregistrée dans /SYSTEM_TMP_DATA/step.bin. Journal du boot : /mnt/c/SMEG/logs/upg_full_boot<N>.log
#   upg_continue.sh <N> [MB1,MB2,DB1=5,9,4]
P=$HOME/smeg/repo/artifacts/phase3; L=/mnt/c/SMEG/logs; N=${1:?N}
bash /mnt/c/SMEG/emu/wsl/stop_emu.sh >/dev/null 2>&1
export SMEG_BENCH_HW_IDENTITY=${2:-5,9,4} SMEG_BENCH_MCU_RELEASE=05.e3.01 SMEG_BENCH_MCU_UPG_CONFIG=80300000000000000000000000000000 FRESH=0 KEEP_USB=1
cd ~; setsid bash /mnt/c/SMEG/emu/wsl/run_c4_usb.sh $HOME/smeg/usb/upg_full.raw >/dev/null 2>&1 &
sleep 20
( bash /mnt/c/SMEG/emu/wsl/upg_disp_fix.sh >> /tmp/upg_disp_fix.log 2>&1 ) &
while pgrep -f qemu-system >/dev/null; do sleep 15; done
tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log > $L/upg_full_boot$N.log
echo "boot $N : $(grep -a -o -E 'End of upgrade at [0-9]+ seconds|Phase [0-9]|Uncompress[^>]*' $L/upg_full_boot$N.log | sort -u | tr '\n' ' ')"
