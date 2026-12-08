#!/usr/bin/env python3
"""Point d'arrêt gdb sur C_GUI_WindowManager::SendMessageToGUI : relève (r4, r5) et l'en-tête du message.
Usage : sonde_smg.py [secondes=60] [max=400]   (sans rien écrire dans le code)"""
import sys, os, time, collections
REPO = os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO + '/emulation')
from run_usb_probe import RSP
SMG = int(os.environ.get('ADR', '0205852c'), 16)
FILTRE = tuple(int(x) for x in os.environ['FILTRE'].split(',')) if os.environ.get('FILTRE') else None
T = float(sys.argv[1]) if len(sys.argv) > 1 else 60; N = int(sys.argv[2]) if len(sys.argv) > 2 else 400
r = RSP(REPO + '/artifacts/phase3/interactive.gdb'); r.s.settimeout(5)
r.s.sendall(b'\x03')
try: r.recv()
except Exception: pass
r.req('qSupported'); r.req('?')
print('Z0', r.req('Z0,%x,4' % SMG))
vus = collections.Counter(); ex = {}
fin = time.time() + T; n = 0
def w(a, k): return int(r.req('m%x,%x' % (a, 4 * k)), 16).to_bytes(4 * k, 'big')
while time.time() < fin and n < N:
    r.send('c'); r.s.settimeout(max(1, fin - time.time()))
    try: r.recv()
    except Exception:
        r.s.sendall(b'\x03'); r.s.settimeout(5)
        try: r.recv()
        except Exception: pass
        break
    r.s.settimeout(5); n += 1
    r4, r5, r6 = r.reg(4), r.reg(5), r.reg(6)
    if os.environ.get('ADR'): print('r4..r8', [r.reg(k) for k in (4, 5, 6, 7, 8)], flush=True); n += 0
    r.req('z0,%x,4' % SMG); r.req('s'); r.req('Z0,%x,4' % SMG)   # repasser le point d'arrêt
    ln, buf = [int.from_bytes(w(r6 + o, 1), 'big') for o in (0xc, 0x10)]
    b = w(buf, 12) if buf else b''
    mots = [int.from_bytes(b[i:i + 4], 'big') for i in range(0, len(b), 4)]
    cle = (r4, r5, tuple(mots[:4]))
    if FILTRE and (r4, r5) != FILTRE: continue
    vus[cle] += 1; ex.setdefault(cle, (ln, b.hex()))
print('z0', r.req('z0,%x,4' % SMG)); r.send('c')
print(n, 'appels')
for (r4, r5, m), c in vus.most_common():
    ln, h = ex[(r4, r5, m)]
    print('r4=%-4d r5=%-4d x%-4d len=%-4d mots=%s | %s' % (r4, r5, c, ln, [hex(x) for x in m], h[32:96]))
