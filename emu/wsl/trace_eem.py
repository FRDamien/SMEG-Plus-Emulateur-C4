#!/usr/bin/env python3
"""Trace gdb du branchement usb-eem côté VxWorks : quelles fonctions USB/CDC sont atteintes.
Usage : trace_eem.py [durée_s=60]   (rebranche la carte via brancher_eem.sh pendant la trace)"""
import sys, time, socket, subprocess, os, threading
REPO = os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO + '/emulation')
from run_usb_probe import RSP
P = REPO + '/artifacts/phase3/'
SYMS = '/mnt/c/SMEG/emu/vx_symbols.sym'
DUREE = float(sys.argv[1]) if len(sys.argv) > 1 else 60

# points d'arrêt : fonctions usb2Cdc*, usbHst* d'attache / config, ipAttach
cand = {}
for l in ([] if os.environ.get('NOREPLUG') else open(SYMS)):
    p = l.split()
    if len(p) == 3 and p[1] in 'Tt':
        n = p[2]
        if (n.startswith('usb2Cdc') and ('Add' in n or 'Init' in n or 'Probe' in n or 'Match' in n or 'Callback' in n or 'Load' in n or 'Start' in n)) \
           or n in ('usbHstDriverRegister', 'usbdDeviceAdd', 'usbHstSetConfiguration', 'usbHstGetDescriptor', 'ipAttach',
                    'usbHubPortConnectChangeHandler', 'usbHubConfigure', 'usbHstDeviceNew', 'usbdNewDevice'):
            cand[int(p[0], 16)] = n
cand = dict(list(cand.items())[:60])
for a in os.environ.get('EXTRA', '').split():
    cand[int(a, 16)] = 'X_' + a
MAXV = int(os.environ.get('MAXV', '3'))
T0 = time.time()
def log(m): print('%6.1fs %s' % (time.time() - T0, m), flush=True)
log('%d points : %s' % (len(cand), ', '.join(sorted(cand.values()))))

r = RSP(P + 'interactive.gdb'); r.s.settimeout(2)
def stop():
    r.s.sendall(b'\x03')
    try: r.recv()
    except Exception: pass
stop(); r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
for a in cand: r.req(f'Z0,{a:x},4')

def rebrancher():
    subprocess.run(['bash', '/mnt/c/SMEG/emu/wsl/brancher_eem.sh', '--retirer'], capture_output=True)
    time.sleep(4); log('  -> device_add')
    subprocess.run(['bash', '/mnt/c/SMEG/emu/wsl/brancher_eem.sh'], capture_output=True)
if not os.environ.get('NOREPLUG'): threading.Timer(3, rebrancher).start()
vus = {}
while time.time() - T0 < DUREE:
    r.send('c')
    try: r.recv()
    except socket.timeout:
        stop(); continue
    pc = r.reg(64)
    n = cand.get(pc, hex(pc)); vus[n] = vus.get(n, 0) + 1
    if vus[n] <= MAXV: log('%s r3=%08x r4=%08x r5=%08x r6=%08x r7=%08x r9=%08x r30=%08x r31=%08x r12=%08x lr=%08x' % (n, r.reg(3), r.reg(4), r.reg(5), r.reg(6), r.reg(7), r.reg(9), r.reg(30), r.reg(31), r.reg(12), r.reg(67)))
    if os.environ.get('STACK') and n.startswith('X_') and vus[n] <= MAXV:
        sp = r.reg(1); ch = []
        for _ in range(8):
            d = r.req(f'm{sp:x},8')
            if d.startswith('E') or len(d) < 16: break
            sp, lr = int(d[:8], 16), int(d[8:16], 16)
            if not sp: break
            ch.append('%08x' % lr)
        log('    pile : ' + ' '.join(ch))
    if os.environ.get('DUMP') and n.startswith('X_') and vus[n] <= MAXV:
        d = r.req(f'm{r.reg(4):x},10'); log('    mem[r4] = ' + d)
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
stop()
for a in cand: r.req(f'z0,{a:x},4')
r.send('c'); log('fin ; vus : %s' % vus)
