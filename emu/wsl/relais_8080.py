#!/usr/bin/env python3
"""Relais TCP dans WSL : 127.0.0.1:8080 -> <passerelle Windows>:8080 (faux téléphone TestServer lancé sous Windows).
Le slirp de QEMU (usb-eem, MODE=smeg) envoie 192.168.0.2:8080 vers le 127.0.0.1 de WSL.
Usage : relais_8080.py [hote_dest] [port_dest=8080] [ecoute=127.0.0.1] [port_ecoute=8080]
(défaut : passerelle par défaut de WSL). Sous Windows : relais_8080.py 127.0.0.1 8081 0.0.0.0 8082 (vers adb forward)."""
import socket, subprocess, sys, threading

dst = sys.argv[1] if len(sys.argv) > 1 else subprocess.run(['ip', 'route'], capture_output=True, text=True).stdout.split()[2]
DP = int(sys.argv[2]) if len(sys.argv) > 2 else 8080
LH = sys.argv[3] if len(sys.argv) > 3 else '127.0.0.1'
LP = int(sys.argv[4]) if len(sys.argv) > 4 else 8080


def pipe(a, b):
    try:
        while True:
            d = a.recv(65536)
            if not d: break
            b.sendall(d)
    except OSError: pass
    for s in (a, b):
        try: s.shutdown(socket.SHUT_RDWR)
        except OSError: pass


srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind((LH, LP)); srv.listen(32)
print('relais %s:%d -> %s:%d' % (LH, LP, dst, DP), flush=True)
while True:
    c, a = srv.accept()
    try: u = socket.create_connection((dst, DP), timeout=5); u.settimeout(None)
    except OSError as e: print('connexion impossible :', e, flush=True); c.close(); continue
    print('connexion de', a, flush=True)
    threading.Thread(target=pipe, args=(c, u), daemon=True).start()
    threading.Thread(target=pipe, args=(u, c), daemon=True).start()
