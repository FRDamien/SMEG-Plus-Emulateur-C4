#!/usr/bin/env bash
# Installe le paquet C4_mirror depuis la NAND d'origine, puis lance test_mirror.sh.
bash /mnt/c/SMEG/emu/wsl/etape_finale.sh /mnt/c/SMEG/repack/out/SMEG_PLUS_UPG_C4_mirror.zip > /tmp/upg_full_mirror.log 2>&1
cp /tmp/upg_full_mirror.log /mnt/c/SMEG/logs/upg_mirror.log
grep -q "captures faites" /tmp/upg_full_mirror.log || { echo "install mirror en echec"; exit 1; }
sleep 60
bash /mnt/c/SMEG/emu/wsl/test_mirror.sh mir > /mnt/c/SMEG/logs/test_mirror.log 2>&1
python3 /mnt/c/SMEG/emu/wsl/trace_mirror.py 45 > /mnt/c/SMEG/logs/trace_mirror_final.log 2>&1
echo "termine"
