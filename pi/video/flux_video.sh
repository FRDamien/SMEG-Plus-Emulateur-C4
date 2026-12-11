#!/bin/sh
# FLUX VIDÉO « voie GPU » (crochet du SMEG build_hook.py --minuteur --copie) : récupère les images RAW
# (RGB565 gros-boutiste 800x360, réglage « Format d'image : RAW (GPU) » de SmegMirror) sur le téléphone et les
# dépose dans le partage NFS lu par la tâche tSmegCp du SMEG :
#   /tmp/nfs/f<n mod 8 en 8 chiffres hexa>.raw   anneau de 8 noms fixes
#   /tmp/nfs/n                             numéro de la dernière image complète (4 octets gros-boutistes),
#                                          écrit APRÈS l'image
# Chaque fichier est écrit à part puis REMPLACÉ PAR RENOMMAGE (jamais lu à moitié ; méthode validée en émulateur
# le 11/12, ~5 i/s). Une image n'est remplacée que 8 images plus tard (une copie du SMEG dure ~0,15 s en QEMU). Le SMEG ne copie que la plus récente (les autres sont sautées) :
# le débit s'adapte seul à la vitesse de la liaison USB et du SMEG.
# Variables : TEL (adresse du téléphone, sinon même recherche que le relais 8080), NFSD, IPS (images/s max).
NFSD=${NFSD:-/tmp/nfs}; IPS=${IPS:-10}; LOG=${LOG:-/tmp/flux_video.log}
mkdir -p $NFSD; chmod 755 $NFSD
# FENÊTRE DU MIRROR (bandeau + widget vidéo 7900) : la tâche tSmegCp lit /pi/fen_<signature du thème>.bin
# (fen_00edf908.bin = GRAPHIC, fen_0130b050.bin = ELLIPTIC ; générés par emu/gui/build_bandeau.py, non publiés car
# tirés du thème) et l'installe EN RAM (bloc + table des fenêtres de l'IHM) avant la 1re ouverture du mirror.
cp "$(dirname "$0")"/fen_*.bin $NFSD/ 2>/dev/null && chmod 644 $NFSD/fen_*.bin
# partage NFS (lecture seule) ; même configuration que test_video.sh
echo "$NFSD (ro,no_root_squash,insecure)" > /tmp/exports
pgrep -x rpcbind >/dev/null || rpcbind
pgrep -x unfsd >/dev/null || unfsd -e /tmp/exports
telephone() {
  [ -n "$TEL" ] && { echo $TEL; return; }
  T=$(tr -d '\r\n ' < /media/mmcblk0p1/telephone.txt 2>/dev/null)
  if [ -z "$T" ]; then
    for i in /sys/class/net/*; do
      DRV=$(basename "$(readlink $i/device/driver 2>/dev/null)" 2>/dev/null)
      case "$DRV" in rndis_host|cdc_ncm|cdc_ether) T=$(ip route show dev ${i##*/} | awk '/default/{print $3; exit}');; esac
      [ -n "$T" ] && break
    done
    [ -z "$T" ] && T=$(ip route | awk '/^default/{print $3; exit}')
  fi
  echo $T
}
octet() { printf "\\$(printf %03o $(( ($1 >> $2) & 255 )))"; }
n=$(( $(date +%s) & 0xffff ))      # pas de reprise à 1 : le SMEG ignore un numéro déjà vu
ok=0; ko=0; t0=$(date +%s)
while true; do
  T=$(telephone)
  f=$NFSD/$(printf 'f%08x.raw' $(( (n + 1) & 7 )))
  if [ -n "$T" ] && wget -q -T 5 -O $NFSD/.f.tmp "http://$T:8080/frame.raw?wait=1" \
     && [ "$(wc -c < $NFSD/.f.tmp)" = 576000 ]; then
    n=$((n + 1))
    mv $NFSD/.f.tmp $f
    { octet $n 24; octet $n 16; octet $n 8; octet $n 0; } > $NFSD/.n.tmp && mv $NFSD/.n.tmp $NFSD/n
    ok=$((ok + 1))
  else
    ko=$((ko + 1)); sleep 1
  fi
  now=$(date +%s)
  if [ $((now - t0)) -ge 30 ]; then
    echo "$(date +%T) téléphone ${T:-?} : $ok images en $((now - t0)) s, $ko échecs" >> $LOG; ok=0; ko=0; t0=$now
  fi
  usleep $((1000000 / IPS)) 2>/dev/null
done
