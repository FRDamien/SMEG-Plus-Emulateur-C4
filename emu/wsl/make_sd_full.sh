#!/usr/bin/env bash
# Carte SD virtuelle 2 Gio FAT32 = contenu installé par l'updater sur /sdhc:0 (sans cartes).
#   sd_dir/*      -> /            (Application, Data_Base, MCT_Resources, Rosace, SIRF)
#   SD_DIR_TTS/*  -> /Data_Base/TTS/   (chaîne updater "/Data_Base/TTS/" + relevé réel bousqi)
set -euo pipefail
cd ~/smeg/repo
OUT=artifacts/phase4/sd-full.raw; F=artifacts/phase2/filesystems/NAV
[ -e $OUT ] && { echo "existe deja: $OUT"; exit 0; }
SIZE=$((2048*1024*1024)); FIRST=2048; SECT=$((SIZE/512-FIRST))
python3 - $OUT $SIZE $FIRST $SECT <<'PY'
import struct,sys
out,size,first,sect=sys.argv[1],*map(int,sys.argv[2:])
mbr=bytearray(512); mbr[446:462]=struct.pack('<B3sB3sII',0,b'\xfe\xff\xff',0x0c,b'\xfe\xff\xff',first,sect); mbr[510:]=b'\x55\xaa'
with open(out,'xb') as f: f.truncate(size); f.write(mbr)
PY
mkfs.vfat -F 32 -n SMEG_SD --offset $FIRST $OUT $((SECT/2)) >/dev/null
IMG="$OUT@@$((FIRST*512))"
export MTOOLS_SKIP_CHECK=1
mcopy -s -i "$IMG" $F/sd_dir/* ::/
mmd -i "$IMG" ::/Data_Base/TTS 2>/dev/null || true
mcopy -s -i "$IMG" $F/SD_DIR_TTS/* ::/Data_Base/TTS/
mdir -i "$IMG" ::/ ; mdir -i "$IMG" ::/Data_Base | tail -8
echo "fichiers source: $(find $F/sd_dir $F/SD_DIR_TTS -type f | wc -l)"; echo "fichiers SD: $(mdir -/ -b -i "$IMG" ::/ | grep -vc '/$')"
