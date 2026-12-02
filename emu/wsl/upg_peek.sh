#!/usr/bin/env bash
# Coup d'œil : dernière activité du journal série de l'émulateur
L=$HOME/smeg/repo/artifacts/phase3/interactive.serial.log
tail -3 /tmp/upg_disp_fix.log; ls -l --time-style=+%T $L; date +%T
tr -cd '\11\12\15\40-\176' < $L | tail -${1:-5}
