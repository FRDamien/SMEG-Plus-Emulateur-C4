#!/usr/bin/env python3
"""Envoie des commandes au shell VxWorks via la prise serie.
Usage: vxsh.py <sock> <attente_s> "cmd1" @fichier_de_commandes ...
"""
import socket, sys, time

s = socket.socket(socket.AF_UNIX)
s.connect(sys.argv[1])
s.settimeout(0.5)


def drain(t):
    out = b""
    end = time.time() + t
    while time.time() < end:
        try:
            d = s.recv(65536)
            if d:
                out += d
        except socket.timeout:
            pass
    return out


cmds = []
for a in sys.argv[3:]:
    if a.startswith("@"):
        cmds += [l.rstrip("\r\n") for l in open(a[1:], encoding="utf-8") if l.strip()]
    else:
        cmds.append(a)
drain(0.5)
for c in cmds:
    s.sendall(c.encode() + b"\r")
    print(drain(float(sys.argv[2])).decode(errors="replace").replace("\r", ""))
