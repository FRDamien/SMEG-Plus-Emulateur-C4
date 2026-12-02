#!/usr/bin/env bash
# Indique si le journal série de QEMU grossit encore (sur N secondes) et ce qu'il dit en dernier.
F=~/smeg/repo/artifacts/phase3/interactive.serial.log
a=$(stat -c%s $F); echo "derniere ecriture : $(stat -c%y $F | cut -c12-19), maintenant $(date +%T)"
sleep ${1:-45}; b=$(stat -c%s $F); echo "taille $a -> $b"
tail -c 300 $F | tr -cd '\11\12\15\40-\176' | tail -3
top -bn1 | grep qemu | head -1
