#!/usr/bin/env bash
Q=/tmp/sdtrace.qemu.log
ls -la $Q
M=$(grep -an -m1 "wrong state" $Q | cut -d: -f1); echo first_wrong=$M
sed -n "$((M-60)),$((M+6))p" $Q | grep -a "SMEG SD cmd\|wrong\|SD DMA" | cut -c1-160 | tail -40
