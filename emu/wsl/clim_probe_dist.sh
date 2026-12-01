#!/usr/bin/env bash
for v in 2 3 4; do bash /mnt/c/SMEG/emu/wsl/clim_set_shot.sh 0300000d0d00${v}0 clim_dist$v; done
cd /mnt/c/SMEG/logs/screens && python3 /mnt/c/SMEG/emu/wsl/ppm2png.py clim_dist2.ppm clim_dist3.ppm clim_dist4.ppm
