#!/usr/bin/env python3
"""Émulateur seulement. Mirror ouvert à l'arrêt (notice + drapeau MIRR posé à l'affichage), puis on « roule » :
vitesse forcée à 50 km/h dans CheckInstSpeed (r9 en 0x04c0b5e0). Usage : roulage2.py nom [H1] [NOMIRR]"""
import sys, time, socket, subprocess, os, threading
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
def run_bp(r, PTS, dur, action, hook, quiet=()):
    for pc in PTS: r.req(f'Z0,{pc:x},4')
    t0=time.time(); done=False
    while time.time()-t0<dur:
        r.send('c')
        if not done: time.sleep(1); action(); done=True
        try: r.recv()
        except socket.timeout: stop(r); continue
        pc=r.reg(64)
        if pc not in quiet:
            print(f'{time.time()-t0:6.1f}s {PTS.get(pc,hex(pc))} r3={r.reg(3):08x} r4={r.reg(4):08x} r5={r.reg(5):08x} r6={r.reg(6):08x} r7={r.reg(7):08x}', flush=True)
        hook(r,pc)
        r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
    for pc in PTS: r.req(f'z0,{pc:x},4')
    r.send('c')
nom=sys.argv[1]; h1='H1' in sys.argv[2:]; nomirr='NOMIRR' in sys.argv[2:]
r=RSP(P+'interactive.gdb'); r.s.settimeout(2); stop(r)
r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
r.req('M377d700,4:00000000')
if h1:
    for a,o,n in H1: assert mem(r,a,len(o)//2).hex()==o, hex(a)
    for a,o,n in reversed(H1): print('inject', hex(a), r.req(f'M{a:x},{len(n)//2:x}:{n}'))
r.send('c')
ev(0x15,1); ev(0x15,2); time.sleep(20); ev(0x17,1); ev(0x17,2); time.sleep(20); stop(r)
def pose(r,pc):
    if pc==0x02712e90 and r.reg(4)==0x3e and r.reg(7)==1 and not nomirr: print('      -> MIRR', r.req('M377d700,4:4d495252'))
run_bp(r,{0x02712e90:'CreateEmbeddedWebView'},35,lambda: ui('--settle','0','--click','620','150'),pose)
time.sleep(20); ui('--screenshot','/mnt/c/SMEG/logs/screens/'+nom+'_arret.ppm'); print('capture arret')
stop(r); print('drapeau', mem(r,0x0377d700,4).hex())
def vit(r,pc):
    if pc==0x04c0b5e0: r.req('P9=00000032')
threading.Timer(70, lambda: ui('--screenshot','/mnt/c/SMEG/logs/screens/'+nom+'_roule.ppm')).start()
run_bp(r,{0x04c0b5e0:'vitesse lue',0x04cd3c48:'SetScreenProperties',0x02712e90:'CreateEmbeddedWebView',0x02889d20:'H1 entree',0x02889d70:'H1 pris',0x021321f8:'WebView::processMessage',0x04c1bc90:'ManageInstSpeedChanged'},
       90,lambda: None,vit,quiet=(0x04c0b5e0,))
print('roulage fini'); time.sleep(40)
ui('--screenshot','/mnt/c/SMEG/logs/screens/'+nom+'_rearret.ppm')
ev(0x15,1); ev(0x15,2); time.sleep(15); stop(r)
print('drapeau 0', r.req('M377d700,4:00000000'))
if h1:
    for a,o,n in H1: print('restaure', hex(a), r.req(f'M{a:x},{len(o)//2:x}:{o}'))
r.send('c'); print('fin')
