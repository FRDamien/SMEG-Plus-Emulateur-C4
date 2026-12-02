#!/usr/bin/env bash
cd ~/smeg/repo
grep -rln "SMEG SD DMA request" --include=*.c --include=*.h . | grep -v build
F=$(grep -rln "SMEG SD DMA request" --include=*.c . | grep -v build | head -1)
wc -l $F; grep -n "sd_\|SD_\|sdhc\|blk\|BLK" $F | head -120
