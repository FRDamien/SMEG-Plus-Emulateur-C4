# -*- coding: utf-8 -*-
"""Onglet mirror (B1, B2, B4) : génère emu/patches/c4_complet_2026-12-06.json = 04c + patchs flux 1.

  B1  : touche Internet inversée (court = mirror, long = Internet d'origine) ; table KIM_15 seule.
  B2b : H1'' (remplace H1 du 04c) : en roulant, vue mirror montrée si 1re page chargée OU webkit
        (re)créée (app+0x510e8 == 2) -> plus de « Notice interdite » après Température / à l'ouverture.
  B2a : CAVE_E (dans EGG2) : position carrousel DesktopServices = 4 (onglet Internet) à l'ouverture du mirror.
  B4b : CAVE_E : message BT (appli 6, cmd 0x40, param 1) -> ReconnectToInternetProfile à l'ouverture du mirror.
  B4a : P3 : fin de HandleMessageForProfileConnection : si HFP/A2DP, pas d'autoconnexion, Internet=1,
        A2DP=3 -> mgr+0x30 = adresse A2DP, ReconnectToInternetProfile.
Lecture seule du firmware. Ne lance ni QEMU ni WSL.
"""
import struct, re, json, copy, keystone, capstone, unicorn
from unicorn import ppc_const as P

B = 0x01000000
d = open(r'C:/SMEG/SMEG_PLUS_UPG/NAV/AppBin/f_BigQuick.bin.dec', 'rb').read()
ks = keystone.Ks(keystone.KS_ARCH_PPC, keystone.KS_MODE_PPC32 | keystone.KS_MODE_BIG_ENDIAN)
md = capstone.Cs(capstone.CS_ARCH_PPC, capstone.CS_MODE_32 | capstone.CS_MODE_BIG_ENDIAN)


def asm(src, addr):
    s = re.sub(r'(?<!\w)(?:r|f|cr)(\d+)', lambda m: m.group(1), src)
    return bytes(ks.asm(s, addr)[0])


def o(a, n):
    return d[a - B:a - B + n]


def dis(c, a):
    for i in md.disasm(c, a):
        print('  %08x %s %s %s' % (i.address, i.bytes.hex(), i.mnemonic, i.op_str))


SRC = r'C:/SMEG/emu/patches/c4_complet_2026-12-04c.json'
DST = r'C:/SMEG/emu/patches/c4_complet_2026-12-06.json'
base = json.load(open(SRC, encoding='utf-8'))
pats = copy.deepcopy(base['patches'])
byaddr = {int(p['addr'], 16): p for p in pats}

# ------------------------------------------------------------------ adresses
CEW = 0x02712e90          # CreateEmbeddedWebView (H1 y saute déjà : 48176e90)
H1 = 0x02889d20           # H1 du 04c (92 o) ; H1'' déborde dans la zone libre 0x02889d7c..0x02889e00
HMPC_EPI = 0x027e9040     # HandleMessageForProfileConnection : épilogue « lwz r11,0(r1) »
GET_ADDR = 0x027fba44     # C_HMI_BT_MGR::GetAddressConnectedToProfile(mgr, t_handle_type, vector&)
RECO_INT = 0x027ffca8     # C_HMI_BT_MGR::ReconnectToInternetProfile(mgr)
EGG_B60 = 0x02497b60      # EGG2 partie 2 : « addi r3,r1,8 » avant D1 (destructeur message)
NOTIF = 0x02707a84        # CreateNotificationCommand(msg, appli, cmd, param)
SENDMSG = 0x026ae49c      # SendMessage(app, msg)
CAVE = 0x02889b60         # zone libre 0x02889b60..0x02889ca0 (320 o)
CAVE_END = 0x02889ca0

