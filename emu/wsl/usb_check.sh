#!/usr/bin/env bash
# Vérifie si l'émulateur en marche a une clé USB : arguments QEMU + traces du journal série.
pgrep -af qemu-system | grep -v pgrep | tr ' ' '\n' | grep -i "usb" | head -5
echo "---"
tr -cd '\11\12\15\40-\176' < ~/smeg/repo/artifacts/phase3/interactive.serial.log | grep -a -n "/bd0\|usb2Msc - Mounting\|UpgradeStart\|abs_symbols_nav" | head -10
