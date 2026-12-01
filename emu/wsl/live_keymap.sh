#!/usr/bin/env bash
# Attache GDB à la session en cours (cibles $GDB_TARGETS), envoie des touches, détache.
cd ~/smeg/repo
( sleep 8; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py artifacts/phase3/interactive.qmp frontpanel-key-variant 0 >/dev/null; for k in "$@"; do echo "[KEY] $k"; python3 emulation/ui_control.py --socket artifacts/phase3/interactive.qmp --key $k 1 >/dev/null; sleep 0.3; python3 emulation/ui_control.py --socket artifacts/phase3/interactive.qmp --key $k 2 >/dev/null; sleep ${KEY_GAP:-6}; done ) &
timeout --signal=INT --kill-after=10 $((14 + ${KEY_GAP:-6}*$# + $#)) gdb-multiarch -q -batch -x /mnt/c/SMEG/emu/wsl/gdb_live.gdb -ex detach 2>&1 | grep --line-buffered -E "TRACE|KEY|rror"
bash /mnt/c/SMEG/emu/wsl/gdb_release.sh >/dev/null 2>&1  # ne jamais laisser la VM en pause
