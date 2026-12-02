#!/usr/bin/env bash
# Test final : NAND d'origine (comme la voiture), SD 16 Gio gardée, paquet C4 FR seul + 3 patchs (BT, easter egg, comodo).
R=$HOME/smeg/repo
for p in $(pgrep -f "emu/wsl/(upg_full|upg_run|upg_confirm|upg_shots|upg_disp_fix).sh"); do [ $p != $$ ] && kill $p; done
pkill -f "c4_panel.py|launch_c4.sh|launch_vehicle.sh"; pkill -f qemu-system-ppc; sleep 3
cp $R/artifacts/c4/nand-c4.pristine.raw $R/artifacts/c4/nand-c4.raw
: > /tmp/upg_disp_fix.log
exec bash /mnt/c/SMEG/emu/wsl/upg_full.sh /mnt/c/SMEG/repack/out/SMEG_PLUS_UPG_C4_bt_egg_comodo_fr.zip 5,9,4
