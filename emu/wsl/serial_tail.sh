#!/usr/bin/env bash
L=~/smeg/repo/artifacts/phase3/interactive.serial.log
ls -la $L; tr -cd '\11\12\15\40-\176' < $L | grep -av "No CPU data" | tail -${1:-40}
echo; tr -cd '\11\12\15\40-\176' < $L | grep -ac "No CPU data"
