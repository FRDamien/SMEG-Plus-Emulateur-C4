#!/usr/bin/env python3
"""Clic dans le mirror EN ROULANT (vitesse forcée à 50 km/h, comme roulage3.py) : roule_clic.py X Y nom
Capture avant et après le clic : logs/screens/<nom>_avant.png, <nom>_apres.png."""
import sys, time, socket, subprocess, os, threading
REPO = os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO + '/emulation')
from run_usb_probe import RSP
P = REPO + '/artifacts/phase3/'; Q = P + 'interactive.qmp'; S = '/mnt/c/SMEG/logs/screens/'
X, Y, NOM = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
SPEED = 0x04c0b5e0
T0 = time.time()
def log(m): print('%6.1fs %s %s' % (time.time() - T0, time.strftime('%H:%M:%S'), m), flush=True)
def ui(*a): subprocess.run(['python3', 'emulation/ui_control.py', '--socket', Q, *a], cwd=REPO, capture_output=True)
def shot(n):
    ui('--screenshot', S + n + '.ppm'); subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/ppm2png.py', S + n + '.ppm']); log('capture ' + n)
r = RSP(P + 'interactive.gdb'); r.s.settimeout(2)
def stop():
    r.s.sendall(b'\x03')
    try: r.recv()
    except Exception: pass
state = {'end': False, 'vu': 0}
plan = [(20, lambda: shot(NOM + '_avant')), (24, lambda: (log('clic (%d,%d)' % (X, Y)), ui('--settle', '0', '--click', str(X), str(Y)))),
        (30, lambda: shot(NOM + '_apres')), (32, lambda: state.__setitem__('end', True))]
stop(); r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1'); r.req(f'Z0,{SPEED:x},4')
for t, f in plan: threading.Timer(t, f).start()
log('vitesse forcée 50 km/h')
while not state['end']:
    r.send('c')
    try: r.recv()
    except socket.timeout:
        stop(); continue
    pc = r.reg(64)
    if pc == SPEED: r.req('P9=00000032'); state['vu'] += 1
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
stop(); r.req(f'z0,{SPEED:x},4'); r.send('c'); log('fin (vitesse forcée %d fois)' % state['vu'])
