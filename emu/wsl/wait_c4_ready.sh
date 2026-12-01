#!/usr/bin/env bash
# Attend que launch_c4.sh ait envoyé l'état véhicule (IHM prête) ; s'arrête si QEMU meurt.
P=$HOME/smeg/repo/artifacts/phase3
for i in $(seq 1 ${1:-120}); do
  if grep -q "etat vehicule envoye" $P/c4_late.log 2>/dev/null && [ -n "$(find $P/c4_late.log -mmin -15)" ]; then
    echo READY; cat $P/c4_late.log; exit 0
  fi
  pgrep -f qemu-system >/dev/null || { echo QEMU_DEAD; tail -20 /tmp/c4_run.log; exit 1; }
  sleep 5
done
echo TIMEOUT; exit 2
