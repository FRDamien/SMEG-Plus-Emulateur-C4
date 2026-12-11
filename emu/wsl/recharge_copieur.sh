#!/usr/bin/env bash
# Remplace à chaud la tâche tSmegCp et le minuteur dans l'émulateur (après une modification de build_hook.py) :
#   recharge_copieur.sh <json réduit : minuteur/copieur/timerEvent>
W=/mnt/c/SMEG/emu/wsl
pgrep -f "python3 $W/[a]limente_nfs.py" | xargs -r kill
t(){ ( sleep 1; for l in "$@"; do printf '%s\r\n' "$l"; sleep 1; done; sleep 2 ) | timeout 30 nc 127.0.0.1 2323 \
     | tr -cd '\11\12\15\40-\176' | grep -v tUsb; }
t 'td "tSmegCp"' >/dev/null
cd ~/smeg/repo && python3 $W/ecrit_ram.py "$1" force | grep -c OK
t '*(*0x036deea8+40)=0' '*(*0x036deea8+28)=0' >/dev/null
bash $W/essai_video.sh fermer; bash $W/essai_video.sh ouvrir recharge >/dev/null
t 'i "tSmegCp"' | grep tSmegCp