# ------------------------------------------------------------------ contrôles des octets d'origine
assert o(CEW, 4).hex() == '9421ffc0'
assert o(HMPC_EPI, 24).hex() == '81610000800b00047c0803a683ebfffc7d615b784e800020'
assert o(0x027e8bb4, 0x34).hex().startswith('9421ffc07c0802a69001004493e1003c7c3f0b78907f0018909f001c90bf0020')
assert o(GET_ADDR, 4).hex() == '9421ff90'
assert o(RECO_INT, 4).hex()[:4] == '9421'
assert o(NOTIF, 4).hex()[:4] == '9421' and o(SENDMSG, 4).hex()[:4] == '9421'
# zone libre : octets d'origine (code mort de do_test_Rosace_status)
free_ok = o(CAVE, 0x140)
assert byaddr[0x02497b50]['new'][32:40] == '38610008'   # mot 0x02497b60 dans le 04c

# ------------------------------------------------------------------ B1 (table KIM_15)
e = byaddr[0x2f47b50]; assert e['orig'] == 'fe595450fe59526c' == o(0x02f47b50, 8).hex() and e['new'] == 'fe59526cfe595450'
e['new'] = 'fe59526cff550050'
e['comment'] = ('KIM_15 : 0x3fd (état 1) -> default ; 0x3fe (RELÂCHEMENT court) -> 0x02497b00 (stub mirror) '
                '[B1 2026-12-06 : court = mirror]')
e = byaddr[0x02f47b5c]; assert e['orig'] == 'fe59526c' == o(0x02f47b5c, 4).hex() and e['new'] == 'ff550050'
e['new'] = 'fe595450'
e['comment'] = ('KIM_15 : cas 0x400 (Internet appui LONG) -> 0x014dcf00 = code Internet d\'origine '
                '(FctCondition, \'F\'/0x64ca, DarkWakeUP) [B1 2026-12-06 : long = Internet]')
# contrôle des cibles : base de table 0x02f47ab0 + valeur signée
for v, t in (('fe595450', 0x014dcf00), ('ff550050', 0x02497b00), ('fe59526c', None)):
    tgt = (0x02f47ab0 + struct.unpack('>i', bytes.fromhex(v))[0]) & 0xffffffff
    if t: assert tgt == t, hex(tgt)

