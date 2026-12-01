#!/usr/bin/env bash
# Écrit le logo de démarrage Citroën dans la NAND émulée, par la fonction native du diagnostic
# (C_DiagImp::ReplaceAndVerifyBootScreen @015c7f4c -> WriteNANDLogoAndAlerts), comme l'outil du garage.
cd ~/smeg/repo
python3 /mnt/c/SMEG/emu/wsl/vxsh.py artifacts/phase3/interactive.serial.sock 20 @/mnt/c/SMEG/emu/wsl/logo_citroen.cmd 2>&1 | tr -cd '\11\12\15\40-\176' | grep -v "No CPU" | tail -40
