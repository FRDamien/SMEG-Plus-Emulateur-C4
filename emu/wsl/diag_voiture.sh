#!/bin/sh
# Diagnostic LECTURE SEULE du vrai SMEG, via telnet 192.168.0.1:23 (depuis le Pi).
#   sh diag_voiture.sh patchs   -> version + moduleShow + octets des 30 patchs 06c + sysvars réseau (À L'ARRÊT)
#   sh diag_voiture.sh recul    -> relevé ponctuel du carrousel (~30 s) pour tester à la main
# Résultats : /media/mmcblk0p1/diag_<mode>_<horodatage>.txt
SMEG=192.168.0.1
MODE="${1:-patchs}"
TS=$(date +%Y%m%d_%H%M%S 2>/dev/null || date +%s)
OUT="/media/mmcblk0p1/diag_${MODE}_${TS}.txt"
CMDS="$(dirname "$0")/diag_patchs_cmds.txt"
mount -o remount,rw /media/mmcblk0p1 2>/dev/null
feed_crs() { j=0; while [ $j -lt 40 ]; do printf '\r\n'; j=$((j+1)); done; }

if [ "$MODE" = patchs ]; then
  {
    sleep 1
    printf 'version\r\n'; sleep 2; feed_crs
    printf 'moduleShow\r\n'; sleep 2; feed_crs
    if [ -f "$CMDS" ]; then
      while IFS= read -r c; do [ -n "$c" ] && { printf '%s\r\n' "$c"; sleep 1; feed_crs; }; done < "$CMDS"
    fi
    for v in ipdnsc.primaryns ipdnsc.secondaryns ipnet.ip.1.addr; do
      printf 'd ipcom_sysvar_get("%s",0,0),32,1\r\n' "$v"; sleep 1; feed_crs
    done
  } | nc -w 120 "$SMEG" 23 | tr -cd '\11\12\15\40-\176' > "$OUT"
  echo "écrit : $OUT ($(wc -l < "$OUT") lignes)"

elif [ "$MODE" = recul ]; then
  # Carrousel = ushort à (*0x036776e4)+0x80 (B2a : vaut 4 au retour de marche arrière).
  # Syntaxe validée en émulateur : pointeur puis déréférencement+dump. ~20 passes sur 30 s.
  {
    sleep 1
    i=0
    while [ $i -lt 20 ]; do
      printf 'd 0x036776e4,1,4\r\n'      # pointeur P de l'instance
      printf 'd *0x036776e4,40,4\r\n'    # dump de l'instance (le carrousel est à P+0x80)
      i=$((i+1))
      k=0; while [ $k -lt 2 ]; do printf '\r\n'; k=$((k+1)); done
    done
  } | nc -w 50 "$SMEG" 23 | tr -cd '\11\12\15\40-\176' > "$OUT"
  echo "écrit : $OUT ($(wc -l < "$OUT") lignes)"
else
  echo "mode inconnu : $MODE (patchs | recul)"; exit 1
fi
sync; mount -o remount,ro /media/mmcblk0p1 2>/dev/null
