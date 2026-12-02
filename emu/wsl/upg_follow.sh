#!/usr/bin/env bash
# Suit une installation native : journal série cumulé (le fichier est recréé à chaque redémarrage de la VM ? non :
# QEMU garde le même processus au reboot). Arrêt sur fin/échec ou après N s.
L=~/smeg/repo/artifacts/phase3/interactive.serial.log
END='must restart|not correct to launch|UPDATE_KO|Upgrade not possible|FAILED!!|Exception in'
for i in $(seq 1 $(( ${1:-3500} / 10 ))); do
  pgrep -f qemu-system >/dev/null || { echo QEMU_ARRETE; break; }
  tr -cd '\11\12\15\40-\176' < $L | grep -a -q -E "$END" && { echo FIN_DETECTEE; break; }
  sleep 10
done
tr -cd '\11\12\15\40-\176' < $L | grep -a -E "PHASE|Phase [0-9]|$END|UpgradeStart|CheckCtrlBinaryFile - with|Harmon.*(OK|FAIL)|UserGuide|SUCCEED" | tail -40 | cut -c1-200
