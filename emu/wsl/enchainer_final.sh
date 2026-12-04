#!/usr/bin/env bash
# Attend la fin du test en cours (fichier /tmp/upg_full.log : « captures faites »), teste patchs + comodo, puis installe le paquet final.
until grep -q "captures faites\|jamais demarree\|KO\|non vue" /tmp/upg_full.log; do sleep 20; done
cp /tmp/upg_full.log /mnt/c/SMEG/logs/upg_comodo_fr.log
grep -q "captures faites" /tmp/upg_full.log || { echo "test comodo_fr en echec, pas d'enchainement"; exit 1; }
sleep 60
bash /mnt/c/SMEG/emu/wsl/test_patchs.sh cf > /mnt/c/SMEG/logs/test_patchs_cf.log 2>&1
bash /mnt/c/SMEG/emu/wsl/test_comodo.sh comodo > /mnt/c/SMEG/logs/test_comodo.log 2>&1
bash /mnt/c/SMEG/emu/wsl/etape_finale.sh /mnt/c/SMEG/repack/out/SMEG_PLUS_UPG_C4_final.zip > /tmp/upg_full_final.log 2>&1
