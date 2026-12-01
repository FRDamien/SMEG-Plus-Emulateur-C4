#!/usr/bin/env bash
cd ~/smeg/repo
date; bash /mnt/c/SMEG/emu/wsl/qmon.sh artifacts/phase3/interactive.monitor "info status" | grep -a "VM status"
pgrep -af "gdb-multiarch" | cut -c1-100
tail -c 1500 artifacts/phase3/interactive.serial.log | tr -cd '\11\12\15\40-\176'
