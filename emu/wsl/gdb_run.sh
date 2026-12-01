#!/usr/bin/env bash
# gdb_run.sh <script.gdb> <secondes> [max_lignes] : s'attache, journalise, puis se détache (l'émulateur continue).
cd ~/smeg/repo && timeout --signal=INT --kill-after=20 ${2:-60} gdb-multiarch -q -batch -x "$1" -ex "detach" 2>&1 | grep -vE "^\[(Inferior|New Thread)|warning: No executable|Remote debugging" | head -${3:-400}