# ------------------------------------------------------------------ H1'' (B2b)
srcH = f"""
 cmpwi cr7, r4, 0x3e
 bne cr7, O1
 cmpwi cr7, r5, 8
 bne cr7, O1
 lwz r11, 0x164(r1)
 lis r12, 0x4cd
 ori r12, r12, 0x3db4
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
 lbz r12, 0x132b(r11)
 cmpwi cr7, r12, 0
 bne cr7, SHOW
 lwz r12, 0x10e8(r11)
 cmpwi cr7, r12, 2
 bne cr7, O1
SHOW:
 li r7, 1
O1:
 stwu r1, -0x40(r1)
 b {CEW + 4:#x}
"""
cH = asm(srcH, H1)
assert H1 + len(cH) <= 0x02889e00
e = byaddr[0x02889d20]
assert bytes.fromhex(e['orig']) == o(H1, len(e['orig']) // 2)
e['orig'] = o(H1, len(cH)).hex()
e['new'] = cH.hex()
e['comment'] = ("H1'' (do_test_Rosace_status) : ecran 0x3e/appli 8, appelant = branche roulant de SetScreenProperties "
                "(LR 0x04cd3db4), MIRR, et (1re page chargee app+0x5132b OU webkit creee app+0x510e8 == 2) -> show=true ; "
                "puis stwu + b 0x02712e94 [B2b 2026-12-06 : plus de Notice interdite apres Temperature / ouverture en roulant]")

# ------------------------------------------------------------------ P3 (B4a) + CAVE_E (B2a + B4b)
P3 = CAVE
srcP3 = f"""
 lwz r9, 0x18(r31)
 addis r9, r9, 5
 lwz r3, 0xf4c(r9)
 cmpwi cr7, r3, 0
 beq cr7, OUT
 lwz r9, 0x20(r31)
 lwz r0, 0(r9)
 cmplwi cr7, r0, 1
 bgt cr7, OUT
 lbz r0, 0x1b(r3)
 cmpwi cr7, r0, 0
 bne cr7, OUT
 lwz r0, 0x10(r3)
 cmpwi cr7, r0, 1
 bne cr7, OUT
 lwz r0, 0xc(r3)
 cmpwi cr7, r0, 3
 bne cr7, OUT
 li r4, 1
 addi r5, r3, 0x30
 lis r12, {GET_ADDR >> 16:#x}
 ori r12, r12, {GET_ADDR & 0xffff:#x}
 mtctr r12
 bctrl
 cmpwi cr7, r3, 0
 bne cr7, OUT
 lwz r9, 0x18(r31)
 addis r9, r9, 5
 lwz r3, 0xf4c(r9)
 lis r12, {RECO_INT >> 16:#x}
 ori r12, r12, {RECO_INT & 0xffff:#x}
 mtctr r12
 bctrl
OUT:
 lwz r11, 0(r1)
 b {HMPC_EPI + 4:#x}
"""
cP3 = asm(srcP3, P3)
CE = (P3 + len(cP3) + 15) & ~15
srcCE = f"""
 lis r9, 0x367
 lwz r9, 0x76e4(r9)
 cmpwi cr7, r9, 0
 beq cr7, LSKIP
 li r0, 4
 sth r0, 0x80(r9)
LSKIP:
 addi r3, r1, 8
 li r4, 6
 li r5, 0x40
 li r6, 1
 lis r12, {NOTIF >> 16:#x}
 ori r12, r12, {NOTIF & 0xffff:#x}
 mtctr r12
 bctrl
 mr r3, r29
 addi r4, r1, 8
 lis r12, {SENDMSG >> 16:#x}
 ori r12, r12, {SENDMSG & 0xffff:#x}
 mtctr r12
 bctrl
 addi r3, r1, 8
 b {EGG_B60 + 4:#x}
"""
cCE = asm(srcCE, CE)
assert CE + len(cCE) <= CAVE_END
cave = cP3 + b'\x00' * (CE - P3 - len(cP3)) + cCE
jP3 = asm(f"b {P3:#x}", HMPC_EPI)
jCE = asm(f"b {CE:#x}", EGG_B60)

# EGG2 partie 2 : le mot 0x02497b60 est DANS l'entrée 0x02497b50 du 04c -> on modifie cette entrée
e = byaddr[0x02497b50]
n = bytearray.fromhex(e['new']); n[0x10:0x14] = jCE; e['new'] = n.hex()
e['comment'] += (' [2026-12-06 : mot 0x02497b60 « addi r3,r1,8 » -> b CAVE_E (carrousel=4 + demande PAN), '
                 'l\'addi est réexécuté dans CAVE_E]')

pats.append({'addr': hex(HMPC_EPI), 'orig': o(HMPC_EPI, 4).hex(), 'new': jP3.hex(),
             'comment': 'C_HMI_BT_APP_BASE::HandleMessageForProfileConnection : épilogue « lwz r11,0(r1) » -> b P3 '
                        '(Internet BT auto quand HFP/A2DP arrive) [B4a 2026-12-06]'})
pats.append({'addr': hex(CAVE), 'orig': o(CAVE, len(cave)).hex(), 'new': cave.hex(),
             'comment': f'(do_test_Rosace_status, zone libre) P3 @ {P3:#010x} : mgr=this+0x50f4c ; si prof<=1 (HFP/A2DP), '
                        'mgr+0x1b==0, Internet(+0x10)==1, A2DP(+0xc)==3 : GetAddressConnectedToProfile(mgr,1,mgr+0x30)==0 '
                        f'-> ReconnectToInternetProfile(mgr) ; lwz r11,0(r1) ; b 0x027e9044. CAVE_E @ {CE:#010x} : '
                        'DesktopServices::m_instance+0x80 (position carrousel) = 4 ; CreateNotificationCommand(msg,6,0x40,1) ; '
                        'SendMessage(r29,msg) ; addi r3,r1,8 ; b 0x02497b64 [B2a+B4b 2026-12-06]'})

for nm, a, c in (("H1''", H1, cH), ('P3', P3, cP3), ('CAVE_E', CE, cCE), ('jP3', HMPC_EPI, jP3), ('jCE', EGG_B60, jCE)):
    print(nm, hex(a), len(c), 'fin', hex(a + len(c))); dis(c, a)

# ------------------------------------------------------------------ chevauchement + octets d'origine
iv = []
for p in pats:
    a = int(p['addr'], 16); n = len(p['orig']) // 2
    assert bytes.fromhex(p['orig']) == o(a, n), ('orig', p['addr'])
    if 'new' in p: assert len(p['new']) == len(p['orig']), p['addr']
    iv.append((a, a + n, p['addr']))
iv.sort()
for (a, b, x), (c, _, y) in zip(iv, iv[1:]):
    assert b <= c, ('chevauchement', x, y)
assert 0x028899e4 + 0x160 <= CAVE  # zone URL (max) 0x028899e4..0x02889b44 + STUB ..0x02889b60
print('octets d\'origine OK, aucun chevauchement (%d entrees)' % len(pats))

# ------------------------------------------------------------------ unicorn
M = 0x4d495252
STOP_H = CEW + 4; STOP_P3 = HMPC_EPI + 4; STOP_CE = EGG_B60 + 4
LOG = 0x10000100


def new_mu():
    mu = unicorn.Uc(unicorn.UC_ARCH_PPC, unicorn.UC_MODE_PPC32 | unicorn.UC_MODE_BIG_ENDIAN)
    mu.mem_map(0x02000000, 0x01000000); mu.mem_map(0x03600000, 0x200000); mu.mem_map(0x10000000, 0x200000)
    mu.mem_write(H1, cH); mu.mem_write(CAVE, cave)
    for s in (STOP_H, STOP_P3, STOP_CE): mu.mem_write(s, b'\x48\x00\x00\x00')
    return mu


def stub_log(mu, addr, slot, regs, ret=None):
    """stub : stocke les registres regs dans LOG+slot*0x20, r3=ret, blr"""
    s = ' lis r12, 0x1000\n ori r12, r12, %#x\n' % ((LOG + slot * 0x20) & 0xffff)
    s += ' lwz r11, 0(r12)\n addi r11, r11, 1\n stw r11, 0(r12)\n'
    for i, r in enumerate(regs): s += ' stw r%d, %d(r12)\n' % (r, 4 + 4 * i)
    if ret is not None: s += ' li r3, %d\n' % ret
    s += ' blr\n'
    mu.mem_write(addr, asm(s, addr))


def rlog(mu, slot, n):
    return struct.unpack('>%dI' % (n + 1), mu.mem_read(LOG + slot * 0x20, 4 * (n + 1)))


# --- H1''
def runH(r4, r5, r7, flag, lr_saved=0x04cd3db4, first=1, wk=2):
    mu = new_mu(); sp = 0x10010000; app = 0x10020000
    mu.mem_write(0x0377d700, struct.pack('>I', flag))
    mu.mem_write(sp + 0x164, struct.pack('>I', lr_saved)); mu.mem_write(sp + 0x138, struct.pack('>I', app))
    mu.mem_write(app + 0x5132b, bytes([first])); mu.mem_write(app + 0x510e8, struct.pack('>I', wk))
    for r, v in ((P.UC_PPC_REG_1, sp), (P.UC_PPC_REG_3, 0x10030000), (P.UC_PPC_REG_4, r4), (P.UC_PPC_REG_5, r5),
                 (P.UC_PPC_REG_6, 0x5dc), (P.UC_PPC_REG_7, r7), (P.UC_PPC_REG_31, 0x1234)):
        mu.reg_write(r, v)
    mu.reg_write(P.UC_PPC_REG_LR, 0x04cd3db4)
    mu.emu_start(H1, STOP_H, count=200)
    assert mu.reg_read(P.UC_PPC_REG_PC) == STOP_H
    r1 = mu.reg_read(P.UC_PPC_REG_1)
    assert r1 == sp - 0x40 and struct.unpack('>I', mu.mem_read(r1, 4))[0] == sp
    for r, v in ((P.UC_PPC_REG_3, 0x10030000), (P.UC_PPC_REG_4, r4), (P.UC_PPC_REG_5, r5), (P.UC_PPC_REG_6, 0x5dc),
                 (P.UC_PPC_REG_31, 0x1234), (P.UC_PPC_REG_LR, 0x04cd3db4)):
        assert mu.reg_read(r) == v
    return mu.reg_read(P.UC_PPC_REG_7)


casesH = [
    ('roulant mirror page chargee', (0x3e, 8, 0, M), {}, 1),
    ('roulant mirror page NON chargee, webkit creee (=2)', (0x3e, 8, 0, M), {'first': 0}, 1),
    ('roulant mirror apres Temperature (5132b=0, 510e8=2)', (0x3e, 8, 0, M), {'first': 0, 'wk': 2}, 1),
    ('roulant mirror ni page ni webkit (510e8=0)', (0x3e, 8, 0, M), {'first': 0, 'wk': 0}, 0),
    ('roulant vraie notice (drapeau 0)', (0x3e, 8, 0, 0), {'first': 0}, 0),
    ('drapeau autre valeur', (0x3e, 8, 0, M ^ 1), {}, 0),
    ('autre appelant (EndScreenOperations)', (0x3e, 8, 0, M), {'lr_saved': 0x04cd3ab0}, 0),
    ('show deja true', (0x3e, 8, 1, M), {'first': 0, 'wk': 0}, 1),
    ('ecran 4 (navigateur)', (4, 8, 0, M), {}, 0),
    ('appli 6', (0x3e, 6, 0, M), {}, 0),
]
for nm, (a, b, r7, fl), kw, exp in casesH:
    got = runH(a, b, r7, fl, **kw); print("H1'' %-52s r7=%d attendu %d %s" % (nm, got, exp, 'OK' if got == exp else 'ECHEC'))
    assert got == exp


# --- P3
def runP3(prof, autoc=0, inet=1, a2dp=3, getret=0, mgr_null=False):
    mu = new_mu(); sp = 0x10010000; this = 0x10040000; mgr = 0x10100000; pprof = 0x10030000
    stub_log(mu, GET_ADDR, 0, (3, 4, 5), ret=getret)
    stub_log(mu, RECO_INT, 1, (3,))
    mu.mem_write(sp, struct.pack('>I', sp + 0x40))           # back-chain
    mu.mem_write(sp + 0x18, struct.pack('>I', this)); mu.mem_write(sp + 0x20, struct.pack('>I', pprof))
    mu.mem_write(pprof, struct.pack('>I', prof))
    mu.mem_write(this + 0x50f4c, struct.pack('>I', 0 if mgr_null else mgr))
    mu.mem_write(mgr + 0x1b, bytes([autoc])); mu.mem_write(mgr + 0x10, struct.pack('>I', inet))
    mu.mem_write(mgr + 0xc, struct.pack('>I', a2dp))
    mu.reg_write(P.UC_PPC_REG_1, sp); mu.reg_write(P.UC_PPC_REG_31, sp)
    mu.mem_write(HMPC_EPI, jP3)
    mu.emu_start(HMPC_EPI, STOP_P3, count=500)
    assert mu.reg_read(P.UC_PPC_REG_PC) == STOP_P3
    assert mu.reg_read(P.UC_PPC_REG_11) == sp + 0x40 and mu.reg_read(P.UC_PPC_REG_1) == sp
    assert mu.reg_read(P.UC_PPC_REG_31) == sp
    g = rlog(mu, 0, 3); r = rlog(mu, 1, 1)
    if g[0]: assert g[1:] == (mgr, 1, mgr + 0x30), g
    if r[0]: assert r[1] == mgr
    return g[0], r[0]


casesP3 = [
    ('A2DP connecte, Internet deconnecte', (1,), {}, (1, 1)),
    ('HFP connecte, Internet deconnecte', (0,), {}, (1, 1)),
    ('message Internet (prof 2)', (2,), {}, (0, 0)),
    ('message Internet (prof 4)', (4,), {}, (0, 0)),
    ('autoconnexion en cours', (1,), {'autoc': 1}, (0, 0)),
    ('Internet deja connecte (3)', (1,), {'inet': 3}, (0, 0)),
    ('Internet en cours (2)', (1,), {'inet': 2}, (0, 0)),
    ('Internet echec (6)', (1,), {'inet': 6}, (0, 0)),
    ('A2DP pas connecte (1)', (1,), {'a2dp': 1}, (0, 0)),
    ('adresse A2DP introuvable', (1,), {'getret': -1}, (1, 0)),
    ('mgr nul', (1,), {'mgr_null': True}, (0, 0)),
]
for nm, args, kw, exp in casesP3:
    got = runP3(*args, **kw); print('P3   %-52s get=%d reco=%d attendu %s %s' % (nm, got[0], got[1], exp, 'OK' if got == exp else 'ECHEC'))
    assert got == exp


# --- CAVE_E
def runCE(inst_null=False):
    mu = new_mu(); sp = 0x10010000; inst = 0x10050000; r29 = 0x10060000
    stub_log(mu, NOTIF, 0, (3, 4, 5, 6)); stub_log(mu, SENDMSG, 1, (3, 4))
    mu.mem_write(0x036776e4, struct.pack('>I', 0 if inst_null else inst))
    mu.mem_write(inst + 0x80, struct.pack('>HH', 1, 0xffff))
    mu.reg_write(P.UC_PPC_REG_1, sp); mu.reg_write(P.UC_PPC_REG_29, r29); mu.reg_write(P.UC_PPC_REG_31, 0x4321)
    mu.mem_write(EGG_B60, jCE)
    mu.emu_start(EGG_B60, STOP_CE, count=500)
    assert mu.reg_read(P.UC_PPC_REG_PC) == STOP_CE
    assert mu.reg_read(P.UC_PPC_REG_3) == sp + 8 and mu.reg_read(P.UC_PPC_REG_1) == sp
    assert mu.reg_read(P.UC_PPC_REG_29) == r29 and mu.reg_read(P.UC_PPC_REG_31) == 0x4321
    n = rlog(mu, 0, 4); s = rlog(mu, 1, 2)
    assert n == (1, sp + 8, 6, 0x40, 1), n
    assert s == (1, r29, sp + 8), s
    pos = struct.unpack('>HH', mu.mem_read(inst + 0x80, 4))
    return pos


p = runCE(); print('CAVE_E instance OK : position,precedente =', p); assert p == (4, 0xffff)
p = runCE(True); print('CAVE_E instance nulle : position inchangee =', p); assert p == (1, 0xffff)
print('unicorn : %d + %d + 2 cas OK' % (len(casesH), len(casesP3)))

# ------------------------------------------------------------------ JSON
out = {
    'name': 'C4 complet 2026-12-06 : 04c + onglet mirror (B1 touche inversée, B2 carrousel + roulage, B4 Internet BT auto)',
    'description': base['description'] + (
        ' ; [2026-12-06] Internet COURT = mirror, LONG = Internet d\'origine (B1) ; ouverture mirror : carrousel = '
        'position Internet (4) pour revenir au mirror après la marche arrière (B2a) et demande PAN au BT (B4b) ; '
        'en roulant, vue mirror montrée dès que la webkit existe (H1\'\', B2b) ; PAN demandé quand HFP/A2DP '
        'se connecte (P3, B4a).'),
    'firmware': base['firmware'],
    'patches': pats,
}
json.dump(out, open(DST, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('ecrit', DST, len(pats), 'entrees')
