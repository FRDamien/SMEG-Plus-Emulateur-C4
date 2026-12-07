#!/usr/bin/env python3
"""Pendant N s (défaut 60) : début et fin de chargement de page du navigateur Internet (flux 2).
pageLoadStartedSLOT @04d17248, pageLoadedSLOT(bool ok = r4) @04d17e8c."""
import sys, os, time, socket
REPO = os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO + '/emulation')
from run_usb_probe import RSP
BP = {0x04d17248: 'début de chargement', 0x04d17e8c: 'fin de chargement'}
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 60
r = RSP(REPO + '/artifacts/phase3/interactive.gdb'); r.s.settimeout(2)
def stop():
    r.s.sendall(b'\x03')
    try: r.recv()
    except Exception: pass
stop(); r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
for a in BP: r.req(f'Z0,{a:x},4')
T0 = time.time()
while time.time() - T0 < DUR:
    r.send('c')
    try: r.recv()
    except socket.timeout:
        stop(); continue
    pc = r.reg(64)
    if pc in BP:
        print('%5.1fs %s %s' % (time.time() - T0, BP[pc], ('ok=%d' % (r.reg(4) & 0xff)) if pc == 0x04d17e8c else ''), flush=True)
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
stop()
for a in BP: r.req(f'z0,{a:x},4')
r.send('c'); print('fin')
