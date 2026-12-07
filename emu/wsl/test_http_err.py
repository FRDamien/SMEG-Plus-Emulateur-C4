#!/usr/bin/env python3
"""Essai : la page « HTTP ERROR » de C_Addon_BrowserWrapper::pageLoadedSLOT (04d17e8c, flux 2) écrase-t-elle le mirror
après Multicity ? Écrit en RAM 0x04d18158 bne -> b 0x04d18474 (page d'erreur jamais écrite), puis Internet long
(Multicity), Audio, Internet court. Captures logs/screens/herr_*.png."""
import sys, time, subprocess, os
REPO = os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO + '/emulation')
from run_usb_probe import RSP
P = REPO + '/artifacts/phase3/'; Q = P + 'interactive.qmp'; D = '/mnt/c/SMEG/logs/screens/'
def ev(c, s):
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_set.py', Q, 'frontpanel-key-variant', '0'], capture_output=True)
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_set.py', Q, 'frontpanel-event', str((c << 8) | s)], capture_output=True)
def shot(n):
    subprocess.run(['python3', 'emulation/ui_control.py', '--socket', Q, '--screenshot', D + n + '.ppm'], cwd=REPO, capture_output=True)
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/ppm2png.py', D + n + '.ppm']); print(time.strftime('%T'), 'capture', n, flush=True)
mode = sys.argv[1] if len(sys.argv) > 1 else 'patch'
r = RSP(P + 'interactive.gdb'); r.s.settimeout(2)
r.s.sendall(b'\x03')
try: r.recv()
except Exception: pass
r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
cur = r.req('m4d18158,4'); print('0x04d18158 =', cur)
new = '4800031c' if mode == 'patch' else '409e031c'
print('écrit', new, r.req('M4d18158,4:' + new))
r.send('c'); r.s.close()
ev(0x1b, 1); time.sleep(1.5); ev(0x1b, 4); time.sleep(40); shot('herr_1_multicity')
ev(0x15, 1); ev(0x15, 2); time.sleep(15)
ev(0x1b, 1); ev(0x1b, 2); time.sleep(45); shot('herr_2_court_apres_multicity')
