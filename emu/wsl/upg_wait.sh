#!/usr/bin/env bash
# upg_wait.sh <regex> [max_s=900] : attend une ligne du journal série (ou l'arrêt de QEMU), puis résume.
L=~/smeg/repo/artifacts/phase3/interactive.serial.log
for i in $(seq 1 $(( ${2:-900} / 5 ))); do
  tr -cd '\11\12\15\40-\176' < $L 2>/dev/null | grep -a -q -E "$1" && { echo TROUVE; break; }
  pgrep -f qemu-system >/dev/null || { echo QEMU_ARRETE; break; }
  sleep 5
done
tr -cd '\11\12\15\40-\176' < $L | grep -a -E "hw_diversity|CheckAvail|COMPATIBILITY_|STEP|Exception in|PHASE|Phase [0-9]|must restart|not correct|ILLEGAL" | tail -20
