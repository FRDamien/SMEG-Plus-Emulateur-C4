# -*- coding: utf-8 -*-
"""Repli a2 (B2a bis) : retour au mirror après la marche arrière -> emu/patches/c4_complet_2026-12-06b.json = 06 + RA2.

Constat voiture 07/12 (paquet 06, CAVE_E carrousel = 4) : à la fin de l'AVR, l'appli Internet (8) revient
bien au premier plan, mais sur sa page d'accueil Multicity et non sur la notice 0x3e (mirror).

Chemin (flux 1) :
  CommonActivateZ9Panel @02543bec / DeactivateZ9Panel @02543724 :
      SetApplicationVisibility(appli 0x14, mode 6, visible 1/0, 1)   (desktop client)
  -> serveur desktop (BCM) : RestoreApplication -> ShowApplication
  -> C_HMI_ClientDesktopFsm::ShowApplication(appli, mode) @0228a3ec (thread HMI desktop, C_HMI_ModuleThread) :
      notification 0x11 « visibilité » à l'appli précédente et à la nouvelle, puis
      this+0x50e2c = appli, this+0x50e8c = mode ; 0x18(r31) = ancien mode (toujours écrit, 0x0228aefc).
      Sortie normale unique : 0x0228b0f8 « lwz r3,0x20c(r31) » puis épilogue.

Correctif RA2 : 0x0228b0f8 -> b RA2 (zone libre 0x02889d88..0x02889e00, fin de do_test_Rosace_status).
  si MIRR (0x0377d700 == 'MIRR') ET ancien mode == 6 (on sort d'un écran Z9 : AVR / CityPark)
     ET appli montrée == 8 (Internet) :
        SendMessage(this FSM, CreateNotificationCommand(msg, 8, 0x35, 0x16))  = message d'EGG2 (INT_OPEN_HELP_MENU)
  puis lwz r3,0x20c(r31) ; b 0x0228b0fc.
Le message part APRÈS la notification « show » envoyée plus haut par la même fonction, sur le même transport :
l'appli 8 affiche d'abord son accueil puis ouvre la notice (mirror).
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


SRC = r'C:/SMEG/emu/patches/c4_complet_2026-12-06.json'
DST = r'C:/SMEG/emu/patches/c4_complet_2026-12-06b.json'
base = json.load(open(SRC, encoding='utf-8'))
pats = copy.deepcopy(base['patches'])

FSM_EXIT = 0x0228b0f8     # ClientDesktopFsm::ShowApplication : « lwz r3,0x20c(r31) » (sortie normale)
CTOR = 0x02709eb8         # C_HMI_SystemMessage::C1
DTOR = 0x02709b88         # C_HMI_SystemMessage::D1
NOTIF = 0x02707a84        # CreateNotificationCommand(msg, appli, cmd, param)
SENDMSG = 0x026ae49c      # C_HMI_ModuleThread::SendMessage(this, msg)
RA2 = 0x02889d88          # zone libre après H1'' (0x02889d20..0x02889d88), jusqu'à 0x02889e00 (BUILD)
RA2_END = 0x02889e00

# octets d'origine / contexte
assert o(FSM_EXIT, 24).hex() == '807f020c81610000800b00047c0803a683abfff483ebfffc'
assert o(0x0228aefc, 4).hex() == '901f0018'                     # stw r0,0x18(r31) = ancien mode
assert o(0x0228a3ec, 4).hex() == '9421fdd0'                     # stwu r1,-0x230(r1) : r31 = r1 en sortie
for a in (CTOR, DTOR, NOTIF, SENDMSG): assert o(a, 2).hex() == '9421', hex(a)
# mode 6 de l'AVR : CommonActivateZ9Panel / DeactivateZ9Panel « li r0,0x14 ; sth ; li r0,6 ; stw r0,0x10(r31) »
assert o(0x02543c5c, 16).hex() == '38000014b01f000c38000006901f0010'
assert o(0x02543794, 16).hex() == '38000014b01f000c38000006901f0010'

src = f"""
 lis r9, 0x378
 lwz r0, -0x2900(r9)
 xoris r0, r0, 0x4d49
 cmplwi cr7, r0, 0x5252
 bne cr7, OUT
 lwz r0, 0x18(r31)
 cmpwi cr7, r0, 6
 bne cr7, OUT
 lwz r9, 0x1fc(r31)
 lwz r0, 0(r9)
 cmpwi cr7, r0, 8
 bne cr7, OUT
 stwu r1, -0x130(r1)
 addi r3, r1, 8
 bl {CTOR:#x}
 addi r3, r1, 8
 li r4, 8
 li r5, 0x35
 li r6, 0x16
 bl {NOTIF:#x}
 lwz r3, 0x1f8(r31)
 addi r4, r1, 8
 bl {SENDMSG:#x}
 addi r3, r1, 8
 bl {DTOR:#x}
 addi r1, r1, 0x130
OUT:
 lwz r3, 0x20c(r31)
 b {FSM_EXIT + 4:#x}
"""
code = asm(src, RA2)
assert RA2 + len(code) <= RA2_END, hex(RA2 + len(code))
jmp = asm(f'b {RA2:#x}', FSM_EXIT)
print('RA2', hex(RA2), len(code), 'o, fin', hex(RA2 + len(code))); dis(code, RA2)
print('saut'); dis(jmp, FSM_EXIT)

pats.append({'addr': hex(FSM_EXIT), 'orig': o(FSM_EXIT, 4).hex(), 'new': jmp.hex(),
             'comment': 'C_HMI_ClientDesktopFsm::ShowApplication : sortie normale « lwz r3,0x20c(r31) » -> b RA2 '
                        '[B2a repli a2 2026-12-06b : retour au mirror après marche arrière]'})
pats.append({'addr': hex(RA2), 'orig': o(RA2, len(code)).hex(), 'new': code.hex(),
             'comment': '(do_test_Rosace_status, zone libre après H1\'\') RA2 : si MIRR ET ancien mode 0x18(r31) == 6 '
                        '(sortie d\'un écran Z9 : AVR/CityPark) ET appli montrée *(0x1fc(r31)) == 8 : '
                        'SendMessage(FSM, CreateNotificationCommand(msg,8,0x35,0x16)) = ouverture du mirror comme EGG2 ; '
                        'lwz r3,0x20c(r31) ; b 0x0228b0fc [B2a repli a2 2026-12-06b]'})

# chevauchement + octets d'origine
iv = []
for p in pats:
    a = int(p['addr'], 16); n = len(p['orig']) // 2
    assert bytes.fromhex(p['orig']) == o(a, n), ('orig', p['addr'])
    if 'new' in p: assert len(p['new']) == len(p['orig']), p['addr']
    iv.append((a, a + n, p['addr']))
iv.sort()
for (a, b, x), (c, _, y) in zip(iv, iv[1:]):
    assert b <= c, ('chevauchement', x, y)
print("octets d'origine OK, aucun chevauchement (%d entrees)" % len(pats))

# ------------------------------------------------------------------ unicorn
M = 0x4d495252
STOP = FSM_EXIT + 4
LOG = 0x10000100


def stub_log(mu, addr, slot, regs):
    s = ' lis r12, 0x1000\n ori r12, r12, %#x\n' % ((LOG + slot * 0x20) & 0xffff)
    s += ' lwz r11, 0(r12)\n addi r11, r11, 1\n stw r11, 0(r12)\n'
    for i, r in enumerate(regs): s += ' stw r%d, %d(r12)\n' % (r, 4 + 4 * i)
    s += ' blr\n'
    mu.mem_write(addr, asm(s, addr))


def rlog(mu, slot, n):
    return struct.unpack('>%dI' % (n + 1), mu.mem_read(LOG + slot * 0x20, 4 * (n + 1)))


def run(flag, oldmode, app, newmode=1):
    mu = unicorn.Uc(unicorn.UC_ARCH_PPC, unicorn.UC_MODE_PPC32 | unicorn.UC_MODE_BIG_ENDIAN)
    mu.mem_map(0x02000000, 0x01000000); mu.mem_map(0x03600000, 0x200000); mu.mem_map(0x10000000, 0x200000)
    mu.mem_write(RA2, code); mu.mem_write(FSM_EXIT, jmp); mu.mem_write(STOP, b'\x48\x00\x00\x00')
    stub_log(mu, CTOR, 0, (3,)); stub_log(mu, NOTIF, 1, (3, 4, 5, 6)); stub_log(mu, SENDMSG, 2, (3, 4))
    stub_log(mu, DTOR, 3, (3,))
    sp = 0x10010000; this = 0x10080000; papp = 0x10030000; pmode = 0x10030010
    mu.mem_write(0x0377d700, struct.pack('>I', flag))
    mu.mem_write(sp + 0x18, struct.pack('>I', oldmode)); mu.mem_write(sp + 0x1f8, struct.pack('>I', this))
    mu.mem_write(sp + 0x1fc, struct.pack('>I', papp)); mu.mem_write(sp + 0x200, struct.pack('>I', pmode))
    mu.mem_write(sp + 0x20c, struct.pack('>I', 0x5a5a))
    mu.mem_write(papp, struct.pack('>I', app)); mu.mem_write(pmode, struct.pack('>I', newmode))
    mu.reg_write(P.UC_PPC_REG_1, sp); mu.reg_write(P.UC_PPC_REG_31, sp)
    mu.emu_start(FSM_EXIT, STOP, count=500)
    assert mu.reg_read(P.UC_PPC_REG_PC) == STOP
    assert mu.reg_read(P.UC_PPC_REG_1) == sp and mu.reg_read(P.UC_PPC_REG_31) == sp
    assert mu.reg_read(P.UC_PPC_REG_3) == 0x5a5a
    c, n, s, t = rlog(mu, 0, 1), rlog(mu, 1, 4), rlog(mu, 2, 2), rlog(mu, 3, 1)
    msg = sp - 0x130 + 8
    if n[0]:
        assert c == (1, msg) and n == (1, msg, 8, 0x35, 0x16) and s == (1, this, msg) and t == (1, msg), (c, n, s, t)
    else:
        assert c[0] == s[0] == t[0] == 0
    return n[0]


cases = [
    ('fin AVR -> Internet, MIRR', (M, 6, 8), 1),
    ('fin AVR -> Internet, pas de MIRR (vraie notice / jamais ouvert)', (0, 6, 8), 0),
    ('fin AVR -> Audio (appli 2), MIRR', (M, 6, 2), 0),
    ('Internet montré hors AVR (ancien mode 1), MIRR', (M, 1, 8), 0),
    ('Internet montré, ancien mode 0, MIRR', (M, 0, 8), 0),
    ('entrée AVR (appli 0x14, ancien mode 1)', (M, 1, 0x14), 0),
    ('drapeau voisin', (M ^ 0x10000, 6, 8), 0),
]
for nm, a, exp in cases:
    got = run(*a); print('RA2  %-62s envoi=%d attendu %d %s' % (nm, got, exp, 'OK' if got == exp else 'ECHEC'))
    assert got == exp
print('unicorn : %d cas OK' % len(cases))

out = {
    'name': 'C4 complet 2026-12-06b : 06 + repli a2 (retour au mirror après la marche arrière)',
    'description': base['description'] + (
        ' ; [2026-12-06b] repli a2 : à la fin d\'un écran Z9 (AVR), si l\'appli Internet revient au premier plan '
        'et que MIRR est posé, ClientDesktopFsm::ShowApplication renvoie le message d\'ouverture du mirror '
        '(8, 0x35, 0x16) -> notice 0x3e au lieu de l\'accueil Multicity.'),
    'firmware': base['firmware'],
    'patches': pats,
}
json.dump(out, open(DST, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('ecrit', DST, len(pats), 'entrees')
