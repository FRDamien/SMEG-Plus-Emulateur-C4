#!/usr/bin/env bash
# Ferme la façade virtuelle (sans toucher à l'émulateur)
for p in $(pgrep -f "python3 /mnt/c/SMEG/emu/wsl/c4_panel.py"); do kill $p; done
sleep 1; pgrep -f "python3 /mnt/c/SMEG/emu/wsl/c4_panel.py" >/dev/null && echo "facade encore ouverte" || echo "facade fermee"
