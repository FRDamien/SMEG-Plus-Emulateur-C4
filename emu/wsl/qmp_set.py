#!/usr/bin/env python3
"""qmp_set.py <socket> <propriete> <valeur> [...] : qom-set sur /machine (attend la prise jusqu'a 60 s)."""
import json
import os
import socket
import sys
import time

sock = sys.argv[1]
for _ in range(600):
    if os.path.exists(sock):
        break
    time.sleep(0.1)
s = socket.socket(socket.AF_UNIX)
for _ in range(100):
    try:
        s.connect(sock)
        break
    except OSError:
        time.sleep(0.1)
f = s.makefile("rw")
f.readline()
f.write('{"execute":"qmp_capabilities"}\n')
f.flush()
f.readline()
args = sys.argv[2:]
for prop, val in zip(args[::2], args[1::2]):
    v = int(val, 0) if val[:2] == "0x" or val.isdigit() else val
    f.write(json.dumps({"execute": "qom-set",
                        "arguments": {"path": "/machine", "property": prop, "value": v}}) + "\n")
    f.flush()
    print(prop, val, f.readline().strip(), flush=True)
