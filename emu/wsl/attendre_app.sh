#!/usr/bin/env bash
# Attend le démarrage de l'application (ou un échec SSM_Boot) dans le journal série courant ; max $1 s (défaut 900)
L=$HOME/smeg/repo/artifacts/phase3/interactive.serial.log
for i in $(seq 1 $(( ${1:-900} / 10 ))); do
  if grep -qa "DownloadAllSymbol(.*abs_symbols_nav" $L; then echo "$(date +%T) APPLICATION DEMARREE"; exit 0; fi
  if grep -qa "load_MetaHeader" $L; then echo "$(date +%T) ECHEC SSM_Boot :"; tr -cd '\11\12\15\40-\176' < $L | grep -a -B2 load_MetaHeader; exit 1; fi
  sleep 10
done
echo "$(date +%T) rien apres ${1:-900} s"; tail -3 /tmp/upg_full.log; exit 2
