#!/usr/bin/env bash
# Démarre la C4 SANS clé USB sur la NAND actuelle (FRESH=0) et lit le journal natif de mise à jour
# /SYSTEM_TMP_DATA/spy/UPG/UPG_log.txt (+ log_error) via le shell VxWorks. Sortie : /mnt/c/SMEG/logs/UPG_log_<tag>.txt
R=~/smeg/repo; P=$R/artifacts/phase3; TAG=${1:-now}
pgrep -f qemu-system >/dev/null && bash /mnt/c/SMEG/emu/wsl/stop_emu.sh >/dev/null
unset SMEG_USB_MEDIA SMEG_USB_WORKING_MEDIA
export SMEG_BENCH_HW_IDENTITY=${HWID:-5,9,4} FRESH=0
cd ~; setsid bash /mnt/c/SMEG/emu/wsl/run_c4_bg.sh >/dev/null 2>&1 &
for i in $(seq 1 120); do grep -qa "DownloadAllSymbol(.*abs_symbols_nav" $P/interactive.serial.log 2>/dev/null && break; sleep 3; done
sleep 20
python3 /mnt/c/SMEG/emu/wsl/vxsh.py $P/interactive.serial.sock 25 \
  'ls "/SYSTEM_TMP_DATA/spy/UPG"' 'copy "/SYSTEM_TMP_DATA/spy/UPG/UPG_log.txt"' 'copy "/SYSTEM_TMP_DATA/spy/log_error.txt"' \
  2>&1 | tr -cd '\11\12\15\40-\176' | grep -v "No CPU" > /mnt/c/SMEG/logs/UPG_log_$TAG.txt
wc -l /mnt/c/SMEG/logs/UPG_log_$TAG.txt
