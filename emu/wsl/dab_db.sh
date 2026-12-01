#!/usr/bin/env bash
cd ~/smeg/repo
python3 - artifacts/phase3/payloads/USER_DATA/user_data/sqlite/up_config.sqlite <<'PY'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1])
for r in c.execute("SELECT Section,Name,Idx,IntValue FROM UP_Keys WHERE Name LIKE '%DAB%' OR Name LIKE '%dab%' OR Section LIKE '%dab%' OR Name LIKE '%TA%present%' ORDER BY Section,Name"): print(r)
PY
