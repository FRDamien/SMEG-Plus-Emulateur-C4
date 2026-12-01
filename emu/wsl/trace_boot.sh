#!/usr/bin/env bash
# trace_boot.sh <script.gdb> <secondes> <sortie> : attend la prise GDB puis trace.
for i in $(seq 1 90); do [ -S ~/smeg/repo/artifacts/phase3/interactive.gdb ] && break; sleep 1; done
bash /mnt/c/SMEG/emu/wsl/gdb_run.sh "$1" "$2" 400 > /tmp/trace.log 2>&1
cp /tmp/trace.log "$3"; wc -l "$3"
bash /mnt/c/SMEG/emu/wsl/gdb_release.sh >/dev/null 2>&1  # ne jamais laisser la VM en pause
