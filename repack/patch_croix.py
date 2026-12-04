import struct, keystone, capstone, unicorn
from unicorn import ppc_const as P
B=0x01000000
DEC=r'C:/SMEG/SMEG_PLUS_UPG/NAV/AppBin/f_BigQuick.bin.dec'
d=bytearray(open(DEC,'rb').read())
CAVE=0x02889ca0; HOOK=0x021326f8; RET=0x02132774; SETZ=0x01da500c
src=f"""
 lwz r9, 0x34(r31)
 cmpwi cr7, r9, 0x3e
 bne cr7, OUT
 lwz r9, 0x38(r31)
 cmpwi cr7, r9, 8
 bne cr7, OUT
 lwz r3, 0x48(r31)
 addi r3, r3, 8
 lwz r9, 4(r3)
 lfs f1, 0x14(r9)
 lis r12, 0x0289
 lfs f0, {CAVE+0x78-0x02890000}(r12)
 lfs f13, {CAVE+0x7c-0x02890000}(r12)
 lis r10, 0x0378
 lwz r0, -0x2900(r10)
 lis r11, 0x4d49
 ori r11, r11, 0x5252
 fcmpu cr7, f1, f13
 cmpw cr6, r0, r11
 bne cr6, NOTMIRR
 bge cr7, OUT
 fadds f1, f1, f0
 b CALL
NOTMIRR:
 blt cr7, OUT
 fsubs f1, f1, f0
CALL:
 lis r9, 0x01da
 addi r9, r9, 0x500c
 mtctr r9
 bctrl
OUT:
 b {RET:#x}
"""
ks=keystone.Ks(keystone.KS_ARCH_PPC, keystone.KS_MODE_PPC32|keystone.KS_MODE_BIG_ENDIAN)
import re
src2=re.sub(r'(?<!\w)(?:r|f|cr)(\d+)', lambda m: m.group(1), src)
enc,_=ks.asm(src2, CAVE)
code=bytes(enc)
assert len(code)==0x78, hex(len(code))
code+=struct.pack('>ff',1000.0,500.0)
hk=bytes(ks.asm(f"b {CAVE:#x}", HOOK)[0])
orig_c=bytes(d[CAVE-B:CAVE-B+len(code)]); orig_h=bytes(d[HOOK-B:HOOK-B+4])
print('HOOK', hex(HOOK), orig_h.hex(), '->', hk.hex())
print('CAVE', hex(CAVE), len(code)); print(' orig', orig_c.hex()); print(' new ', code.hex())
assert orig_h.hex()=='4800007c'
md=capstone.Cs(capstone.CS_ARCH_PPC, capstone.CS_MODE_32|capstone.CS_MODE_BIG_ENDIAN)
for i in md.disasm(code[:0x78],CAVE): print('  %08x %s %s %s'%(i.address,i.bytes.hex(),i.mnemonic,i.op_str))
for i in md.disasm(hk,HOOK): print('  %08x %s %s %s'%(i.address,i.bytes.hex(),i.mnemonic,i.op_str))
# chevauchement
import json
used=[(int(p['addr'],16),int(p['addr'],16)+len(p['orig'])//2) for p in json.load(open(r'C:/SMEG/emu/patches/bt_mirror_comodo.json'))['patches']]
used.append((0x028899e4,0x02889b44))  # URL max 175 car.
for a,b in [(HOOK,HOOK+4),(CAVE,CAVE+len(code))]:
    for u,v in used: assert b<=u or a>=v, (hex(a),hex(u))
print('pas de chevauchement')
json.dump({'name':'croix_mirror','patches':[
 {'addr':hex(HOOK),'orig':orig_h.hex(),'new':hk.hex(),'comment':'C_GUI_WebView::processMessage (0x23, show) : apres QGraphicsItem::show(proxy) -> b CAVE'},
 {'addr':hex(CAVE),'orig':orig_c.hex(),'new':code.hex(),'comment':'CAVE (do_test_Rosace_status) : ecran 0x3e/appli 8 ; MIRR -> z+=1000 (vue web au-dessus de la croix) ; sinon z-=1000 si leve'}]},
 open('croix.json','w'),indent=1)
# ---- émulation unicorn
def run(screen, app, flag, z0):
    mu=unicorn.Uc(unicorn.UC_ARCH_PPC, unicorn.UC_MODE_PPC32|unicorn.UC_MODE_BIG_ENDIAN)
    mu.mem_map(0x02000000,0x01000000); mu.mem_map(0x03700000,0x100000); mu.mem_map(0x01d00000,0x100000)
    mu.mem_map(0x10000000,0x10000)
    mu.mem_write(CAVE, code)
    mu.mem_write(RET, b'\x48\x00\x00\x00')  # boucle d'arrêt
    mu.mem_write(SETZ, b'\x4e\x80\x00\x20')
    mu.mem_write(0x0377d700, struct.pack('>I',flag))
    fr=0x10001000; this=0x10002000; dptr=0x10003000
    mu.mem_write(fr+0x34, struct.pack('>II',screen,app)); mu.mem_write(fr+0x48, struct.pack('>I',this))
    mu.mem_write(this+8+4, struct.pack('>I',dptr)); mu.mem_write(dptr+0x14, struct.pack('>f',z0))
    mu.reg_write(P.UC_PPC_REG_31, fr); mu.reg_write(P.UC_PPC_REG_1, fr)
    calls=[]
    def hk_(uc,addr,size,ud):
        if addr==SETZ:
            f1=uc.reg_read(P.UC_PPC_REG_FPR1) if hasattr(P,'UC_PPC_REG_FPR1') else None
            calls.append((hex(uc.reg_read(P.UC_PPC_REG_3)), struct.unpack('>d',struct.pack('>Q',f1))[0] if isinstance(f1,int) else f1))
        if addr==RET: uc.emu_stop()
    mu.hook_add(unicorn.UC_HOOK_CODE, hk_)
    PRE=0x02f00000
    mu.mem_write(PRE, bytes.fromhex('380020007c000124'+'4c00012c')+struct.pack('>I',0x48000000|((CAVE-(PRE+12))&0x3fffffc)))
    mu.emu_start(PRE, RET+4, count=200)
    return calls, hex(mu.reg_read(P.UC_PPC_REG_PC)), mu.reg_read(P.UC_PPC_REG_1)==fr, mu.reg_read(P.UC_PPC_REG_31)==fr
M=0x4d495252
for case in [(0x3e,8,M,0.0),(0x3e,8,M,-1.0),(0x3e,8,M,1000.0),(0x3e,8,0,1000.0),(0x3e,8,0,0.0),(0x3e,8,0x12345678,999.0),(4,8,M,0.0),(1,8,M,0.0),(0x3e,7,M,0.0)]:
    print(case, run(*case))
