#!/usr/bin/env bash
# Envoie des lignes au shell VxWorks de l'émulateur (telnet redirigé 127.0.0.1:2323), une par seconde (D=…),
# et affiche les réponses « value = ».   shell_smeg.sh 'ligne1' 'ligne2' ...   (TOUT=1 : toute la transcription)
D=${D:-1}
( sleep 1; for l in "$@"; do printf '%s\r\n' "$l"; sleep $D; done; sleep 2 ) | timeout $(( ${#@} * (D + 1) + 15 )) nc 127.0.0.1 2323 \
  | tr -cd '\11\12\15\40-\176' | grep -v tUsb | if [ -n "$TOUT" ]; then cat; else grep -E 'value|^-> '; fi
