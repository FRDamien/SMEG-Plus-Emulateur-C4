#!/usr/bin/env bash
# Envoie une commande au moniteur QEMU : qmon.sh <socket> "<commande>"
python3 - "$1" "$2" <<'PY'
import socket,sys,time
s=socket.socket(socket.AF_UNIX);s.connect(sys.argv[1]);time.sleep(.3);s.recv(4096)
s.sendall((sys.argv[2]+"\n").encode());time.sleep(1)
try: print(s.recv(65536).decode(errors="replace"))
except Exception as e: print(e)
PY
