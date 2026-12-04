#!/usr/bin/env python3
"""Émulateur seulement. Test du patch roulage H1 : simule « roulant » (octet app+0x50df4=1) et ouvre la notice en mode MIRR.
Usage : roulage_test.py nom [H1]   (H1 -> injecte le patch H1 en RAM émulée, puis remet les octets d'origine)"""
import sys, time, socket, subprocess, os
REPO=os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO+'/emulation')
from run_usb_probe import RSP
P=REPO+'/artifacts/phase3/'; Q=P+'interactive.qmp'
H1=[(0x02712e90,'9421ffc0','48176e90'),
    (0x02889d20,'2f800000419e0050801f0008393f000c7c0303787d244b783d20026b3929e49c7d2903a64e8004217c601b782f800000419e00403d2003303869ac4c3d200103392946c87d2903a64cc631824e800421480000203d2003303869ac84',
     '2f84003e409e00502f850008409e0048816101643d8004cd618c3db47f8b6000409e00343d600378816bd7003d804d49618c52527f8b6000409e001c816101383d6b0005896b132b2f8b0000419e000838e000019421ffc04be8911c')]
def ev(code, state):
    subprocess.run(['python3','/mnt/c/SMEG/emu/wsl/qmp_set.py',Q,'frontpanel-key-variant','0'],capture_output=True)
    subprocess.run(['python3','/mnt/c/SMEG/emu/wsl/qmp_set.py',Q,'frontpanel-event',str((code<<8)|state)],capture_output=True)
def ui(*a): subprocess.run(['python3','emulation/ui_control.py','--socket',Q,*a],cwd=REPO,capture_output=True)
def mem(r,a,n=64):
    d=r.req(f'm{a:x},{n:x}'); return b'' if d.startswith('E') else bytes.fromhex(d)
def stop(r):
    r.s.sendall(b'\x03')
    try: r.recv()
    except Exception: pass
def run_bp(r, PTS, dur, action, hook):
    for pc in PTS: r.req(f'Z0,{pc:x},4')
    t0=time.time(); done=False; n=0
    while time.time()-t0<dur and n<60:
        r.send('c')
        if not done: time.sleep(1); action(); done=True
        try: r.recv()
        except socket.timeout: stop(r); continue
        n+=1; pc=r.reg(64)
        print(f'{time.time()-t0:6.1f}s {PTS[pc] if pc in PTS else hex(pc)} r3={r.reg(3):08x} r4={r.reg(4):08x} r5={r.reg(5):08x} r6={r.reg(6):08x} r7={r.reg(7):08x}', flush=True)
        hook(r,pc)
        r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
    for pc in PTS: r.req(f'z0,{pc:x},4')
    r.send('c')
nom=sys.argv[1]; h1='H1' in sys.argv[2:]
r=RSP(P+'interactive.gdb'); r.s.settimeout(2); stop(r)
r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
r.req('M377d700,4:00000000'); r.send('c')
# 1) ouverture normale de la notice (page qrc chargée) pour connaître app
ev(0x15,1); ev(0x15,2); time.sleep(20); ev(0x17,1); ev(0x17,2); time.sleep(20)
APP=[0]
def h(r,pc):
    if pc==0x04c8f790 and not APP[0]: APP[0]=r.reg(3)
stop(r); run_bp(r,{0x04c8f790:'embedUserGuideWebView'},40,lambda: ui('--settle','0','--click','620','150'),h)
app=APP[0]; print('app = %08x' % app)
time.sleep(25)
# 2) sortie, simulation roulage + MIRR, réouverture
ev(0x15,1); ev(0x15,2); time.sleep(20); ev(0x17,1); ev(0x17,2); time.sleep(20)
stop(r)
print('octets roulant/page avant', mem(r,app+0x50df4,1).hex(), mem(r,app+0x5132b,1).hex())
if h1:
    for a,o,n in H1:
        assert mem(r,a,len(o)//2).hex()==o, hex(a)
    for a,o,n in reversed(H1): print('inject', hex(a), r.req(f'M{a:x},{len(n)//2:x}:{n}'))
print('roulant=1', r.req(f'M{app+0x50df4:x},1:01'), 'MIRR', r.req('M377d700,4:4d495252'))
def h2(r,pc):
    if pc in (0x02889ca0,): print('      drapeau', mem(r,0x0377d700,4).hex())
run_bp(r,{0x02712e90:'CreateEmbeddedWebView',0x02712e94:'CreateEmbeddedWebView+4 (apres H1)',0x02889d20:'H1 entree',0x02889d70:'H1 pris (show=1)',0x021321f8:'WebView::processMessage',0x02889ca0:'CAVE croix',0x04cd3c48:'SetScreenProperties'},
       100,lambda: ui('--settle','0','--click','620','150'),h2)
time.sleep(30); ui('--screenshot','/mnt/c/SMEG/logs/screens/'+nom+'.ppm'); print('capture', nom)
# 3) remise en état
ev(0x15,1); ev(0x15,2); time.sleep(20)
stop(r)
print('roulant=0', r.req(f'M{app+0x50df4:x},1:00'), 'drapeau 0', r.req('M377d700,4:00000000'))
if h1:
    for a,o,n in H1: print('restaure', hex(a), r.req(f'M{a:x},{len(o)//2:x}:{o}'))
r.send('c'); print('fin')
