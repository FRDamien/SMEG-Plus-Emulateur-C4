#!/usr/bin/env bash
# Résume les phases visibles dans le journal série courant.
tr -cd '\11\12\15\40-\176' < ~/smeg/repo/artifacts/phase3/interactive.serial.log | grep -a -E 'Phase|SD_DIR|Uncompress|session.conf|UpgradeStart|End of|UntarBlock|ERROR' | grep -v "Harmon\|GetDiagConfig" | tail -${1:-12}
