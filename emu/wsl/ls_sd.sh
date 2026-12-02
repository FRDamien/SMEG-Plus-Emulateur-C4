#!/usr/bin/env bash
cd ~/smeg/repo
python3 /mnt/c/SMEG/emu/wsl/vxsh.py artifacts/phase3/interactive.serial.sock 6 'ls "/sdhc:0"' 'ls "/sdhc:1"' 'ls "/sdhc:2"' "$@" 2>&1 | tr -cd '\11\12\15\40-\176' | grep -av "No CPU" | head -60
