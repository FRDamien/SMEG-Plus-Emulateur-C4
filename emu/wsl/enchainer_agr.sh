#!/usr/bin/env bash
# Installe le paquet C4_mirror_agr (BT 800/250 + mirror + comodo) depuis la NAND d'origine, puis test_mirror.sh.
# Attendu en RAM : 0x01826638 = 39200320 (li r9,800), 0x0182664c = 380000fa (li r0,250).
bash /mnt/c/SMEG/emu/wsl/etape_finale.sh /mnt/c/SMEG/repack/out/SMEG_PLUS_UPG_C4_mirror_agr.zip > /tmp/upg_full_agr.log 2>&1
cp /tmp/upg_full_agr.log /mnt/c/SMEG/logs/upg_agr.log
grep -q "captures faites" /tmp/upg_full_agr.log || { echo "install agr en echec"; exit 1; }
sleep 60
bash /mnt/c/SMEG/emu/wsl/test_mirror.sh agr > /mnt/c/SMEG/logs/test_agr.log 2>&1
echo "termine"
