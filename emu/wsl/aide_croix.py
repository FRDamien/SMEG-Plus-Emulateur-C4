#!/usr/bin/env python3
"""Émulateur seulement. Ouvre Réglages > Aide interactive (page locale qrc) et trace le patch croix.
Usage : aide_croix.py nom_capture [MIRR]  (MIRR -> écrit le drapeau 'MIRR' en RAM émulée avant l'ouverture)"""
import sys, time, socket, subprocess, os
REPO=os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO+'/emulation')
from run_usb_probe import RSP
P=REPO+'/artifacts/phase3/'; Q=P+'interactive.qmp'
def ev(code, state):
    subprocess.run(['python3','/mnt/c/SMEG/emu/wsl/qmp_set.py',Q,'frontpanel-key-variant','0'],capture_output=True)
    subprocess.run(['python3','/mnt/c/SMEG/emu/wsl/qmp_set.py',Q,'frontpanel-event',str((code<<8)|state)],capture_output=True)
def ui(*a): subprocess.run(['python3','emulation/ui_control.py','--socket',Q,*a],cwd=REPO,capture_output=True)
def mem(r,a,n=64):
    d=r.req(f'm{a:x},{n:x}'); return b'' if d.startswith('E') else bytes.fromhex(d)
nom=sys.argv[1]; mirr=len(sys.argv)>2
ev(0x15,1); ev(0x15,2); time.sleep(20); ev(0x17,1); ev(0x17,2); time.sleep(20)
ui('--screenshot','/mnt/c/SMEG/logs/screens/'+nom+'_reglages.ppm')
PTS={0x02712e90:'CreateEmbeddedWebView',0x021321f8:'WebView::processMessage',0x02889ca0:'CAVE croix',0x02889cec:'CAVE apres tests'}
r=RSP(P+'interactive.gdb'); r.s.settimeout(2); r.s.sendall(b'\x03')
try: r.recv()
except Exception: pass
r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
print('drapeau avant', mem(r,0x0377d700,4).hex())
print('efface drapeau', r.req('M377d700,4:00000000'))
for pc in PTS: r.req(f'Z0,{pc:x},4')
t0=time.time(); clicked=False; n=0
while time.time()-t0<120 and n<60:
    r.send('c')
    if not clicked:
        time.sleep(1); ui('--settle','0','--click','620','150'); clicked=True
    try: r.recv()
    except socket.timeout:
        r.s.sendall(b'\x03')
        try: r.recv()
        except Exception: pass
        continue
    n+=1; pc=r.reg(64); r31=r.reg(31)
    line=f'{time.time()-t0:6.1f}s {PTS.get(pc,hex(pc))} r4={r.reg(4):08x} r5={r.reg(5):08x} r6={r.reg(6):08x} r7={r.reg(7):08x}'
    if pc in (0x02889ca0,0x02889cec):
        prox=int.from_bytes(mem(r,r31+0x48,4),'big'); d=int.from_bytes(mem(r,prox+12,4),'big')
        line+=f'  this+34={mem(r,r31+0x34,8).hex()} proxy={prox:08x} d+10={mem(r,d+0x10,8).hex()} drapeau={mem(r,0x0377d700,4).hex()}'
    if mirr and pc==0x02712e90 and r.reg(4)==0x3e and r.reg(7)==1: line+='  -> ecrit MIRR '+r.req('M377d700,4:4d495252')
    print(line, flush=True)
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
for pc in PTS: r.req(f'z0,{pc:x},4')
r.send('c'); time.sleep(25)
ui('--screenshot','/mnt/c/SMEG/logs/screens/'+nom+'.ppm'); print('capture', nom)
