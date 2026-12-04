#!/usr/bin/env bash
# Paquet C4 2026-12-04b (22 patchs) : install depuis NAND d'origine puis tests RAM, mirror, sortie, touches.
Z=/mnt/c/SMEG/repack/out/SMEG_PLUS_UPG_C4_2026-12-04b.zip
bash /mnt/c/SMEG/emu/wsl/etape_finale.sh $Z > /tmp/upg_full_1204b.log 2>&1
cp /tmp/upg_full_1204b.log /mnt/c/SMEG/logs/upg_1204b.log
grep -q "captures faites" /tmp/upg_full_1204b.log || { echo "install 1204b en echec"; exit 1; }
sleep 60
{ for a in 0x01826638 0x0182664c 0x027fedf4 0x021326f8 0x02889e00 0x02889f5c 0x028899e4 0x02f47b50 0x02f479b4 0x02497b0c; do
  echo "RAM $a : $(bash /mnt/c/SMEG/emu/wsl/lire_ram.sh $a | grep -o '0x[0-9a-f]\{8\}' | sed -n 1p)"; done
  echo "attendu : 39200320 380000fa 38000006 487575a8 (BUILD) (HOOK) 00680074 fe59526c ff55024c 9421fff0"; } > /mnt/c/SMEG/logs/test_1204b_ram.log 2>&1
bash /mnt/c/SMEG/emu/wsl/test_touches.sh t04b > /mnt/c/SMEG/logs/test_1204b_touches.log 2>&1
echo "termine"
