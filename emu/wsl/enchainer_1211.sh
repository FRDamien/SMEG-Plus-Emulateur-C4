#!/usr/bin/env bash
# Paquet C4 2026-12-11 (06c + crochet bandeau/vidéo GRAPHIC = ELLIPTIC à l'octet près) : installation complète
# sur NAND d'origine, puis démarrage SANS aucune écriture du crochet (il doit venir du flash) : fenêtre du mirror
# installée par tSmegCp depuis le NFS, mirror ouvert, images, captures.
W=/mnt/c/SMEG/emu/wsl; L=/mnt/c/SMEG/logs
Z=/mnt/c/SMEG/repack/out/SMEG_PLUS_UPG_C4_2026-12-11.zip
bash $W/etape_finale.sh $Z > /tmp/upg_full_1211.log 2>&1
cp /tmp/upg_full_1211.log $L/upg_1211.log
grep -q "captures faites" /tmp/upg_full_1211.log || { echo "install 1211 en echec"; exit 1; }
echo "$(date +%T) installation OK"
pgrep -f "python3 $W/[a]limente_nfs.py" | xargs -r kill
mkdir -p /tmp/nfs; rm -f /tmp/nfs/*; cp /mnt/c/SMEG/pi/video/fen_*.bin /tmp/nfs/; chmod 755 /tmp/nfs; chmod 644 /tmp/nfs/*
echo "/tmp/nfs (ro,no_root_squash,insecure)" > /tmp/exports
pkill -x unfsd 2>/dev/null; sleep 1; /usr/local/sbin/unfsd -e /tmp/exports >/dev/null 2>&1 </dev/null
bash $W/essai_video.sh nu
for a in 0x0205852c 0x020420dc 0x01a63210 0x02d6cfbc 0x02d6d670 0x02d6db70; do
  echo "RAM $a : $(bash $W/lire_ram.sh $a | grep -o '0x[0-9a-f]\{8\}' | sed -n 1p)"; done
echo "attendu (flash) : $(py_attendu=1 python3 - <<'PY'
import json
H = json.load(open('/mnt/c/SMEG/emu/bandeau/hook_GRAPHIC_video.json'))
d = {int(h['addr'], 16): h['new'][:8] for h in H}
print(' '.join(d[a] for a in (0x0205852c, 0x020420dc, 0x01a63210, 0x02d6cfbc, 0x02d6d670, 0x02d6db70)))
PY
)"
sleep 20
python3 $W/lit_fenetre_ram.py
bash $W/essai_video.sh ouvrir p1211_ouvert
cd /tmp; python3 $W/alimente_nfs.py 5 30 /mnt/c/SMEG/pi/test_video/img/f0.raw /mnt/c/SMEG/pi/test_video/img/f1.raw >/dev/null 2>&1
bash $W/essai_video.sh ouvrir p1211_video
bash $W/shell_smeg.sh 'smegp=*0x036deea8' '*(smegp+28)' '*(smegp+44)' '*(smegp+32)' '*(smegp+56)' | grep value
echo "termine"
