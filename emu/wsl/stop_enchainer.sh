#!/usr/bin/env bash
# Arrête un script d'enchaînement nommé (sans toucher QEMU : etape_finale.sh s'en charge au lancement suivant).
#   stop_enchainer.sh enchainer_1204.sh
for p in $(pgrep -f "bash /mnt/c/SMEG/emu/wsl/$1"); do kill "$p"; done
sleep 1; pgrep -af "/mnt/c/SMEG/emu/wsl/$1" || echo "arrete : $1"
