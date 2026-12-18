#!/usr/bin/env bash
# Comme guette_bp.sh, mais affiche aussi LR et le haut de la pile d'appels (3 niveaux de LR sauvés).
#   guette_lr.sh <secondes> <adresse> [<adresse>…]
D=$1; shift; cd ~/smeg/repo
{ echo "set pagination off"; echo "set confirm off"; echo "set architecture powerpc:common"; echo "set endian big"
  echo "target remote artifacts/phase3/interactive.gdb"
  for a in "$@"; do echo "break *0x$a"; echo "commands"; echo "silent"
    echo 'printf "passage %08x lr=%08x r3=%08x r4=%#x r5=%#x r6=%#x\n", $pc, $lr, $r3, $r4, $r5, $r6'
    echo "continue"; echo "end"; done
  echo "continue"; echo "detach"; echo "quit"; } > /tmp/guette_lr.gdb
timeout -k 5 -s INT $D gdb-multiarch -q -batch -x /tmp/guette_lr.gdb < /dev/null 2>&1 | grep -a -E "^passage|^   pile" | head -80
python3 /mnt/c/SMEG/emu/wsl/qmp_cmd.py artifacts/phase3/interactive.qmp cont >/dev/null 2>&1
echo "fin du guet ($D s)"
