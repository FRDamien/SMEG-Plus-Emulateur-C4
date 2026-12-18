# -*- coding: utf-8 -*-
"""RA3 (18/12) : l'onglet Internet d'origine est REMPLACÉ par notre page (mirror natif + bandeau).

Constat QEMU (emu/wsl/trace_showapp.py, 18/12) : le comodo fait défiler les applis par
C_HMI_ClientDesktopFsm::ShowApplication(appli, mode) @0228a3ec : 10 -> 1 -> 8 (Internet) -> 20 -> 21 -> 22 -> 6 -> 10.
L'ouverture du mirror (INT_OPEN_HELP_MENU, message (8, 0x35, 0x16)) ne repasse PAS par ShowApplication
(aucun appel relevé pour l'appui court Internet) -> pas de boucle possible.

RA2 (paquet 06b..1211) n'ouvrait le mirror qu'à la sortie d'un écran Z9 (marche arrière) et si MIRR était posé.
RA3, au même endroit (sortie 0x0228b0f8 -> b 0x02889d88) : DÈS QUE l'appli montrée est 8 (Internet), quel que soit le
chemin (comodo, touche Internet, retour de marche arrière) :
    MIRR = 'MIRR' (0x0377d700) ; SendMessage(FSM, CreateNotificationCommand(msg, 8, 0x35, 0x16))
Option --court-via-internet : l'appui COURT Internet (KIM_15 cas 0x3fe) passe aussi par le code Internet d'origine
(0x014dcf00 -> ShowApplication(8) -> RA3), comme l'appui long : l'appli courante du bureau devient 8 et le comodo
repart de là (sinon il repart de l'appli précédente, le mirror ouvert directement n'étant pas une appli du bureau).
Lecture seule du firmware. Sortie : emu/patches/c4_complet_2026-12-18.json (+ ram_ra3.json pour essai par gdb)."""
import struct, re, json, copy, sys, keystone, capstone, unicorn
from unicorn import ppc_const as P

B = 0x01000000
d = open(r'C:/SMEG/SMEG_PLUS_UPG/NAV/AppBin/f_BigQuick.bin.dec', 'rb').read()
ks = keystone.Ks(keystone.KS_ARCH_PPC, keystone.KS_MODE_PPC32 | keystone.KS_MODE_BIG_ENDIAN)
md = capstone.Cs(capstone.CS_ARCH_PPC, capstone.CS_MODE_32 | capstone.CS_MODE_BIG_ENDIAN)
COURT = '--court-via-internet' in sys.argv


def asm(src, addr):
    s = re.sub(r'(?<!\w)(?:r|f|cr)(\d+)', lambda m: m.group(1), src)
    return bytes(ks.asm(s, addr)[0])


def o(a, n):
    return d[a - B:a - B + n]


SRC = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--source=')), r'C:/SMEG/emu/patches/c4_complet_2026-12-11.json')
DST = r'C:/SMEG/emu/patches/c4_complet_2026-12-18.json'
RAM = r'C:/SMEG/emu/patches/ram_ra3.json'
base = json.load(open(SRC, encoding='utf-8'))
pats = copy.deepcopy(base['patches'])

FSM_EXIT = 0x0228b0f8
CTOR, DTOR, NOTIF, SENDMSG = 0x02709eb8, 0x02709b88, 0x02707a84, 0x026ae49c
RA = 0x02889d88
RA_END = 0x02889e00
for a in (CTOR, DTOR, NOTIF, SENDMSG): assert o(a, 2).hex() == '9421', hex(a)
assert o(FSM_EXIT, 4).hex() == '807f020c'

# Fermeture du mirror quand le bureau montre une autre appli : C_HMI_ClientDesktopFsm::MenuPopupEnd(this, &1) @02282b64,
# la fermeture « officielle » du panneau (même tâche que ShowApplication) : elle vérifie l'état du bureau et envoie à
# l'appli du panneau UPDATE_TREE_BEHIND_STATUS (0x12/0x20) puis CLOSE_MENU_SCREEN (0x12/0x12) (tracé en QEMU sur la
# touche Audio, 18/12). Un message (8, 0x12, x) fabriqué ici n'atteint que le gestionnaire de menus du BUREAU (essais
# 0x13 et 0x0c : sans effet). Faute de place ici, ce bout est logé dans la zone libre du crochet (FERME_LOIN).
MENU_POPUP_END = 0x02282b64
assert o(MENU_POPUP_END, 4).hex() == '9421fe90' or o(MENU_POPUP_END, 2).hex() == '9421', o(MENU_POPUP_END, 4).hex()
FERME_LOIN = 0x02d6e200          # zone C_BCM_NAV_HMI_test_operator, après les sous-programmes logo du crochet
src = f"""
 lwz r9, 0x1fc(r31)
 lwz r0, 0(r9)
 lis r9, 0x378
 lis r11, 0x4d49
 ori r11, r11, 0x5252
 cmpwi cr7, r0, 8
 beq cr7, OUVRE
 .long 0xdead0006
OUVRE:
 stw r11, -0x2900(r9)
 stwu r1, -0x130(r1)
 addi r3, r1, 8
 .long 0xdead0001
 addi r3, r1, 8
 li r4, 8
 li r5, 0x35
 li r6, 0x16
 .long 0xdead0002
 lwz r3, 0x1f8(r31)
 addi r4, r1, 8
 .long 0xdead0003
 addi r3, r1, 8
 .long 0xdead0004
 addi r1, r1, 0x130
 lwz r3, 0x20c(r31)
 .long 0xdead0005
"""
src_ferme = """
 lwz r0, -0x2900(r9)
 cmpw cr7, r0, r11
 bne cr7, F_OUT
 li r0, 0
 stw r0, -0x2900(r9)
 stwu r1, -0x20(r1)
 li r0, 1
 stw r0, 8(r1)
 lwz r3, 0x1f8(r31)
 addi r4, r1, 8
 .long 0xdead0007
 addi r1, r1, 0x20
F_OUT:
 lwz r3, 0x20c(r31)
 .long 0xdead0005
"""
code = bytearray(asm(src, RA))


