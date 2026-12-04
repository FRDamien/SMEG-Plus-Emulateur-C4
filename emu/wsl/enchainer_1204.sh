#!/usr/bin/env bash
# Paquet C4 du 2026-12-04 (BT 800/250 + mirror passerelle + comodo + croix + Internet auto) : install depuis NAND d'origine puis tests.
Z=/mnt/c/SMEG/repack/out/SMEG_PLUS_UPG_C4_2026-12-04.zip
bash /mnt/c/SMEG/emu/wsl/etape_finale.sh $Z > /tmp/upg_full_1204.log 2>&1
cp /tmp/upg_full_1204.log /mnt/c/SMEG/logs/upg_1204.log
grep -q "captures faites" /tmp/upg_full_1204.log || { echo "install 1204 en echec"; exit 1; }
sleep 60
{
for a in 0x01826638 0x0182664c 0x027fedf4 0x021326f8 0x02889e00 0x02889f5c 0x028899e4; do
  echo "RAM $a : $(bash /mnt/c/SMEG/emu/wsl/lire_ram.sh $a | grep -o '0x[0-9a-f]\{8\}' | sed -n 1p)"; done
echo "attendu : 39200320 380000fa 38000006 487575a8 (BUILD) (HOOK) 00680074"
} > /mnt/c/SMEG/logs/test_1204_ram.log 2>&1
bash /mnt/c/SMEG/emu/wsl/test_mirror.sh t1204 > /mnt/c/SMEG/logs/test_1204.log 2>&1
sleep 20
bash /mnt/c/SMEG/emu/wsl/test_sortie_notice.sh t1204s 0x15 > /mnt/c/SMEG/logs/test_1204_sortie.log 2>&1
echo "termine"
