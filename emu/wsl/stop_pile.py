#!/usr/bin/env python3
"""Qui recharge le mirror quand la vitesse passe 0 <-> 50 ? Vitesse forcée (comme roule_stop.py) :
50 km/h 20 s puis 0 20 s puis 50 20 s ; points d'arrêt sur CreateEmbeddedWebView, loadUrl,
refreshPage, H1'' ; à chaque passage : PC, LR et 6 adresses de retour de la pile (chaîne r1)."""
import sys, time, socket, subprocess, os, threading, struct, bisect
REPO = os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO + '/emulation')
from run_usb_probe import RSP
P = REPO + '/artifacts/phase3/'
SPEED = 0x04c0b5e0
BPS = {0x02712e90: 'CreateEmbeddedWebView', 0x04d23ff8: 'BrowserWrapper::loadUrl',
       0x04d16cb4: 'BrowserWrapper::refreshPage', 0x02889d20: "H1''", 0x04d17248: 'pageLoadStartedSLOT'}
syms = []
for f in ('/mnt/c/SMEG/ghidra_scripts/nav_symbols.sym', '/mnt/c/SMEG/ghidra_scripts/nav_internet_symbols.sym'):
    for l in open(f, errors='ignore'):
        p = l.split()
        if len(p) >= 3:
            try: syms.append((int(p[0], 16), p[2]))
            except ValueError: pass
syms.sort(); addrs = [a for a, _ in syms]
def name(a):
    i = bisect.bisect_right(addrs, a) - 1
    return '%08x %s+0x%x' % (a, syms[i][1][:70], a - syms[i][0]) if i >= 0 else '%08x' % a
PROG = [(0, 50), (20, 0), (40, 50), (60, None)]
T0 = time.time()
def log(m): print('%6.1fs %s' % (time.time() - T0, m), flush=True)
r = RSP(P + 'interactive.gdb'); r.s.settimeout(2)
def stop():
    r.s.sendall(b'\x03')
    try: r.recv()
    except Exception: pass
state = {'v': 50, 'end': False}
def setv(v):
    if v is None: state['end'] = True
    else: state['v'] = v; log('===== vitesse -> %d km/h' % v)
for t, v in PROG: threading.Timer(t, setv, (v,)).start()
def mem32(a):
    h = r.req('m%x,4' % a)
    try: return struct.unpack('>I', bytes.fromhex(h))[0]
    except Exception: return 0
stop(); r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
for a in [SPEED] + list(BPS): r.req(f'Z0,{a:x},4')
n = {}
while not state['end']:
    r.send('c')
    try: r.recv()
    except socket.timeout:
        stop(); continue
    pc = r.reg(64)
    if pc == SPEED: r.req('P9=%08x' % state['v'])
    elif pc in BPS:
        n[pc] = n.get(pc, 0) + 1
        if n[pc] <= 12:
            lr = r.reg(67); sp = r.reg(1); ch = []
            fp = mem32(sp)
            for _ in range(7):
                if not fp: break
                ch.append(mem32(fp + 4)); fp = mem32(fp)
            log('%s (n=%d) LR=%s\n        ' % (BPS[pc], n[pc], name(lr)) + '\n        '.join(name(x) for x in ch))
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
stop()
for a in [SPEED] + list(BPS): r.req(f'z0,{a:x},4')
r.send('c'); log('fin ; passages : ' + str({BPS[k]: v for k, v in n.items()}))
