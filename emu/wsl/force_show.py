#!/usr/bin/env python3
"""Émulateur seulement : force show=1 dans CreateEmbeddedWebView(0x3e,8,...) pour vérifier le patch croix (z+1000).
Usage : force_show.py durée [nom_capture]"""
import sys, time, socket, subprocess, os
REPO=os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO+'/emulation')
from run_usb_probe import RSP
P=REPO+'/artifacts/phase3/'; Q=P+'interactive.qmp'
def ev(code, state):
    subprocess.run(['python3','/mnt/c/SMEG/emu/wsl/qmp_set.py',Q,'frontpanel-key-variant','0'],capture_output=True)
    subprocess.run(['python3','/mnt/c/SMEG/emu/wsl/qmp_set.py',Q,'frontpanel-event',str((code<<8)|state)],capture_output=True)
def mem(r,a,n=64):
    if not 0x1000<=a<0x20000000: return b''
    d=r.req(f'm{a:x},{n:x}'); return b'' if d.startswith('E') else bytes.fromhex(d)
PTS={0x02712e90:'CreateEmbeddedWebView',0x021321f8:'WebView::processMessage',0x02889ca0:'CAVE croix',0x02889cec:'CAVE apres tests'}
r=RSP(P+'interactive.gdb'); r.s.settimeout(2); r.s.sendall(b'\x03')
try: r.recv()
except Exception: pass
r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
for pc in PTS: r.req(f'Z0,{pc:x},4')
t0=time.time(); pressed=False; dur=float(sys.argv[1]); n=0
while time.time()-t0<dur and n<80:
    r.send('c')
    if not pressed:
        time.sleep(1); ev(0x15,1); ev(0x15,2); time.sleep(25); ev(0x1b,1); time.sleep(1.5); ev(0x1b,4); pressed=True
    try: r.recv()
    except socket.timeout:
        r.s.sendall(b'\x03')
        try: r.recv()
        except Exception: pass
        continue
    n+=1; pc=r.reg(64); r4=r.reg(4); r7=r.reg(7); r31=r.reg(31)
    line=f'{time.time()-t0:6.1f}s {PTS.get(pc,hex(pc))} r3={r.reg(3):08x} r4={r4:08x} r5={r.reg(5):08x} r6={r.reg(6):08x} r7={r7:08x} r31={r31:08x}'
    if pc==0x02712e90 and r4==0x3e and r.reg(5)==8 and r.reg(6)==0x5dc and r7==0:
        line+='  -> FORCE r7=1 '+r.req('P7=00000001')
    if pc==0x021321f8: line+='  msg '+mem(r,r.reg(5),16).hex()
    if pc in (0x02889ca0,0x02889cec):
        prox=int.from_bytes(mem(r,r31+0x48,4),'big'); d=int.from_bytes(mem(r,prox+12,4),'big')
        line+=f'  this+34={mem(r,r31+0x34,8).hex()} proxy={prox:08x} d+0x14={mem(r,d+0x10,8).hex()} MIRR={mem(r,0x0377d700,4).hex()}'
    print(line, flush=True)
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
for pc in PTS: r.req(f'z0,{pc:x},4')
r.send('c'); print('fin')
if len(sys.argv)>2:
    time.sleep(20); os.chdir(REPO)
    subprocess.run(['python3','emulation/ui_control.py','--socket',Q,'--screenshot','/mnt/c/SMEG/logs/screens/'+sys.argv[2]+'.ppm'],capture_output=True); print('capture', sys.argv[2])