def br(src_, dst, lk):     # keystone encode mal les sauts longs : calculés ici
    dd = dst - src_
    assert -(1 << 25) <= dd < (1 << 25)
    return struct.pack('>I', 0x48000000 | (dd & 0x3fffffc) | lk)


CIBLES = {0xdead0001: (CTOR, 1), 0xdead0002: (NOTIF, 1), 0xdead0003: (SENDMSG, 1), 0xdead0004: (DTOR, 1),
          0xdead0005: (FSM_EXIT + 4, 0), 0xdead0006: (FERME_LOIN, 0), 0xdead0007: (MENU_POPUP_END, 1)}


def resoudre(c, base):
    c = bytearray(c)
    for i in range(0, len(c), 4):
        w = struct.unpack('>I', c[i:i + 4])[0]
        if w in CIBLES: c[i:i + 4] = br(base + i, *CIBLES[w])
    return bytes(c)


code = resoudre(code, RA)
code_ferme = resoudre(asm(src_ferme, FERME_LOIN), FERME_LOIN)
# la zone FERME_LOIN ne doit pas être prise par le crochet du bandeau
_H = json.load(open(r'C:/SMEG/emu/bandeau/hook_GRAPHIC_video.json'))
for h in _H:
    ha = int(h['addr'], 16); hn = len(h['new']) // 2
    assert ha + hn <= FERME_LOIN or ha >= FERME_LOIN + len(code_ferme), ('zone prise', h['note'])
assert RA + len(code) <= RA_END, hex(RA + len(code))
code = code + o(RA + len(code), 0)
for i in md.disasm(code, RA): print('  %08x %s %s' % (i.address, i.mnemonic, i.op_str))

ram = []
k = [i for i, p in enumerate(pats) if int(p['addr'], 16) == RA][0]
old = pats[k]
n = len(old['orig']) // 2
assert n == 112 and len(code) <= n, (len(code), n)
newb = code + o(RA + len(code), n - len(code))     # fin de l'ancienne zone RA2 rendue au firmware d'origine
ram.append({'addr': '%08x' % FERME_LOIN, 'orig': o(FERME_LOIN, len(code_ferme)).hex(), 'new': code_ferme.hex(),
            'note': 'RA3 fermeture (MenuPopupEnd)'})
ram.append({'addr': '%08x' % RA, 'orig': old['new'], 'new': newb.hex(), 'note': 'RA2 -> RA3'})
pats[k] = {'addr': old['addr'], 'orig': old['orig'], 'new': newb.hex(),
           'comment': '(do_test_Rosace_status, zone libre après H1\'\') RA3 [2026-12-18] : appli montrée '
                      '*(0x1fc(r31)) == 8 (Internet : comodo, touche, fin de marche arrière) -> MIRR + '
                      'SendMessage(FSM, CreateNotificationCommand(msg,8,0x35,0x16)) = ouverture du mirror ; sinon '
                      'b FERME_LOIN 0x02d6e200 ; lwz r3,0x20c(r31) ; b 0x0228b0fc. Remplace RA2.'}
pats.append({'addr': '%#x' % FERME_LOIN, 'orig': o(FERME_LOIN, len(code_ferme)).hex(), 'new': code_ferme.hex(),
             'comment': 'RA3 fermeture [2026-12-18] (zone C_BCM_NAV_HMI_test_operator, après le crochet) : si MIRR -> '
                        'MIRR=0 + C_HMI_ClientDesktopFsm::MenuPopupEnd(FSM, &1) @02282b64 (ferme le panneau mirror quand '
                        'le comodo / une touche montre une autre appli) ; lwz r3,0x20c(r31) ; b 0x0228b0fc'})

