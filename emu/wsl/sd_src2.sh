#!/usr/bin/env bash
cd ~/smeg/repo/sources/qemu/hw/ppc
ls smeg_sdhc* ../sd/smeg* 2>/dev/null; F=$(ls smeg_sdhc.c ../sd/smeg_sdhc.c 2>/dev/null | head -1); echo F=$F
wc -l smeg_sdhc.h $F 2>/dev/null
sed -n 760,800p mpc5121e_smeg.c; sed -n 870,960p mpc5121e_smeg.c
