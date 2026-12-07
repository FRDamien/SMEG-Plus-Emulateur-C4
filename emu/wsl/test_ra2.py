#!/usr/bin/env python3
"""Essai du repli a2 (paquet 06b) dans QEMU sans réinstaller : écrit RA2 en mémoire par gdb, puis simule la
fin d'une marche arrière (ancien mode 0x18(r31) forcé à 6 dans C_HMI_ClientDesktopFsm::ShowApplication quand
l'appli montrée est la 8). Captures : logs/screens/ra2_*.png (écran émulé)."""
import sys, time, socket, subprocess, os, threading, json
REPO = os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO + '/emulation')
from run_usb_probe import RSP
P = REPO + '/artifacts/phase3/'; Q = P + 'interactive.qmp'; S = '/mnt/c/SMEG/logs/screens/'
HOOK = 0x0228b0f8
T0 = time.time()
def log(m): print('%6.1fs %s %s' % (time.time() - T0, time.strftime('%H:%M:%S'), m), flush=True)
def ev(code, st):
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_set.py', Q, 'frontpanel-key-variant', '0'], capture_output=True)
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_set.py', Q, 'frontpanel-event', str((code << 8) | st)], capture_output=True)
def shot(n):
    subprocess.run(['python3', 'emulation/ui_control.py', '--socket', Q, '--screenshot', S + n + '.ppm'], cwd=REPO, capture_output=True)
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/ppm2png.py', S + n + '.ppm']); log('capture ' + n)
pat = {int(p['addr'], 16): p for p in json.load(open('/mnt/c/SMEG/emu/patches/c4_complet_2026-12-06b.json', encoding='utf-8'))['patches']}
r = RSP(P + 'interactive.gdb'); r.s.settimeout(2)
def stop():
    r.s.sendall(b'\x03')
    try: r.recv()
    except Exception: pass
def mem(a, n): return r.req(f'm{a:x},{n:x}')
stop(); r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
for a in (0x02889d88, HOOK):            # caverne d'abord, saut ensuite
    p = pat[a]; cur = mem(a, len(p['new']) // 2)
    if cur == p['new']: log('%08x déjà patché' % a); continue
    if cur != p['orig']: log('%08x INATTENDU %s' % (a, cur[:24])); r.send('c'); sys.exit(1)
    log('%08x écrit : %s' % (a, r.req(f"M{a:x},{len(p['new'])//2:x}:{p['new']}")))
log('MIRR = %s' % bytes.fromhex(mem(0x0377d700, 4)))
r.send('c')
# 1) mirror par appui court Internet (pose MIRR), 2) Multicity par appui long
ev(0x1b, 1); ev(0x1b, 2); log('Internet court'); time.sleep(40); shot('ra2_1_mirror')
ev(0x1b, 1); time.sleep(1.5); ev(0x1b, 4); log('Internet long'); time.sleep(40); shot('ra2_2_multicity')
ev(0x15, 1); ev(0x15, 2); log('Audio'); time.sleep(20); shot('ra2_3_audio')
# 3) retour vers l'appli 8 en simulant la fin de marche arrière
stop(); log('MIRR = %s' % bytes.fromhex(mem(0x0377d700, 4))); r.req(f'Z0,{HOOK:x},4')
state = {'end': False, 'fait': 0, 'vus': []}
def plan():
    time.sleep(3); ev(0x1b, 1); time.sleep(1.5); ev(0x1b, 4); log('Internet long (retour appli 8)')
    time.sleep(25); state['end'] = True
threading.Thread(target=plan, daemon=True).start()
while not state['end']:
    r.send('c')
    try: r.recv()
    except socket.timeout:
        stop(); continue
    pc = r.reg(64)
    if pc == HOOK:
        r31 = r.reg(31); app = int(mem(int(mem(r31 + 0x1fc, 4), 16), 4), 16); old = int(mem(r31 + 0x18, 4), 16)
        state['vus'].append((app, old)); log('ShowApplication appli=%d ancien mode=%d' % (app, old))
        if app == 8 and not state['fait']:
            r.req(f'M{r31 + 0x18:x},4:00000006'); state['fait'] = 1; log('-> ancien mode forcé à 6 (fin de marche arrière simulée)')
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
stop(); r.req(f'z0,{HOOK:x},4'); r.send('c')
log('fin ; simulé=%d' % state['fait'])
time.sleep(20); shot('ra2_4_apres'); time.sleep(30); shot('ra2_5_apres')
