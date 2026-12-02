#!/usr/bin/env bash
cd ~/smeg/repo
grep -n -i "vin" emulation/mpc5121e_smeg.c emulation/smeg_mcu_peer.h emulation/ui_control.py 2>/dev/null | grep -iv "ving\|vine\|vinc\|driv\|previn" | head -20
grep -rn -i "antitheft\|jammed" emulation/*.py emulation/*.c emulation/*.h docs 2>/dev/null | head -10
ls emulation | head -50
