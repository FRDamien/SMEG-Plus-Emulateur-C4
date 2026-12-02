#!/usr/bin/env bash
# Applique nos patchs à la machine SMEG puis recompile qemu-system-ppc (copie dans l'arbre QEMU + ninja).
set -euo pipefail
cd ~/smeg/repo
git diff --quiet emulation/mpc5121e_smeg.c emulation/smeg_mcu_peer.h || echo "(fichiers deja modifies)"
python3 /mnt/c/SMEG/emu/wsl/patch_bench_clim.py emulation
python3 /mnt/c/SMEG/emu/wsl/patch_sdhc_dma.py emulation
python3 /mnt/c/SMEG/emu/wsl/patch_bench_clim_ecu.py emulation
python3 /mnt/c/SMEG/emu/wsl/patch_bench_hwid.py emulation
python3 /mnt/c/SMEG/emu/wsl/patch_pvr_frame_done.py emulation
cp emulation/mpc5121e_smeg.c emulation/smeg_mcu_peer.h emulation/smeg_sdhc.h emulation/smeg_bench_ecu.h sources/qemu/hw/ppc/
cd build/qemu && ninja -j 14 qemu-system-ppc 2>&1 | tail -3
