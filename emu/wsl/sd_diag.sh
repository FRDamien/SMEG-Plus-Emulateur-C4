#!/usr/bin/env bash
cd ~/smeg/repo
ls -la artifacts/phase4/*.raw artifacts/c4/*.raw 2>/dev/null
L=artifacts/phase3/interactive.serial.log
echo "== premiere erreur SD / contexte"
tr -cd '\11\12\15\40-\176' < $L | grep -an -m3 "BAD CMD\|SD read block ERROR" 
tr -cd '\11\12\15\40-\176' < $L | grep -ac "SD read block ERROR"
echo "== lignes SD (qemu log)"; grep -a -i "sd\b\|sdhc\|esdhc" artifacts/phase3/interactive.qemu.log | tail -8 | cut -c1-200
