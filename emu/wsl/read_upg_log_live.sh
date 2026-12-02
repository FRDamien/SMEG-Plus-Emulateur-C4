#!/usr/bin/env bash
# Lit le journal natif de mise à jour sur l'émulateur EN MARCHE (sans redémarrer) -> /mnt/c/SMEG/logs/UPG_log_<tag>.txt
cd ~/smeg/repo; TAG=${1:-live}
python3 /mnt/c/SMEG/emu/wsl/vxsh.py artifacts/phase3/interactive.serial.sock ${2:-40} \
  'ls "/SYSTEM_DATA"' 'copy "/SYSTEM_TMP_DATA/spy/UPG/UPG_log.txt"' \
  2>&1 | tr -cd '\11\12\15\40-\176' | grep -v "No CPU\|Insert a valid" > /mnt/c/SMEG/logs/UPG_log_$TAG.txt
wc -l /mnt/c/SMEG/logs/UPG_log_$TAG.txt
