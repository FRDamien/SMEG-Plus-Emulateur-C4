#!/usr/bin/env bash
# Paquet C4 2026-12-06 (04c + B1 touche inversée, H1'', CAVE_E carrousel/PAN, P3) : install NAND d'origine, RAM, touches, roulage.
Z=/mnt/c/SMEG/repack/out/SMEG_PLUS_UPG_C4_2026-12-06.zip
bash /mnt/c/SMEG/emu/wsl/etape_finale.sh $Z > /tmp/upg_full_1206.log 2>&1
cp /tmp/upg_full_1206.log /mnt/c/SMEG/logs/upg_1206.log
grep -q "captures faites" /tmp/upg_full_1206.log || { echo "install 1206 en echec"; exit 1; }
sleep 60
{ for a in 0x01826638 0x0182664c 0x027fedf4 0x021326f8 0x02f47b50 0x02f47b54 0x02f47b5c 0x02f479b4 0x02712e90 0x02889d20 0x02497b60 0x027e9040 0x02889b60 0x02889bf0; do
  echo "RAM $a : $(bash /mnt/c/SMEG/emu/wsl/lire_ram.sh $a | grep -o '0x[0-9a-f]\{8\}' | sed -n 1p)"; done
  echo "attendu : 39200320 380000fa 38000006 487575a8 fe59526c ff550050 fe595450 ff55024c 48176e90 2f84003e 483f2090 480a0b20 813f0018 3d200367"; } > /mnt/c/SMEG/logs/test_1206_ram.log 2>&1
bash /mnt/c/SMEG/emu/wsl/test_touches_1206.sh t06 > /mnt/c/SMEG/logs/test_1206_touches.log 2>&1
python3 /mnt/c/SMEG/emu/wsl/roulage3.py r06 > /mnt/c/SMEG/logs/test_1206_roulage.log 2>&1
echo "termine"
