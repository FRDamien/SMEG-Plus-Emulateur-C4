#!/usr/bin/env bash
# Échantillonne le PC/LR via le moniteur QEMU de la session interactive.
M=~/smeg/repo/artifacts/phase3/interactive.monitor
for i in $(seq 1 ${1:-8}); do
  bash /mnt/c/SMEG/emu/wsl/qmon.sh $M "info registers" | tr -d '\r' | grep -aoE "NIP [0-9a-f]+ +LR [0-9a-f]+" | head -1
  sleep 1
done
