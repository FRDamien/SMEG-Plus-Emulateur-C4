#!/usr/bin/env bash
cd ~/smeg/repo; L=artifacts/phase3/interactive.serial.log
tr -cd '\11\12\15\40-\176' < $L | grep -av "No CPU" > /tmp/ser.txt
N=$(grep -an -m1 "Read try\|BAD CMD" /tmp/ser.txt | cut -d: -f1); echo first=$N
sed -n "$((N-25)),$((N+8))p" /tmp/ser.txt
Q=artifacts/phase3/interactive.qemu.log
M=$(grep -an -m1 "wrong state" $Q | cut -d: -f1)
echo "== qemu avant 1re wrong state (hors DMA)"; sed -n "$((M-400)),$((M))p" $Q | grep -av "SD DMA request\|NFC" | tail -15 | cut -c1-200
