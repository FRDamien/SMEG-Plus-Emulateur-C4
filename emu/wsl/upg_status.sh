#!/usr/bin/env bash
# upg_status.sh [fichier_sortie_upg_full] [attente_max_s] : attend la fin d'un boot de upg_cycle puis montre les phases.
F=${1:-}; W=${2:-0}
if [ -n "$F" ]; then for i in $(seq 1 $((W/10))); do grep -qaE "boot [0-9]+ termine|toujours|FIN" "$F" && break; sleep 10; done; cat "$F"; fi
tr -cd '\11\12\15\40-\176' < ~/smeg/repo/artifacts/phase3/interactive.serial.log | grep -a -E "SetCurrentPhase|SetCurrentAction|SD_DIR|Untar|UserGuide|must restart|ERROR" | grep -v GetDiagConfig | tail -15
