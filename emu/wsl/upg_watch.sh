#!/usr/bin/env bash
# Extrait du journal série les lignes de la procédure de mise à jour (insertion clé, contrat, phases, erreurs).
L=$HOME/smeg/repo/artifacts/phase3/interactive.serial.log
tr -cd '\11\12\15\40-\176' < $L | grep -a -i -E "upgrade|UPG_|contract|trusted|ILLEGAL|KNOWN_KEY|plugin|PHASE|ctrl\.bin|harmon|userguide|bd0|must restart|ERROR" | grep -v -i "ssm_boot" | tail -${1:-40}
