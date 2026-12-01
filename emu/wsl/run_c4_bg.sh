#!/usr/bin/env bash
# Lance la variante C4 en arrière-plan (journal /tmp/c4_run.log). Variables : FRESH, SMEG_TRACE_SD, CLIM, TEMP_EXT...
export FRESH=${FRESH:-1} SMEG_TRACE_SD=${SMEG_TRACE_SD:-}
rm -f ~/smeg/repo/artifacts/phase3/c4_late.log
exec bash /mnt/c/SMEG/emu/wsl/launch_c4.sh > /tmp/c4_run.log 2>&1
