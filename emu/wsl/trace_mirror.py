#!/usr/bin/env python3
"""Trace du chemin « appui long Internet -> notice » (patch mirror) avec le stub gdb de QEMU.
Points d'arrêt (aucune écriture en mémoire invitée : points d'arrêt internes QEMU), puis appui long Internet par QMP.
Affiche à chaque arrêt pc, lr, r3..r6 et les chaînes UTF-16/ASCII trouvées en r3..r6 et une indirection."""
import sys, time, socket, json, subprocess
import os
REPO=os.path.expanduser('~/smeg/repo')
sys.path.insert(0, REPO+'/emulation')
from run_usb_probe import RSP
P=REPO+'/artifacts/phase3/'
PTS={0x02497b50:'mirror partie 2 (SendMessage)', 0x026f3cf4:'CreateLoadURL (accroche)',
     0x02889fbc:'accroche: test c:', 0x04cd41c4:'retour de CreateLoadURL (flux 2)', 0x04d1e938:'BrowserWrapper_loadUrl', 0x04d1efe8:'QWebView_load'}
def ev(code, state):
    q=P+'interactive.qmp'
    subprocess.run(['python3','/mnt/c/SMEG/emu/wsl/qmp_set.py',q,'frontpanel-key-variant','0'],capture_output=True)
    subprocess.run(['python3','/mnt/c/SMEG/emu/wsl/qmp_set.py',q,'frontpanel-event',str((code<<8)|state)],capture_output=True)
def mem(r,a,n=96):
    if not 0x1000<=a<0x20000000: return b''
    d=r.req(f'm{a:x},{n:x}'); return b'' if d.startswith('E') else bytes.fromhex(d)
def strs(b):
    out=[]
    u=b.decode('utf-16-be','replace').split('\x00')[0]
    if len(u)>=4 and all(31<ord(c)<127 for c in u): out.append('u16:'+u)
    a=b.split(b'\0')[0]
    if len(a)>=4 and all(31<c<127 for c in a): out.append('asc:'+a.decode())
    return out
def qstr(r,p):
    b=mem(r,p,16)
    if len(b)<16: return None
    ref,alloc,size,data=[int.from_bytes(b[i:i+4],'big') for i in (0,4,8,12)]
    if 0<size<300 and alloc>=size:
        t=mem(r,data,size*2)
        try:
            u=t.decode('utf-16-be')
            if all(31<ord(c)<127 for c in u): return u
        except Exception: pass
    return None
def desc(r,a):
    s=strs(mem(r,a))
    q=qstr(r,a)
    if q: s.append('QString:'+q)
    b0=mem(r,a,16)
    for i in range(0,len(b0),4):
        q=qstr(r,int.from_bytes(b0[i:i+4],'big'))
        if q: s.append(f'*+{i} QString:'+q)
    b=mem(r,a,16)
    for i in range(0,len(b),4):
        p=int.from_bytes(b[i:i+4],'big'); s+=[f'*+{i}:{x}' for x in strs(mem(r,p))]
    return s
r=RSP(P+'interactive.gdb'); r.s.settimeout(2)
r.s.sendall(b'\x03')
try: r.recv()
except Exception: pass
r.req('qSupported'); r.req('?'); print('phys', r.req('Qqemu.PhyMemMode:1'))
import os
if os.environ.get('INJECT'):   # INJECT=adr:hex[,adr:hex] -> écriture en RAM physique de l'émulateur (jamais la voiture)
    for it in os.environ['INJECT'].split(','):
        a,h=it.split(':'); a=int(a,16); n=len(h)//2
        print('inject', hex(a), n, r.req(f'M{a:x},{n:x}:{h}'), mem(r,a,n).hex()==h)
for pc in PTS: print(hex(pc), r.req(f'Z0,{pc:x},4'))
hits=[]; t0=time.time(); pressed=False; WS=0x1042d86c
dur=float(sys.argv[1]) if len(sys.argv)>1 else 60
while time.time()-t0<dur:
    r.send('c')
    if not pressed:
        time.sleep(1); ev(0x1b,1); ev(0x1b,2); time.sleep(10); ev(0x1b,1); time.sleep(1.5); ev(0x1b,4); pressed=True
    try: r.recv()
    except socket.timeout:
        r.s.sendall(b'\x03')
        try: r.recv()
        except Exception: pass
        continue
    pc=r.reg(64); lr=r.reg(67)
    regs={f'r{i}':r.reg(i) for i in (3,4,5,6)}
    print(f'{time.time()-t0:6.1f}s {PTS.get(pc,hex(pc))} pc={pc:08x} lr={lr:08x} '+' '.join(f'{k}={v:08x}' for k,v in regs.items()), flush=True)
    for k,v in regs.items():
        b=mem(r,v,32); print('      ',k,'@',b.hex())
        for i in (0,4):
            q=int.from_bytes(b[i:i+4],'big') if len(b)>=i+4 else 0
            bb=mem(r,q,48)
            if bb: print('         *+%d=%08x:'%(i,q), bb.hex(), strs(bb))
        for s in desc(r,v): print('      ',k,s[:120])
    print('       drapeau', mem(r,0x0377d700,4).hex())
    if pc==0x026f3cf4: WS=regs['r4']
    if pc==0x04cd41c4:
        w=mem(r,WS,0x20); print('       wstring@%08x'%WS, w.hex())
        if len(w)==0x20:
            res=int.from_bytes(w[0x18:0x1c],'big'); p_=int.from_bytes(w[4:8],'big') if res>=8 else WS+4
            print('       TEXTE APRES ACCROCHE :', strs(mem(r,p_,96)))
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
    if pc==0x0377d700: pass
    hits.append(pc)
print('drapeau', mem(r,0x0377d700,4).hex())
for pc in PTS: r.req(f'z0,{pc:x},4')
r.send('c'); print('fin, appareil relancé')
