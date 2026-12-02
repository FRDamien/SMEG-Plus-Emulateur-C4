#!/usr/bin/env python3
"""qmp_cmd.py <socket> <commande> ['{"arg":..}'] : envoie une commande QMP brute et affiche la réponse.
Ex. : qmp_cmd.py interactive.qmp device_del '{"id":"benchusb"}'   (débrancher la clé USB à chaud)"""
import json
import socket
import sys

s = socket.socket(socket.AF_UNIX)
s.connect(sys.argv[1])
f = s.makefile("rw")
f.readline()
f.write('{"execute":"qmp_capabilities"}\n')
f.flush()
f.readline()
cmd = {"execute": sys.argv[2]}
if len(sys.argv) > 3:
    cmd["arguments"] = json.loads(sys.argv[3])
f.write(json.dumps(cmd) + "\n")
f.flush()
for _ in range(5):
    line = f.readline().strip()
    if '"return"' in line or '"error"' in line:
        print(line)
        break
