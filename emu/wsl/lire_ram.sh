#!/usr/bin/env bash
# Lit des mots en mémoire physique de l'émulateur via le moniteur QEMU : lire_ram.sh adr1 [adr2 ...]
Q=$HOME/smeg/repo/artifacts/phase3/interactive.qmp
for a in "$@"; do python3 /mnt/c/SMEG/emu/wsl/qmp_cmd.py $Q human-monitor-command "{\"command-line\":\"xp /4wx $a\"}"; done
