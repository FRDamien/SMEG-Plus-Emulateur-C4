#!/usr/bin/env bash
# clim_click.sh X Y : clic écran, puis lignes MCU/NET/CAN nouvelles du journal QEMU.
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qemu.log; Pq=artifacts/phase3/interactive.qmp
n0=$(wc -l < $Q)
python3 emulation/ui_control.py --socket $Pq --click $1 $2 >/dev/null
sleep ${3:-4}
tail -n +$((n0+1)) $Q | grep -av "SD DMA\|SMEG SD cmd\|NFC" | cut -c1-200 | sort | uniq -c | sort -rn | head -25
