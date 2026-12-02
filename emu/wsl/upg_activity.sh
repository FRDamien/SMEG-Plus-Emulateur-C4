#!/usr/bin/env bash
# Montre si la mise à jour progresse : date de dernière écriture NAND, taille du journal série, état QEMU.
cd ~/smeg/repo
echo "maintenant $(date +%T) | NAND modifiée $(stat -c %y artifacts/c4/nand-c4.raw | cut -c12-19) | journal $(stat -c %s artifacts/phase3/interactive.serial.log) o modifié $(stat -c %y artifacts/phase3/interactive.serial.log | cut -c12-19) | qemu $(pgrep -c qemu-system)"
