#!/bin/sh
# Séance en direct (PC relié au Pi par Ethernet) : envoie des lignes au shell VxWorks du SMEG, UNE PAR SECONDE
# (en rafale le shell perd des caractères), affiche la transcription et la garde dans /tmp/tn.log.
#   sh tn.sh 'ligne 1' 'ligne 2' ...
# Ne pas lancer pendant une autre session telnet (boucle du test vidéo : l'arrêter d'abord).
SMEG=${SMEG:-192.168.0.1}; PORT=${PORT:-23}
( sleep 1; for l in "$@"; do printf '%s\r\n' "$l"; sleep 1; done; sleep 2 ) \
  | nc -w 5 $SMEG $PORT | tr -cd '\11\12\15\40-\176' | tr -d '\r' | grep -v '^ *$' | tee -a /tmp/tn.log
