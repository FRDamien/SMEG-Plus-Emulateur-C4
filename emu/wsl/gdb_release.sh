#!/usr/bin/env bash
# Libère une VM restée en pause par une session GDB interrompue : connexion puis détachement.
cd ~/smeg/repo
pkill -f "gdb-multiarc[h]" 2>/dev/null
timeout 30 gdb-multiarch -q -batch -ex "set architecture powerpc:common" -ex "set endian big" \
  -ex "target remote artifacts/phase3/interactive.gdb" -ex "detach" 2>&1 | grep -iE "detach|error" 
bash /mnt/c/SMEG/emu/wsl/qmon.sh artifacts/phase3/interactive.monitor "info status" | grep -a "VM status"
