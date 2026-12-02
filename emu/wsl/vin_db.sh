#!/usr/bin/env bash
cd ~/smeg/repo
for f in artifacts/c4/payloads/USER_DATA/user_data/sqlite/up_config.sqlite $(find artifacts -name up_config.sqlite -path "*payload*" | grep -v c4 | head -2); do
 echo "== $f"; python3 - "$f" <<'PY'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1])
cols=[r[1] for r in c.execute("PRAGMA table_info(UP_Keys)")]; print(cols)
for r in c.execute("SELECT * FROM UP_Keys WHERE Section='supervisor' ORDER BY Name,Idx"): print(r)
PY
done
