#!/usr/bin/env bash
# Arrête proprement la session interactive (QEMU + façade + scripts d'attente).
pkill -f "c4_panel.py|front_panel.py" 2>/dev/null
pkill -f "launch_c4.sh|launch_vehicle.sh" 2>/dev/null
bash /mnt/c/SMEG/emu/wsl/qmon.sh ~/smeg/repo/artifacts/phase3/interactive.monitor "quit" >/dev/null 2>&1
for i in $(seq 1 20); do pgrep -f qemu-system >/dev/null || break; sleep 1; done
pgrep -f qemu-system >/dev/null && { pkill -f qemu-system; sleep 2; }
pgrep -af "qemu-system|c4_panel" | grep -v pgrep || echo "arrete"
