#!/usr/bin/env bash
# Endurance du mirror (essai en direct usb-eem + faux téléphone) : mémoire libre du SMEG et captures.
#   endurance_mirror.sh [minutes=30]
# Journal : /mnt/c/SMEG/logs/endurance_mirror.log (heure, mémoire libre/max bloc), captures logs/screens/end_HHMMSS.png
R=$HOME/smeg/repo; Q=$R/artifacts/phase3/interactive.qmp; S=$R/artifacts/phase3/interactive.serial.sock
L=/mnt/c/SMEG/logs/endurance_mirror.log; D=/mnt/c/SMEG/logs/screens
key() { for v in 1 2; do python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null
        python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-event $(( ($1 << 8) | v )) >/dev/null; done; }
mem() { python3 /mnt/c/SMEG/emu/wsl/vxsh.py $S 3 "memShow" 2>&1 | tr -cd '\11\12\15\40-\176' \
        | grep -E "^ *(free|alloc|cumulative)|^SUMMARY|^ *status" -A0 | tr -s ' ' | tr '\n' '|' ; }
: > $L
key 0x15; sleep 10; key 0x1b; sleep 30          # Audio puis Internet court -> mirror
FIN=$(( $(date +%s) + ${1:-30} * 60 )); n=0
while [ $(date +%s) -lt $FIN ]; do
  pgrep -f qemu-system-ppc >/dev/null || { echo "$(date +%T) QEMU ARRETE" >> $L; break; }
  if [ $(( n % 3 )) = 0 ]; then echo "$(date +%T) MEM $(mem)" >> $L; fi
  f=$D/end_$(date +%H%M%S).ppm
  ( cd $R && python3 emulation/ui_control.py --socket $Q --screenshot $f >/dev/null 2>&1 ) && python3 /mnt/c/SMEG/emu/wsl/ppm2png.py $f && rm -f $f
  n=$((n + 1)); sleep 20
done
echo "$(date +%T) fin" >> $L
