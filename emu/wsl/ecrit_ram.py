#!/usr/bin/env python3
"""Écrit en RAM (gdb) des entrées de patch JSON après vérification des octets d'origine.
Usage : ecrit_ram.py fichier.json [orig]   (orig : remet les octets d'origine)"""
import sys, os, json
REPO = os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO + '/emulation')
from run_usb_probe import RSP
ps = json.load(open(sys.argv[1])); back = sys.argv[2:3] == ['orig']; force = sys.argv[2:3] == ['force']
ps = ps['patches'] if isinstance(ps, dict) else ps
r = RSP(REPO + '/artifacts/phase3/interactive.gdb'); r.s.settimeout(5)
r.s.sendall(b'\x03')
try: r.recv()
except Exception: pass
r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
for p in ps:
    a = int(p['addr'], 16); o, n = (p['new'], p['orig']) if back else (p['orig'], p['new'])
    cur = r.req('m%x,%x' % (a, len(o) // 2))
    if cur == n: print('%08x déjà écrit' % a); continue
    if cur != o and not force: print('%08x INATTENDU : %s' % (a, cur[:32])); continue
    print('%08x %s' % (a, r.req('M%x,%x:%s' % (a, len(n) // 2, n))), 'relu', r.req('m%x,%x' % (a, len(n) // 2)) == n)
r.send('c'); print('repris')
