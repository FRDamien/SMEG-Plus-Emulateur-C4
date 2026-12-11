#!/usr/bin/env bash
# Essai du minuteur (build_hook.py --minuteur) en émulateur : image copiée du partage NFS (WSL) vers
# /PORTAL_RAMDISK_CACHE par le shell, message « fond RAW » (chemin local, 2 noms en alternance) déposé dans
# l'emplacement libre, drapeau levé : c'est le MINUTEUR (tâche IHM) qui l'envoie, sans autre message de l'IHM.
#   essai_minuteur.sh monter                 partage /tmp/nfs (WSL) monté en /pi sur le SMEG
#   essai_minuteur.sh image <fichier.raw> <a|b> [capture]
# Prérequis : essai_video.sh demarrer (HOOK=…_minuteur.json) puis brancher_eem.sh avec
#   HOSTFWD="tcp:127.0.0.1:2323-192.168.0.1:23" ; mirror ouvert (essai_video.sh ouvrir).
W=/mnt/c/SMEG/emu/wsl; NFSD=/tmp/nfs; Q=$HOME/smeg/repo/artifacts/phase3/interactive.qmp
sh_() { ( sleep 1; for l in "$@"; do printf '%s\r\n' "$l"; sleep 1; done; sleep 2 ) | timeout 120 nc 127.0.0.1 2323 \
        | tr -cd '\11\12\15\40-\176' | grep -v 'tUsb\|^\s*$'; }
case "$1" in
monter)
  mkdir -p $NFSD; chmod 755 $NFSD
  echo "$NFSD (ro,no_root_squash,insecure)" > /tmp/exports
  pgrep -x rpcbind >/dev/null || sudo -n rpcbind
  pkill -x unfsd 2>/dev/null; sleep 1; /usr/local/sbin/unfsd -e /tmp/exports >/dev/null 2>&1 </dev/null; sleep 2
  sh_ "nfsMount(\"192.168.0.2\",\"$NFSD\",\"/pi\")" 'll "/pi"'
  ;;
image)
  n=$(basename "$2"); cp "$2" $NFSD/$n; chmod 644 $NFSD/$n
  py=$(python3 - "$3" <<'PY'
import sys; sys.path.insert(0, '/mnt/c/SMEG/pi/test_nfs'); import msg_video
for l in msg_video.lignes('/PORTAL_RAMDISK_CACHE/smeg_%s.raw' % sys.argv[1]): print(l)
PY
)
  mapfile -t L <<< "$py"
  t0=$(date +%s.%N)
  sh_ "tickGet" "copy(\"/pi/$n\",\"/PORTAL_RAMDISK_CACHE/smeg_$3.raw\")" "tickGet" "${L[@]}" \
      "vbuf=*0x036deea8" "*(vbuf+56)" "*(vbuf+60)=1" "*(vbuf+60)" "*(vbuf+56)" "*(vbuf+60)"
  if [ -n "$4" ]; then
    cd $HOME/smeg/repo; python3 emulation/ui_control.py --socket $Q --screenshot /mnt/c/SMEG/logs/screens/$4.ppm >/dev/null 2>&1
    echo "capture $4"
  fi
  ;;
esac
