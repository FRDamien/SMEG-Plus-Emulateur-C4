#!/usr/bin/env python3
"""vxcmd.py <sock> "<commande>" [timeout_s] : exécute une commande du shell VxWorks,
répond automatiquement au pager ("Type <CR> to continue") et imprime la sortie complète."""
import socket
import sys
import time

sock, cmd = sys.argv[1], sys.argv[2]
tmax = float(sys.argv[3]) if len(sys.argv) > 3 else 60
s = socket.socket(socket.AF_UNIX)
s.connect(sock)
s.settimeout(0.3)


def rd():
    try:
        return s.recv(65536)
    except socket.timeout:
        return b""


while rd():
    pass
s.sendall(cmd.encode() + b"\r")
buf, t0, last = b"", time.time(), time.time()
while time.time() - t0 < tmax:
    d = rd()
    if d:
        buf += d
        last = time.time()
        tail = buf[-200:]
        if b"Type <CR> to continue" in tail:
            buf = buf.replace(b"Type <CR> to continue, Q<CR> to stop:", b"")
            s.sendall(b"\r\n")
        elif tail.rstrip().endswith(b"->") and time.time() - t0 > 1:
            break
    elif time.time() - last > 8:
        break
out = buf.decode(errors="replace").replace("\r", "")
print("\n".join(l for l in out.split("\n") if "No CPU data available" not in l))
