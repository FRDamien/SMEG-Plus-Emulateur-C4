#!/usr/bin/env bash
cd ~/smeg/repo
Q=artifacts/phase3/interactive.qemu.log
grep -an -m1 "wrong state" $Q; N=$(grep -an -m1 "wrong state" $Q | cut -d: -f1)
grep -ac "wrong state" $Q
sed -n "$((N-25)),$((N+3))p" $Q | cut -c1-220
echo "== serial avant 1re erreur"
tr -cd '\11\12\15\40-\176' < artifacts/phase3/interactive.serial.log | grep -av "No CPU" | sed -n 590,626p
echo "== fichiers du modele SD"; ls hw/sd 2>/dev/null | head; grep -rln "esdhc\|ESDHC" --include=*.c . 2>/dev/null | grep -v "^./build" | head
