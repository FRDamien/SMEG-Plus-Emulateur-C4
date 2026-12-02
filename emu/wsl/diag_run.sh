#!/usr/bin/env bash
L=~/smeg/repo/artifacts/phase3/interactive.serial.log
ls -la $L; df -h ~ | tail -1; cat /tmp/c4_run.log | tr -cd '\11\12\15\40-\176' | grep -v CheckTheSize | tail -15
tr -cd '\11\12\15\40-\176' < $L | grep -a -v CheckTheSize | tail -40
echo; tr -cd '\11\12\15\40-\176' < $L | grep -a -c CheckTheSize
tr -cd '\11\12\15\40-\176' < $L | grep -a -n -m3 -B8 CheckTheSize | head -40
