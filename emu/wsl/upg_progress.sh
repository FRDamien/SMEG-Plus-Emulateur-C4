#!/usr/bin/env bash
# upg_progress.sh [attente_max_s=0] : attend (si demandé) l'arrêt de QEMU puis résume l'avancement de la mise à jour.
for i in $(seq 1 $(( ${1:-0} / 10 ))); do pgrep -f qemu-system >/dev/null || break; sleep 10; done
bash /mnt/c/SMEG/emu/wsl/upg_activity.sh; cat /tmp/upg_disp_fix.log 2>/dev/null
tr -cd '\11\12\15\40-\176' < ~/smeg/repo/artifacts/phase3/interactive.serial.log | grep -a 'SetCurrentAction\|UntarBlock\|must restart\|ERROR' | grep -v GetDiagConfig | tail -${2:-8}
