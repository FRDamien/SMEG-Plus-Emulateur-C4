#!/usr/bin/env bash
# Trace l'écran clim choisi : touche clim sans message, puis message ETAT_CLIM_AV tout à zéro + touche clim.
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp
key(){ python3 emulation/ui_control.py --socket $Q --key 0x10 1 >/dev/null; sleep 0.3; python3 emulation/ui_control.py --socket $Q --key 0x10 2 >/dev/null; }
( sleep 6; echo "[ETAPE] touche clim sans message" ; key; sleep 25
  echo "[ETAPE] envoi 28:00000000000000 + touche clim"; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q bench-can 28:00000000000000 >/dev/null; sleep 4; key; sleep 25 ) &
GDB_TARGETS=/mnt/c/SMEG/emu/wsl/targets_climscreen.json timeout --signal=INT --kill-after=10 70 gdb-multiarch -q -batch -x /mnt/c/SMEG/emu/wsl/gdb_live.gdb -ex detach 2>&1 | grep -v Inferior
wait
bash /mnt/c/SMEG/emu/wsl/gdb_release.sh >/dev/null 2>&1  # ne jamais laisser la VM en pause
