#!/usr/bin/env bash
# attendre_fichier.sh <fichier> <motif_egrep> [max_s=4800] : attend qu'un motif apparaisse dans un fichier, puis affiche sa fin
for i in $(seq 1 $(( ${3:-4800} / 20 ))); do grep -Eq "$2" "$1" 2>/dev/null && break; sleep 20; done
tail -5 "$1"
