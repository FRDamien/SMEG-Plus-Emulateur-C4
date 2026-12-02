#!/usr/bin/env bash
# Fabrique une clé USB virtuelle (image FAT32) contenant un paquet de mise à jour SMEG_PLUS_UPG.
#   make_usb_upg.sh <paquet.zip (chemin Windows /mnt/c/...)> <image.raw> [taille_Mo]
# Le zip est extrait dans un dossier temporaire WSL puis copié avec mtools (aucun montage, aucun sudo).
set -euo pipefail
ZIP=$1 IMG=$2 SIZE=${3:-2048}
T=$(mktemp -d ~/smeg/usb_extract.XXXX)
trap 'rm -rf "$T"' EXIT
python3 -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$ZIP" "$T"
[ -d "$T/SMEG_PLUS_UPG" ] || { echo "pas de SMEG_PLUS_UPG/ dans $ZIP"; exit 1; }
rm -f "$IMG"
truncate -s ${SIZE}M "$IMG"
# Une partition FAT32 (type 0x0c) commençant à 1 Mo, comme une clé du commerce.
printf 'label: dos\nstart=2048, type=c\n' | sfdisk -q "$IMG"
mformat -i "$IMG@@1M" -F -v SMEGUPG ::
mcopy -i "$IMG@@1M" -s "$T/SMEG_PLUS_UPG" ::/
mdir -i "$IMG@@1M" ::/SMEG_PLUS_UPG | tail -3
echo "image prete : $IMG"
