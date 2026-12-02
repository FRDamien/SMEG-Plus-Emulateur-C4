#!/usr/bin/env bash
# Reprend une mise à jour en cours : attend la fin du boot courant (QEMU s'arrête au reboot demandé),
# sauve son journal, puis enchaîne les boots suivants (upg_cycle.sh) avec le contournement tUpgDisp.
#   upg_resume.sh [MB1,MB2,DB1=5,9,4] [nom_journal=upg_full_boot1]
P=$HOME/smeg/repo/artifacts/phase3; L=/mnt/c/SMEG/logs
while pgrep -f qemu-system >/dev/null; do sleep 15; done
tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log > $L/${2:-upg_full_boot1}.log
echo "${2:-upg_full_boot1} : $(grep -a -o -E 'End of upgrade[^>]*|must restart[^>]*|UPDATE_KO|FAILED!!|not correct to launch[^>]*' $L/${2:-upg_full_boot1}.log | sort -u | tr '\n' ' ')"
grep -a -q -E "End of upgrade|must restart" $L/${2:-upg_full_boot1}.log && { echo "FIN DE MISE A JOUR"; exit 0; }
pkill -f upg_disp_fix.sh; pkill -f "c4_panel.py|launch_c4.sh|launch_vehicle.sh"; sleep 3
export USB_IMG=$HOME/smeg/usb/upg_full.raw
( sleep 5; bash /mnt/c/SMEG/emu/wsl/upg_disp_fix.sh >> /tmp/upg_disp_fix.log 2>&1 ) &
bash /mnt/c/SMEG/emu/wsl/upg_cycle.sh "${1:-5,9,4}" 6 7200
