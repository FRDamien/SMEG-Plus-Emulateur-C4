#!/usr/bin/env bash
# Sort quand l'enchaînement mirror est fini, ou quand QEMU n'écrit plus rien (série + qemu.log) depuis 12 min.
P=~/smeg/repo/artifacts/phase3
while :; do
  grep -q "termine\|echec" /tmp/enchainer_mirror.log 2>/dev/null && { echo FINI; cat /tmp/enchainer_mirror.log; exit 0; }
  n=$(date +%s); s=$(stat -c%Y $P/interactive.serial.log 2>/dev/null || echo $n); q=$(stat -c%Y $P/interactive.qemu.log 2>/dev/null || echo $n)
  m=$(( s > q ? s : q ))
  [ $(( n - m )) -gt 720 ] && { echo "FIGE depuis $(( (n-m)/60 )) min"; tail -3 /tmp/upg_full_mirror.log; tail -c 300 $P/interactive.serial.log | tr -cd '\11\12\15\40-\176'; exit 3; }
  sleep 60
done
