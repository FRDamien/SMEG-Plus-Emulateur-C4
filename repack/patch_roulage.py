import struct, re, json, keystone, capstone, unicorn
from unicorn import ppc_const as P
B=0x01000000
d=open(r'C:/SMEG/SMEG_PLUS_UPG/NAV/AppBin/f_BigQuick.bin.dec','rb').read()
d2=open(r'C:/SMEG/SMEG_PLUS_UPG/NAV/AppBin/f_BigQuick_2.bin.dec','rb').read()
ks=keystone.Ks(keystone.KS_ARCH_PPC, keystone.KS_MODE_PPC32|keystone.KS_MODE_BIG_ENDIAN)
md=capstone.Cs(capstone.CS_ARCH_PPC, capstone.CS_MODE_32|capstone.CS_MODE_BIG_ENDIAN)
def asm(src,addr):
    s=re.sub(r'(?<!\w)(?:r|f|cr)(\d+)', lambda m: m.group(1), src)
    return bytes(ks.asm(s,addr)[0])
CEW=0x02712e90; CUS=0x02714988
H1=0x02889d20
RET_SSP=0x04cd3db4   # retour de embedUserGuideWebView dans SetScreenProperties, branche « roulant »
RET_HW=0x04cdc068    # retour de CreateUpdateShowData dans C_HMI_INT_Screen::HideWidget
# contrôles flux 2
assert d2[0x04cd3db0-0x04c00000:][:4].hex()=='4e800421' and d2[0x04cd3da4-0x04c00000:][:8].hex()=='3d2004c93929f790'
assert d2[0x04cdc064-0x04c00000:][:4].hex()=='4e800421' and d2[0x04cdc058-0x04c00000:][:8].hex()=='3d20027139294988'
assert d2[0x04c8f790-0x04c00000:][:4].hex()=='9421fea0' and d2[0x04c8f798-0x04c00000:][:4].hex()=='90010164' and d2[0x04c8f7a8-0x04c00000:][:4].hex()=='907f0138'
src1=f"""
 cmpwi cr7, r4, 0x3e
 bne cr7, O1
 cmpwi cr7, r5, 8
 bne cr7, O1
 lwz r11, 0x164(r1)
 lis r12, {RET_SSP>>16:#x}
 ori r12, r12, {RET_SSP&0xffff:#x}
 cmpw cr7, r11, r12
 bne cr7, O1
 lis r11, 0x0378
 lwz r11, -0x2900(r11)
 lis r12, 0x4d49
 ori r12, r12, 0x5252
 cmpw cr7, r11, r12
 bne cr7, O1
 lwz r11, 0x138(r1)
 addis r11, r11, 5
 lbz r11, 0x132b(r11)
 cmpwi cr7, r11, 0
 beq cr7, O1
 li r7, 1
O1:
 stwu r1, -0x40(r1)
 b {CEW+4:#x}
"""
c1=asm(src1,H1); H2=H1+len(c1)
src2=f"""
 mflr r11
 lis r12, {RET_HW>>16:#x}
 ori r12, r12, {RET_HW&0xffff:#x}
 cmpw cr7, r11, r12
 bne cr7, O2
 cmpwi cr7, r4, 0x3e
 bne cr7, O2
 cmpwi cr7, r6, 0x3e8
 bne cr7, O2
 lis r11, 0x0378
 lwz r11, -0x2900(r11)
 lis r12, 0x4d49
 ori r12, r12, 0x5252
 cmpw cr7, r11, r12
 bne cr7, O2
 li r7, 0
O2:
 stwu r1, -0x40(r1)
 b {CUS+4:#x}
"""
c2=asm(src2,H2)
j1=asm(f"b {H1:#x}",CEW); j2=asm(f"b {H2:#x}",CUS)
def o(a,n): return d[a-B:a-B+n]
assert o(CEW,4).hex()=='9421ffc0' and o(CUS,4).hex()=='9421ffc0'
assert o(CEW+4,4).hex()=='7c0802a6' and o(CUS+4,4).hex()=='7c0802a6'
for nm,a,c in (('H1',H1,c1),('H2',H2,c2)):
    print(nm,hex(a),len(c),'fin',hex(a+len(c)))
    for i in md.disasm(c,a): print('  %08x %s %s %s'%(i.address,i.bytes.hex(),i.mnemonic,i.op_str))
