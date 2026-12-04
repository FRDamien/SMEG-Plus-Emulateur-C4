#!/usr/bin/env bash
# Paquet C4 2026-12-04c (24 patchs = 04b + H1 roulage) : install depuis NAND d'origine, RAM, touches, roulage simulé.
Z=/mnt/c/SMEG/repack/out/SMEG_PLUS_UPG_C4_2026-12-04c.zip
bash /mnt/c/SMEG/emu/wsl/etape_finale.sh $Z > /tmp/upg_full_1204c.log 2>&1
cp /tmp/upg_full_1204c.log /mnt/c/SMEG/logs/upg_1204c.log
grep -q "captures faites" /tmp/upg_full_1204c.log || { echo "install 1204c en echec"; exit 1; }
sleep 60
{ for a in 0x01826638 0x0182664c 0x027fedf4 0x021326f8 0x028899e4 0x02f47b50 0x02f479b4 0x02497b0c 0x02712e90 0x02889d20; do
  echo "RAM $a : $(bash /mnt/c/SMEG/emu/wsl/lire_ram.sh $a | grep -o '0x[0-9a-f]\{8\}' | sed -n 1p)"; done
  echo "attendu : 39200320 380000fa 38000006 487575a8 00680074 fe59526c ff55024c 9421fff0 48176e90 2f84003e"; } > /mnt/c/SMEG/logs/test_1204c_ram.log 2>&1
bash /mnt/c/SMEG/emu/wsl/test_touches.sh t04c > /mnt/c/SMEG/logs/test_1204c_touches.log 2>&1
python3 /mnt/c/SMEG/emu/wsl/roulage2.py r04c_mirr > /mnt/c/SMEG/logs/test_1204c_roulage.log 2>&1
python3 /mnt/c/SMEG/emu/wsl/roulage2.py r04c_notice NOMIRR >> /mnt/c/SMEG/logs/test_1204c_roulage.log 2>&1
echo "termine"
