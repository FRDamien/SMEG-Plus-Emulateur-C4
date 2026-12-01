#!/usr/bin/env bash
cd ~/smeg/repo
python3 - artifacts/phase3/payloads/USER_DATA/user_data/sqlite/up_config.sqlite <<'PY'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1])
for r in c.execute("SELECT Section,Name,IntValue FROM UP_Keys WHERE (Section='drive' AND (Name LIKE '%family' OR Name LIKE '%present')) OR Name IN ('Speed_limiter_conf','Rear_Park_Menu','Speed_Limiter_Stop') ORDER BY Name"): print(r)
PY
