#!/usr/bin/env bash
# Capture horodatée de l'écran (écran bleu compris) toutes les N s via le MONITEUR HMP (pas le QMP, utilisé par upg_run.sh),
# jusqu'à ce que le fichier témoin existe. Sert à mesurer la durée de chaque phase de mise à jour dans QEMU.
#   capture_phases.sh <préfixe> [intervalle_s=20] [témoin=/tmp/capture_stop]
M=$HOME/smeg/repo/artifacts/phase3/interactive.monitor
D=/mnt/c/SMEG/logs/screens/phases; mkdir -p $D
STOP=${3:-/tmp/capture_stop}; rm -f $STOP
while [ ! -f $STOP ]; do
  if pgrep -f qemu-system-ppc >/dev/null && [ -S $M ]; then
    f=/tmp/cap_$$.ppm; rm -f $f
    python3 - "$M" "$f" <<'PY' 2>/dev/null
import socket,sys,time
s=socket.socket(socket.AF_UNIX); s.settimeout(5); s.connect(sys.argv[1])
time.sleep(0.3); s.recv(65536)
s.sendall(('screendump %s\n'%sys.argv[2]).encode()); time.sleep(1.5); s.close()
PY
    [ -s $f ] && cp $f $D/${1}_$(date +%H%M%S).ppm
  fi
  sleep ${2:-20}
done
