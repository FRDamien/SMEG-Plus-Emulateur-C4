#!/usr/bin/env bash
# État de tSmegCp pendant une alimentation à <ips> i/s : P+12 lecture n, P+16 dernier copié, P+20 retour, P+24 étape,
# P+28 copies, P+36 n lu, P+60 drapeau (une ligne toutes les ~10 s)
W=/mnt/c/SMEG/emu/wsl
cd /tmp; python3 $W/alimente_nfs.py ${1:-2} 60 /mnt/c/SMEG/pi/test_video/img/f0.raw /mnt/c/SMEG/pi/test_video/img/f1.raw >/dev/null 2>&1 &
for k in 1 2 3 4; do
  sleep 2
  bash $W/shell_smeg.sh "vbuf=*0x036deea8" "*(vbuf+12)" "*(vbuf+16)" "*(vbuf+20)" "*(vbuf+24)" "*(vbuf+28)" "*(vbuf+36)" "*(vbuf+60)" 'i "tSmegCp"' \
    | grep -E "value|tSmegCp" | sed -n '2,8p;10p' | sed 's/.*value = \(-*[0-9]*\).*/\1/' | tr '\n' ' '; echo
done
