#!/usr/bin/env bash
P=~/smeg/repo/artifacts/phase3
tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log | grep -a -i "browser\|BRO_\|webkit\|portal\|internet\|INT_E\|Too long" | sort | uniq -c | sort -rn | head -30
