#!/usr/bin/env bash
# Envoie une commande au moniteur humain de QEMU : qmp_hmp.sh "commande"
python3 /mnt/c/SMEG/emu/wsl/qmp_cmd.py $HOME/smeg/repo/artifacts/phase3/interactive.qmp human-monitor-command "{\"command-line\":\"$1\"}"
