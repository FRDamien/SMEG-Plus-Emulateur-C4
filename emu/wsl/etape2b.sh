#!/usr/bin/env bash
# Étape 2 bis : NAND remise à l'état d'origine (comme la voiture avant mise à jour), SD de travail conservée (16 Gio),
# puis mise à jour native complète avec le paquet C4 Bluetooth + easter egg corrigé (somme meta_base).
R=$HOME/smeg/repo
cp $R/artifacts/c4/nand-c4.pristine.raw $R/artifacts/c4/nand-c4.raw
: > /tmp/upg_disp_fix.log
exec bash /mnt/c/SMEG/emu/wsl/upg_full.sh /mnt/c/SMEG/repack/out/SMEG_PLUS_UPG_C4_bt_egg.zip 5,9,4
