#!/usr/bin/env python3
"""Essai en direct (usb-eem + faux téléphone) : tactile du mirror à l'arrêt puis EN ROULANT.
Les appuis reçus sont dans le journal du faux téléphone (logs/faux_telephone2.log, lignes « input »).
Vitesse forcée comme roulage3.py (r9=50 en 0x04c0b5e0 de CheckInstSpeed)."""
import sys, time, socket, subprocess, os, threading
REPO = os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO + '/emulation')
from run_usb_probe import RSP
P = REPO + '/artifacts/phase3/'; Q = P + 'interactive.qmp'
S = '/mnt/c/SMEG/logs/screens/'
SPEED = 0x04c0b5e0
T0 = time.time()
def log(m): print('%6.1fs %s %s' % (time.time() - T0, time.strftime('%H:%M:%S'), m), flush=True)
def ev(code, state):
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_set.py', Q, 'frontpanel-key-variant', '0'], capture_output=True)
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_set.py', Q, 'frontpanel-event', str((code << 8) | state)], capture_output=True)
def ui(*a): subprocess.run(['python3', 'emulation/ui_control.py', '--socket', Q, *a], cwd=REPO, capture_output=True)
def shot(n):
    ui('--screenshot', S + 'live_' + n + '.ppm')
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/ppm2png.py', S + 'live_' + n + '.ppm']); log('capture ' + n)
def clic(x, y): log('clic (%d,%d)' % (x, y)); ui('--settle', '0', '--click', str(x), str(y))

r = RSP(P + 'interactive.gdb'); r.s.settimeout(2)
def stop():
    r.s.sendall(b'\x03')
    try: r.recv()
    except Exception: pass
state = {'speed': False, 'end': False}
def setk(k, v): return lambda: (state.__setitem__(k, v), log('%s=%s' % (k, v)))
POINTS = [(100, 100), (400, 240), (700, 400)]
plan = [
    (1, lambda: (ev(0x15, 1), ev(0x15, 2))), (15, lambda: (ev(0x1b, 1), ev(0x1b, 2))),   # Audio puis Internet court
    (50, lambda: shot('2_arret')),
] + [(55 + 5 * i, (lambda p: lambda: clic(*p))(p)) for i, p in enumerate(POINTS)] + [
    (75, setk('speed', True)), (110, lambda: shot('3_roule')),
] + [(115 + 5 * i, (lambda p: lambda: clic(*p))(p)) for i, p in enumerate(POINTS)] + [
    (135, lambda: (ev(0x15, 1), ev(0x15, 2))), (150, lambda: (ev(0x1b, 1), ev(0x1b, 2))),  # en roulant : Audio -> Internet
    (185, lambda: shot('4_roule_reouvert')),
    (190, lambda: clic(400, 240)), (200, setk('speed', False)), (230, lambda: shot('5_arret')), (232, setk('end', True)),
]
stop(); r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1'); r.req(f'Z0,{SPEED:x},4')
for t, f in plan: threading.Timer(t, f).start()
while not state['end']:
    r.send('c')
    try: r.recv()
    except socket.timeout:
        stop(); continue
    pc = r.reg(64)
    if pc == SPEED and state['speed']: r.req('P9=00000032')
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
stop(); r.req(f'z0,{SPEED:x},4'); r.send('c'); log('fin')
