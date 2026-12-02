#!/usr/bin/env bash
# Arrête l'émulateur et les scripts de mise à jour, agrandit la SD de travail C4 à 16 Gio (fichier creux), relance upg_run.sh.
for p in upg_continue.sh upg_finish.sh upg_cycle.sh upg_resume.sh upg_disp_fix.sh; do pkill -f "bash /mnt/c/SMEG/emu/wsl/$p"; done
bash /mnt/c/SMEG/emu/wsl/stop_emu.sh >/dev/null 2>&1
SD=$HOME/smeg/repo/artifacts/c4/sd-c4.raw
truncate -s 16G $SD; ls -las $SD
cd ~; nohup setsid bash /mnt/c/SMEG/emu/wsl/upg_run.sh ${1:-5,9,4} 6 > /tmp/upg_run.log 2>&1 &
sleep 2; pgrep -af "upg_run|qemu-system" | grep -v pgrep | cut -c1-80
