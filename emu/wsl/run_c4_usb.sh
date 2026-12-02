#!/usr/bin/env bash
# Variante C4 avec une clé USB virtuelle branchée dès le démarrage (test de mise à jour native).
#   run_c4_usb.sh <image_usb.raw>     (journal /tmp/c4_run.log ; NAND = copie neuve de la pristine C4)
# La clé de travail est une copie jetable (~/smeg/usb/work.raw) : l'image source n'est jamais modifiée.
set -e
SRC=${1:?image USB}
WORK=$HOME/smeg/usb/work.raw
[ "${KEEP_USB:-0}" = 1 ] || rm -f "$WORK"
export SMEG_USB_MEDIA=$SRC SMEG_USB_WORKING_MEDIA=$WORK
export SMEG_TITLE="SMEG+ C4 - test mise a jour USB"
export FRESH=${FRESH:-1}
rm -f ~/smeg/repo/artifacts/phase3/c4_late.log
exec bash /mnt/c/SMEG/emu/wsl/launch_c4.sh > /tmp/c4_run.log 2>&1
