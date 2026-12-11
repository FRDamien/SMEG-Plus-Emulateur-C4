#!/usr/bin/env bash
# Essai complet de la voie GPU avec le crochet « vidéo » (build_hook.py --minuteur --copie) chargé DÈS LE DÉMARRAGE :
# partage NFS /tmp/nfs (WSL = 192.168.0.2, comme le Pi), émulateur, mirror ouvert, puis alimentation à <ips> images/s.
#   essai_video_complet.sh [ips=2] [durée=60] [images.raw...]
W=/mnt/c/SMEG/emu/wsl; IPS=${1:-2}; S=${2:-60}; shift 2 2>/dev/null
[ $# -gt 0 ] || set -- /mnt/c/SMEG/pi/test_video/img/f0.raw /mnt/c/SMEG/pi/test_video/img/f1.raw
pgrep -f "python3 $W/[a]limente_nfs.py" | xargs -r kill
mkdir -p /tmp/nfs; rm -f /tmp/nfs/f*.raw /tmp/nfs/n; chmod 755 /tmp/nfs
echo "/tmp/nfs (ro,no_root_squash,insecure)" > /tmp/exports
pkill -x unfsd 2>/dev/null; sleep 1; /usr/local/sbin/unfsd -e /tmp/exports >/dev/null 2>&1 </dev/null
HOOK=/mnt/c/SMEG/emu/bandeau/hook_ELLIPTIC_video.json bash $W/essai_video.sh demarrer
bash $W/essai_video.sh ouvrir video_avant
bash $W/mesure_debit_video.sh $IPS $S "$@"
cd ~/smeg/repo; python3 emulation/ui_control.py --socket artifacts/phase3/interactive.qmp --screenshot /mnt/c/SMEG/logs/screens/video_apres.ppm >/dev/null 2>&1
( sleep 1; printf 'i "tSmegCp"\r\n'; sleep 2 ) | timeout 10 nc 127.0.0.1 2323 | tr -cd '\11\12\15\40-\176' | grep tSmegCp
