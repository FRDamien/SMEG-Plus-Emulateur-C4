#!/usr/bin/env python3
"""Trace de C_HMI_ClientDesktopFsm::ShowApplication(appli, mode) @0228a3ec pendant une suite de touches :
à l'entrée, appli courante (this+0x50e2c), mode courant (this+0x50e8c), appli et mode demandés.
But (18/12) : savoir par où passe le comodo quand il arrive sur la page Internet, et si l'ouverture du
mirror (INT_OPEN_HELP_MENU) rappelle ShowApplication(8) (risque de boucle pour « Internet = mirror partout »).
Usage : trace_showapp.py <scenario>   scenarios : comodo, internet, tout"""
import sys, time, socket, subprocess, os, threading
REPO = os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO + '/emulation')
from run_usb_probe import RSP
P = REPO + '/artifacts/phase3/'; Q = P + 'interactive.qmp'; S = '/mnt/c/SMEG/logs/screens/'
ENTREE = 0x0228a3ec
T0 = time.time()
def log(m): print('%6.1fs %s' % (time.time() - T0, m), flush=True)
def ev(code, st):
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_set.py', Q, 'frontpanel-key-variant', '0'], capture_output=True)
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_set.py', Q, 'frontpanel-event', str((code << 8) | st)], capture_output=True)
def shot(n):
    subprocess.run(['python3', 'emulation/ui_control.py', '--socket', Q, '--screenshot', S + n + '.ppm'], cwd=REPO, capture_output=True)
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/ppm2png.py', S + n + '.ppm']); log('capture ' + n)
def court(c, nom): ev(c, 1); ev(c, 2); log('>> ' + nom)
def comodo(): ev(0x30, 1); ev(0x30, 2); log('>> comodo court')

SC = sys.argv[1] if len(sys.argv) > 1 else 'tout'
def plan():
    time.sleep(2)
    if SC in ('comodo', 'tout'):
        court(0x15, 'Audio'); time.sleep(12)
        for k in range(8):
            comodo(); time.sleep(10); shot('tsa_comodo%d' % k)
    if SC == 'ra3':     # Internet = mirror partout (RA3 écrit en RAM)
        court(0x15, 'Audio'); time.sleep(12); shot('ra3_0_audio')
        comodo(); time.sleep(12); shot('ra3_1_nav')
        comodo(); time.sleep(4); shot('ra3_2_internet_4s'); time.sleep(16); shot('ra3_2_internet_20s')
        comodo(); time.sleep(12); shot('ra3_3_apres')
        court(0x15, 'Audio'); time.sleep(12)
        court(0x1b, 'Internet court'); time.sleep(4); shot('ra3_4_court_4s'); time.sleep(16); shot('ra3_4_court_20s')
        comodo(); time.sleep(12); shot('ra3_5_comodo_apres_court')
        court(0x15, 'Audio'); time.sleep(12)
        ev(0x1b, 1); time.sleep(1.5); ev(0x1b, 4); log('>> Internet long'); time.sleep(20); shot('ra3_6_long')
        court(0x15, 'Audio'); time.sleep(10)
    if SC == 'A':     # paquet 1211 tel quel : mirror par Internet court puis comodo
        court(0x15, 'Audio'); time.sleep(12)
        court(0x1b, 'Internet court'); time.sleep(30); shot('A1_mirror')
        comodo(); time.sleep(30); shot('A2_comodo')
        court(0x15, 'Audio'); time.sleep(20); shot('A3_audio')
    if SC == 'B':     # avec RA3 : comodo jusqu'à Internet, puis comodo, puis Audio
        comodo(); time.sleep(20); shot('B0')
        comodo(); time.sleep(30); shot('B1_internet')
        comodo(); time.sleep(30); shot('B2_comodo')
        court(0x15, 'Audio'); time.sleep(20); shot('B3_audio')
    if SC == 'depuis_mirror':   # comodo quand notre page est affichée
        for k in range(3):
            comodo(); time.sleep(15); shot('dm_%d' % k)
    if SC in ('internet', 'tout'):
        court(0x15, 'Audio'); time.sleep(12)
        court(0x1b, 'Internet court (mirror)'); time.sleep(25); shot('tsa_int_court')
        ev(0x1b, 1); time.sleep(1.5); ev(0x1b, 4); log('>> Internet long'); time.sleep(25); shot('tsa_int_long')
        court(0x15, 'Audio'); time.sleep(12)
    state['end'] = True

r = RSP(P + 'interactive.gdb'); r.s.settimeout(2)
def stop():
    r.s.sendall(b'\x03')
    try: r.recv()
    except Exception: pass
def mem(a, n): return r.req(f'm{a:x},{n:x}')
def w(a): return int(mem(a, 4), 16)
stop(); r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
r.req(f'Z0,{ENTREE:x},4')
state = {'end': False}
threading.Thread(target=plan, daemon=True).start()
while not state['end']:
    r.send('c')
    try: r.recv()
    except socket.timeout:
        stop(); continue
    pc = r.reg(64)
    if pc == ENTREE:
        th, r4, r5 = r.reg(3), r.reg(4), r.reg(5)
        log('ShowApplication : courante %d (mode %d) -> appli %d mode %d ; MIRR=%08x' % (
            w(th + 0x50e2c), w(th + 0x50e8c), w(r4), w(r5), w(0x0377d700)))
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
stop(); r.req(f'z0,{ENTREE:x},4'); r.send('c')
log('fin')
