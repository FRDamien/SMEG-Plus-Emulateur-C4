#!/usr/bin/env bash
# Débit de la chaîne native (tSmegCp + minuteur) en émulateur : alimente /tmp/nfs à <ips> images/s pendant
# <s> secondes ; images copiées (P+28) et durée de la dernière copie (P+32, tops de 2 ms).
#   mesure_debit_video.sh <ips> <s> img.raw...
W=/mnt/c/SMEG/emu/wsl; IPS=$1; S=$2; shift 2
pgrep -f "python3 $W/[a]limente_nfs.py" | xargs -r kill
cd /tmp; python3 $W/alimente_nfs.py $IPS $((S + 20)) "$@" > /tmp/alim.txt 2>&1 &
sleep 8
q(){ (sleep 1; printf 'vbuf=*0x036deea8\r\n'; sleep 1; printf '*(vbuf+28)\r\n'; sleep 1; printf '*(vbuf+32)\r\n'; sleep 1
      printf 'tickGet\r\n'; sleep 2) | timeout 10 nc 127.0.0.1 2323 | tr -cd '\11\12\15\40-\176' \
     | grep -o 'value = [0-9]*' | cut -d' ' -f3 | tr '\n' ' '; }
set -- $(q); sleep $S; set -- "$@" $(q)
echo "images copiées : $(( $6 - $2 )) en $(( ($8 - $4) / 500 )) s ; dernière copie $(( $7 * 2 )) ms ; demandé $IPS/s"
