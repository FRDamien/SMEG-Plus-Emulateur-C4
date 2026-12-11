#!/usr/bin/env bash
# Démarrage SANS fenêtre écrite sur place : la tâche tSmegCp doit installer seule la fenêtre du mirror
# (/pi/fen_<signature du thème>.bin) ; puis ouverture du mirror, images, captures.
W=/mnt/c/SMEG/emu/wsl
pgrep -f "python3 $W/[a]limente_nfs.py" | xargs -r kill
mkdir -p /tmp/nfs; rm -f /tmp/nfs/*; cp /mnt/c/SMEG/pi/video/fen_*.bin /tmp/nfs/; chmod 755 /tmp/nfs; chmod 644 /tmp/nfs/*
echo "/tmp/nfs (ro,no_root_squash,insecure)" > /tmp/exports
pkill -x unfsd 2>/dev/null; sleep 1; /usr/local/sbin/unfsd -e /tmp/exports >/dev/null 2>&1 </dev/null
FENETRE=0 HOOK=${HOOK:-/mnt/c/SMEG/emu/bandeau/hook_ELLIPTIC_video.json} bash $W/essai_video.sh demarrer
sleep 20
python3 $W/lit_fenetre_ram.py
bash $W/essai_video.sh ouvrir auto_ouvert
cd /tmp; python3 $W/alimente_nfs.py 5 15 /mnt/c/SMEG/pi/test_video/img/f0.raw /mnt/c/SMEG/pi/test_video/img/f1.raw >/dev/null 2>&1
bash $W/essai_video.sh ouvrir auto_video
bash $W/shell_smeg.sh '*(*0x036deea8+28)' '*(*0x036deea8+44)' | grep value
