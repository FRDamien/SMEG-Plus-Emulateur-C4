#!/usr/bin/env bash
# run_upg_test.sh <image_usb> <MB1,MB2,DB1> [upg_config_hex32]  : arrête, relance la C4 + clé USB, lance les captures.
bash /mnt/c/SMEG/emu/wsl/stop_emu.sh >/dev/null 2>&1
pkill -f upg_shots.sh 2>/dev/null
export SMEG_BENCH_MCU_RELEASE=${MCU_REL:-05.e3.01} SMEG_BENCH_HW_IDENTITY=$2 SMEG_BENCH_MCU_UPG_CONFIG=${3:-80300000000000000000000000000000}
cd ~; nohup setsid bash /mnt/c/SMEG/emu/wsl/run_c4_usb.sh "$1" >/dev/null 2>&1 &
sleep 3; nohup setsid bash /mnt/c/SMEG/emu/wsl/upg_shots.sh ${TAG:-t} 15 400 >/dev/null 2>&1 &
sleep 2; pgrep -c qemu-system
