#!/usr/bin/env bash
cd ~/smeg/repo; S=artifacts/phase3/interactive.serial.sock
[ -S $S ] && echo "socket OK"
tr -cd '\11\12\15\40-\176' < artifacts/phase3/interactive.serial.log | grep -ac "StaticUpgradeDisplayTask"
tr -cd '\11\12\15\40-\176' < artifacts/phase3/interactive.serial.log | grep -a -o ".\{20\}UpgradeDisplay.\{20\}" | head -3