if COURT:
    k = [i for i, p in enumerate(pats) if int(p['addr'], 16) == 0x2f47b50][0]
    old = pats[k]
    assert old['new'] == 'fe59526cff550050'
    ram.append({'addr': '02f47b50', 'orig': old['new'], 'new': 'fe59526cfe595450', 'note': 'KIM_15 court -> Internet'})
    pats[k] = dict(old, new='fe59526cfe595450',
                   comment='KIM_15 : 0x3fd (état 1) -> default ; 0x3fe (RELÂCHEMENT court) -> 0x014dcf00 (code Internet '
                           'd\'origine : ShowApplication(8) puis RA3 ouvre le mirror) [2026-12-18]')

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
LOG = 0x10000100
STOP = FSM_EXIT + 4


def stub_log(mu, addr, slot, regs):
    s = ' lis r12, 0x1000\n ori r12, r12, %#x\n' % ((LOG + slot * 0x20) & 0xffff)
    s += ' lwz r11, 0(r12)\n addi r11, r11, 1\n stw r11, 0(r12)\n'
    for i, r in enumerate(regs): s += ' stw r%d, %d(r12)\n' % (r, 4 + 4 * i)
    s += ' blr\n'
    mu.mem_write(addr, asm(s, addr))


def run(app, flag):
    mu = unicorn.Uc(unicorn.UC_ARCH_PPC, unicorn.UC_MODE_PPC32 | unicorn.UC_MODE_BIG_ENDIAN)
    mu.mem_map(0x02000000, 0x01000000); mu.mem_map(0x03600000, 0x200000); mu.mem_map(0x10000000, 0x200000)
    mu.mem_write(RA, code); mu.mem_write(FERME_LOIN, code_ferme)
    mu.mem_write(FSM_EXIT, br(FSM_EXIT, RA, 0)); mu.mem_write(STOP, b'\x48\x00\x00\x00')
    stub_log(mu, CTOR, 0, (3,)); stub_log(mu, NOTIF, 1, (3, 4, 5, 6)); stub_log(mu, SENDMSG, 2, (3, 4)); stub_log(mu, DTOR, 3, (3,))
    s_ = ' lis r12, 0x1000\n ori r12, r12, %#x\n lwz r11, 0(r12)\n addi r11, r11, 1\n stw r11, 0(r12)\n' % ((LOG + 0x80) & 0xffff)
    s_ += ' stw r3, 4(r12)\n lwz r0, 0(r4)\n stw r0, 8(r12)\n li r3, -1\n li r29, -1\n blr\n'
    mu.mem_write(MENU_POPUP_END, asm(s_, MENU_POPUP_END))
    sp = 0x10010000; this = 0x10080000; papp = 0x10030000
    mu.mem_write(sp + 0x1f8, struct.pack('>I', this)); mu.mem_write(sp + 0x1fc, struct.pack('>I', papp))
    mu.mem_write(sp + 0x20c, struct.pack('>I', 0x5a5a)); mu.mem_write(papp, struct.pack('>I', app))
    mu.mem_write(0x0377d700, struct.pack('>I', flag))
    mu.reg_write(P.UC_PPC_REG_1, sp); mu.reg_write(P.UC_PPC_REG_31, sp)
    mu.emu_start(FSM_EXIT, STOP, count=500)
    assert mu.reg_read(P.UC_PPC_REG_PC) == STOP and mu.reg_read(P.UC_PPC_REG_1) == sp and mu.reg_read(P.UC_PPC_REG_3) == 0x5a5a
    assert mu.reg_read(P.UC_PPC_REG_31) == sp
    n = struct.unpack('>5I', mu.mem_read(LOG + 0x20, 20)); sm = struct.unpack('>3I', mu.mem_read(LOG + 0x40, 12))
    c = struct.unpack('>2I', mu.mem_read(LOG, 8)); t = struct.unpack('>2I', mu.mem_read(LOG + 0x60, 8))
    f = struct.unpack('>3I', mu.mem_read(LOG + 0x80, 12))
    after = struct.unpack('>I', mu.mem_read(0x0377d700, 4))[0]
    if n[0]:
        msg = sp - 0x130 + 8
        assert n == (1, msg, 8, 0x35, 0x16) and sm == (1, this, msg) and c == (1, msg) and t == (1, msg) and f[0] == 0
        return ('ouvre', after)
    assert sm[0] == 0 and c[0] == 0
    if f[0]:
        assert f == (1, this, 1), f
        return ('ferme', after)
    return (None, after)


M = 0x4d495252
for app, flag, exp in ((8, 0, ('ouvre', M)), (8, M, ('ouvre', M)), (10, M, ('ferme', 0)), (0x14, M, ('ferme', 0)),
                       (10, 0, (None, 0)), (20, 0x12345678, (None, 0x12345678))):
    got = run(app, flag); print('RA3 appli %2d MIRR=%08x -> %s attendu %s' % (app, flag, got, exp)); assert got == exp, got
print('unicorn OK')
out = dict(base, name='C4 complet 2026-12-18 : 1211 + RA3 (Internet = mirror partout)' + (' + court via Internet' if COURT else ''),
           patches=pats)
json.dump(out, open(DST, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
json.dump(ram, open(RAM, 'w'), indent=1)
print('ecrit', DST, len(pats), 'entrees ;', RAM, len(ram))
