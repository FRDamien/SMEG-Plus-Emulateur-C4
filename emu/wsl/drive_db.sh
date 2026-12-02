#!/usr/bin/env bash
cd ~/smeg/repo
python3 - artifacts/c4/payloads/USER_DATA/user_data/sqlite/up_config.sqlite <<'PY'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1])
for r in c.execute("SELECT Section,Name,Idx,IntValue FROM UP_Keys WHERE Section='trip_computer' OR Name LIKE '%push_family%' OR Name LIKE '%push%' ORDER BY Section,Name"): print(r)
PY
