#!/usr/bin/env python3
"""Écran noir du mirror aux arrêts (essai voiture du 07/12 midi : noir en arrivant à un stop et en
repartant). Émulateur, paquet 06, mirror déjà affiché. Vitesse forcée par gdb (r9 en 0x04c0b5e0 de
CheckInstSpeed) selon un programme : 50 km/h 30 s, 0 30 s, 50 30 s, 0 30 s ; capture toutes les 5 s
(logs/screens/stop_<t>.png) et nombre de connexions du relais. Usage : roule_stop.py"""
import sys, time, socket, subprocess, os, threading
REPO = os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO + '/emulation')
from run_usb_probe import RSP
P = REPO + '/artifacts/phase3/'; Q = P + 'interactive.qmp'; S = '/mnt/c/SMEG/logs/screens/'
SPEED = 0x04c0b5e0
PROG = [(0, 50), (30, 0), (60, 50), (90, 0), (120, None)]
T0 = time.time()
def log(m): print('%6.1fs %s %s' % (time.time() - T0, time.strftime('%H:%M:%S'), m), flush=True)
def ui(*a): subprocess.run(['python3', 'emulation/ui_control.py', '--socket', Q, *a], cwd=REPO, capture_output=True)
def conns():
    try: return open('/tmp/relais.log').read().count('connexion')
    except Exception: return -1
def shot(n):
    ui('--screenshot', S + n + '.ppm'); subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/ppm2png.py', S + n + '.ppm'])
    log('capture %s (connexions relais %d, vitesse %s)' % (n, conns(), state['v']))
r = RSP(P + 'interactive.gdb'); r.s.settimeout(2)
def stop():
    r.s.sendall(b'\x03')
    try: r.recv()
    except Exception: pass
state = {'v': 50, 'end': False}
def setv(v):
    if v is None: state['end'] = True
    else: state['v'] = v; log('vitesse -> %d km/h' % v)
for t, v in PROG: threading.Timer(t, setv, (v,)).start()
for t in range(2, 120, 5): threading.Timer(t, shot, ('stop_%03d' % t,)).start()
stop(); r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1'); r.req(f'Z0,{SPEED:x},4')
log('début')
while not state['end']:
    r.send('c')
    try: r.recv()
    except socket.timeout:
        stop(); continue
    pc = r.reg(64)
    if pc == SPEED: r.req('P9=%08x' % state['v'])
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
stop(); r.req(f'z0,{SPEED:x},4'); r.send('c'); log('fin')