assert H2+len(c2)<=0x02889e00
pat=[
 {'addr':hex(CEW),'orig':o(CEW,4).hex(),'new':j1.hex(),'comment':'C_HMI_ToVideoMessage::CreateEmbeddedWebView : 1re instruction « stwu r1,-0x40(r1) » -> b H1 (verrou roulant mirror)'},
 {'addr':hex(H1),'orig':o(H1,len(c1)).hex(),'new':c1.hex(),'comment':'H1 (do_test_Rosace_status) : ecran 0x3e, appli 8, appel depuis SetScreenProperties branche roulant (LR sauve = 0x04cd3db4), MIRR, 1re page chargee (app+0x5132b) -> show=true ; puis stwu + b 0x02712e94'},
 {'addr':hex(CUS),'orig':o(CUS,4).hex(),'new':j2.hex(),'comment':'C_HMI_ToVideoMessage::CreateUpdateShowData : 1re instruction -> b H2 (OPTIONNEL : message interdit en roulant)'},
 {'addr':hex(H2),'orig':o(H2,len(c2)).hex(),'new':c2.hex(),'comment':'H2 (do_test_Rosace_status) : appel depuis C_HMI_INT_Screen::HideWidget (LR = 0x04cdc068), ecran 0x3e, widget 1000, MIRR -> booleen = 0 (valeur de la branche a l arret) ; puis stwu + b 0x0271498c'},
]
# chevauchement avec le paquet 04b
used=[]
for p in json.load(open(r'C:/SMEG/emu/patches/c4_complet_2026-12-04b.json'))['patches']:
    a=int(p['addr'],16); used.append((a,a+len(p['orig'])//2,p['comment'][:30]))
used.append((0x028899e4,0x02889b44,'URL max'))
for p in pat:
    a=int(p['addr'],16); b=a+len(p['orig'])//2
    for u,v,c in used: assert b<=u or a>=v, (hex(a),hex(u),c)
print('aucun chevauchement avec c4_complet_2026-12-04b.json (22 entrees) ni la zone URL')
json.dump({'name':'roulage_mirror','patches':pat},open('roulage.json','w'),indent=1,ensure_ascii=False)
for p in pat: print(p['addr'],len(p['orig'])//2,p['orig'][:24],'->',p['new'][:24])
# ---------------- unicorn
STOP1=0x02712e94; STOP2=0x0271498c
def run(which, r4,r5,r6,r7, flag, lr_saved=RET_SSP, first=1, lr=RET_HW):
    mu=unicorn.Uc(unicorn.UC_ARCH_PPC, unicorn.UC_MODE_PPC32|unicorn.UC_MODE_BIG_ENDIAN)
    mu.mem_map(0x02000000,0x01000000); mu.mem_map(0x03700000,0x100000); mu.mem_map(0x10000000,0x100000)
    mu.mem_write(H1,c1); mu.mem_write(H2,c2)
    mu.mem_write(STOP1,b'\x48\x00\x00\x00'); mu.mem_write(STOP2,b'\x48\x00\x00\x00')
    mu.mem_write(0x0377d700,struct.pack('>I',flag))
    sp=0x10010000; app=0x10020000
    mu.mem_write(sp+0x164,struct.pack('>I',lr_saved)); mu.mem_write(sp+0x138,struct.pack('>I',app))
    mu.mem_write(app+0x5132b,bytes([first]))
    for r,v in ((P.UC_PPC_REG_1,sp),(P.UC_PPC_REG_4,r4),(P.UC_PPC_REG_5,r5),(P.UC_PPC_REG_6,r6),(P.UC_PPC_REG_7,r7),(P.UC_PPC_REG_31,0x1234),(P.UC_PPC_REG_3,0x10030000)):
        mu.reg_write(r,v)
    mu.reg_write(P.UC_PPC_REG_LR,lr)
    st=STOP1 if which==1 else STOP2
    mu.emu_start(H1 if which==1 else H2, st, count=100)
    assert mu.reg_read(P.UC_PPC_REG_PC)==st
    r1=mu.reg_read(P.UC_PPC_REG_1); bc=struct.unpack('>I',mu.mem_read(r1,4))[0]
    assert r1==sp-0x40 and bc==sp, 'cadre'
    for r,v in ((P.UC_PPC_REG_3,0x10030000),(P.UC_PPC_REG_4,r4),(P.UC_PPC_REG_5,r5),(P.UC_PPC_REG_6,r6),(P.UC_PPC_REG_31,0x1234),(P.UC_PPC_REG_LR,lr)):
        assert mu.reg_read(r)==v
    return mu.reg_read(P.UC_PPC_REG_7)
M=0x4d495252
cases=[
 ('H1 roulant mirror page chargee',1,(0x3e,8,0x5dc,0,M),{},1),
 ('H1 roulant mirror page NON chargee',1,(0x3e,8,0x5dc,0,M),{'first':0},0),
 ('H1 roulant vraie notice (drapeau 0)',1,(0x3e,8,0x5dc,0,0),{},0),
 ('H1 drapeau autre valeur',1,(0x3e,8,0x5dc,0,M^1),{},0),
 ('H1 sortie ecran EndScreenOperations',1,(0x3e,8,0x5dc,0,M),{'lr_saved':0x04cd3ab0},0),
 ('H1 MENU_SUSPEND HandleSystemMessage',1,(0x3e,8,0x5dc,0,M),{'lr_saved':0x04cad000},0),
 ('H1 show=true deja',1,(0x3e,8,0x5dc,1,M),{},1),
 ('H1 navigateur complet ecran 4',1,(4,8,8000,0,M),{},0),
 ('H1 navigateur ecran 1',1,(1,8,1000,0,M),{},0),
 ('H2 label roulant mirror',2,(0x3e,8,1000,1,M),{},0),
 ('H2 label arret mirror',2,(0x3e,8,1000,0,M),{},0),
 ('H2 label roulant vraie notice',2,(0x3e,8,1000,1,0),{},1),
 ('H2 autre widget',2,(0x3e,8,500,1,M),{},1),
 ('H2 autre ecran',2,(4,8,1000,1,M),{},1),
 ('H2 appelant flux 1 (meme args)',2,(0x3e,8,1000,1,M),{'lr':0x0235fb60},1),
]
for nm,w,(a,b,c,r7,fl),kw,exp in cases:
    got=run(w,a,b,c,r7,fl,**kw); print('%-40s r7=%d attendu %d %s'%(nm,got,exp,'OK' if got==exp else 'ECHEC')); assert got==exp
print('unicorn : %d cas OK'%len(cases))
