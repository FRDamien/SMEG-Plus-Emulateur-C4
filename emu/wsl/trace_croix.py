#!/usr/bin/env python3
"""Trace du patch croix (z de la vue web) pendant un appui long Internet. Points d'arrêt QEMU seulement (aucune écriture)."""
import sys, time, socket, subprocess, os
REPO=os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO+'/emulation')
from run_usb_probe import RSP
P=REPO+'/artifacts/phase3/'
PTS={0x021321f8:'WebView::processMessage entree', 0x02132b40:'WebView::init', 0x021330a0:'WebView ctor', 0x02889ca0:'CAVE croix entree', 0x04cd3c48:'SetScreenProperties UserGuide (flux2)', 0x02712e90:'CreateEmbeddedWebView',
     0x02889cec:'CAVE apres test MIRR'}
def ev(code, state):
    q=P+'interactive.qmp'
    subprocess.run(['python3','/mnt/c/SMEG/emu/wsl/qmp_set.py',q,'frontpanel-key-variant','0'],capture_output=True)
    subprocess.run(['python3','/mnt/c/SMEG/emu/wsl/qmp_set.py',q,'frontpanel-event',str((code<<8)|state)],capture_output=True)
def mem(r,a,n=64):
    if not 0x1000<=a<0x20000000: return b''
    d=r.req(f'm{a:x},{n:x}'); return b'' if d.startswith('E') else bytes.fromhex(d)
r=RSP(P+'interactive.gdb'); r.s.settimeout(2)
r.s.sendall(b'\x03')
try: r.recv()
except Exception: pass
r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
print('cave en RAM', mem(r,0x02889ca0,16).hex(), 'saut', mem(r,0x021326f8,4).hex())
for pc in PTS: print(hex(pc), r.req(f'Z0,{pc:x},4'))
t0=time.time(); pressed=False; dur=float(sys.argv[1]) if len(sys.argv)>1 else 60; n=0
while time.time()-t0<dur and n<60:
    r.send('c')
    if not pressed:
        time.sleep(1); ev(0x15,1); ev(0x15,2); time.sleep(25); ev(0x1b,1); time.sleep(1.5); ev(0x1b,4); pressed=True
    try: r.recv()
    except socket.timeout:
        r.s.sendall(b'\x03')
        try: r.recv()
        except Exception: pass
        continue
    n+=1
    pc=r.reg(64); lr=r.reg(67); r3=r.reg(3); r4=r.reg(4); r31=r.reg(31)
    print(f'{time.time()-t0:6.1f}s {PTS.get(pc,hex(pc))} pc={pc:08x} lr={lr:08x} r3={r3:08x} r4={r4:08x} r5={r.reg(5):08x} r6={r.reg(6):08x} r7={r.reg(7):08x} r31={r31:08x}', flush=True)
    if pc==0x021321f8: print('      msg', mem(r,r4,16).hex())
    if pc in (0x02889ca0,0x02889cec):
        print('      this+0x30', mem(r,r31+0x30,0x60).hex())
        prox=int.from_bytes(mem(r,r31+0x48,4),'big'); print('      proxy', hex(prox), mem(r,prox,16).hex())
        if prox:
            d=int.from_bytes(mem(r,prox+8+4,4),'big'); print('      d_ptr', hex(d), mem(r,d,0x20).hex())
        print('      drapeau', mem(r,0x0377d700,4).hex())
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
for pc in PTS: r.req(f'z0,{pc:x},4')
r.send('c'); print('fin')
