#!/usr/bin/env py
# -*- coding: utf-8 -*-
"""Faux « mirror screen » SMEG+ : appui LONG sur la touche façade INTERNET -> la NOTICE (QtWebKit,
sans barre d'adresse) s'ouvre sur une URL fixe (défaut http://www.google.fr). Remplace l'easter egg
« Coucou c'est Damien » (à ne PAS cumuler avec patch_easter_egg.py : mêmes adresses).

    py -I repack\\patch_mirror.py SORTIE.dec [--url URL] [--json SORTIE.json] [--internet-au-relachement]
    py -I repack\\patch_mirror.py --verifier        # contrôle des octets d'origine, rien n'est écrit
    py -I repack\\patch_mirror.py --emuler          # contrôle + émulation unicorn des chemins

Entrée : SMEG_PLUS_UPG\\NAV\\AppBin\\f_BigQuick.bin.dec D'ORIGINE (flux 1, @0x01000000).
Seul le flux 1 est modifié (le module Internet, flux 2, n'est pas touché). Analyse : mirror_plan.md.

Chaîne :
  façade 0x1b état 4 -> KIM cmd 0x400 -> (P1/P2 de l'easter egg) SendKeyEventNoAutoRepeat(0x64d1,0x48)
  -> C_HMI_CONFIG_APP_BASE::HandleKeyboardMessage -> (P3) bl EGG2
  EGG2 (touche 0x48) : DRAPEAU = MAGIC ; message système « INT_OPEN_HELP_MENU »
       C_HMI_SystemMessage msg ; msg.CreateNotificationCommand(8,0x35,0x16) ; this->SendMessage(msg)
       (exactement ce que fait Réglages -> « Aide interactive »).
  Module Internet -> écran notice 0x3e -> SetScreenProperties -> CreateLoadURL(L"qrc:/UserGuide/...")
  HOOK sur C_HMI_InternetConfigMessage::CreateLoadURL @026f3cf4 : si DRAPEAU == MAGIC et URL commence
       par "qrc:" -> url = L"<URL>" (std::wstring::operator=(const wchar_t*)), puis code d'origine.
  STUB « Aide interactive » (2 sites de Réglages) : DRAPEAU = 0 puis CreateNotificationCommand
       -> la vraie notice continue de s'afficher.
"""
import argparse
import json
import os
import struct
import sys

APP_BASE = 0x01000000
SRC = r'C:\SMEG\SMEG_PLUS_UPG\NAV\AppBin\f_BigQuick.bin.dec'
SRC_SIZE = 39863376
DEFAULT_URL = 'http://www.google.fr'

# ---------------------------------------------------------------- adresses (NAV 5.43.A.R2)
JT_BASE, JT_FIRST = 0x02f47ab0, 0x3d5    # table de saut C_BCM_KIM::HandleKbdEvent_NotDiag_NotEC_15
KIM_DEFAULT = 0x014dcd1c
KIM_INTERNET = 0x014dcf00
KIM_SEND = 0x014dcd74                    # SendKeyEventNoAutoRepeat(this,r4,r5,0) ; return
CFG_HOOK = 0x0249f2d4                    # HandleKeyboardMessage : « b 0x0249f490 »
CFG_RESUME = 0x0249f490
EGG_A = 0x02497a78                       # do_test_engg_cheat_code (dead, FDE 0x188 o, LSDA)
EGG_A_WORDS = 34                         # jusqu'au stub KIM 0x02497b00
KIM_STUB = 0x02497b00
LANDING_PAD = 0x02497b1c                 # pad d'exception d'origine, gardé intact (..0x02497b50)
EGG_B = 0x02497b50                       # suite de EGG2 (fin de la même fonction, ..0x02497c00)
EGG_B_END = 0x02497c00
HOOK = 0x02889f5c                        # do_test_TFT_available (dead, 0xdc o, FDE SANS LSDA,
HOOK_END = 0x0288a038                    #   CFA r31+0x30 : prologue recopié à l'identique)
URL_ADDR = 0x028899e4                    # do_test_Rosace_enable (dead, 0x160 o) : chaîne UTF-16BE
URL_END = 0x02889b44
STUB_S = 0x02889b44                      # do_test_Rosace_update (dead) : 7 mots
HELP_SITES = (0x0249c48c, 0x0249d2cc)    # « lis r9,0x270 ; addi r9,r9,0x7a84 » (Aide interactive)
LOADURL = 0x026f3cf4                     # C_HMI_InternetConfigMessage::CreateLoadURL(const wstring&)

SYSMSG_C1 = 0x02709eb8                   # C_HMI_SystemMessage::C_HMI_SystemMessage()
SYSMSG_D1 = 0x02709b88                   # C_HMI_SystemMessage::~C_HMI_SystemMessage()
CREATE_NOTIF = 0x02707a84                # CreateNotificationCommand(ulong, t_command_type, ulong)
SEND_MSG = 0x026ae49c                    # C_HMI_ModuleThread::SendMessage(C_HMI_BaseMessage&)
WSTR_ASSIGN = 0x0216d9b4                 # std::wstring::operator=(const wchar_t*) (wchar_t 16 bits)

FLAG = 0x0377d700                        # RAM inscriptible hors .bss (trou fin memset .. début pool)
MAGIC = 0x4d495252                       # 'MIRR'
DEST_CONFIG, VKEY = 0x64d1, 0x48
INT_APP, INT_OPEN_HELP, FROM_CONFIG = 8, 0x35, 0x16
MSG_FRAME = 0x130                        # message système (0x124 o) en r1+8

H = lambda s: bytes.fromhex(s.replace(' ', ''))
ORIG = {
    CFG_HOOK: H('480001bc'),
    EGG_A: H('9421ffd0 7c0802a6 90010034 93a10024 93e1002c 7c3f0b78 3d200249 3929753c'
             ' 7d2903a6 4e800421 7c601b78 901f000c 801f000c 2f800000 419e0134 38600124'
             ' 3d20002a 3929c0a8 7d2903a6 4e800421 7c601b78 901f0018 807f0018 3d200270'
             ' 3929200c 7d2903a6 4e800421 801f0018 901f0008 807f0008 38800000 38a00016'
             ' 38c00054 3d200270'),
    KIM_STUB: H('39291534 7d2903a6 4e800421'),
    LANDING_PAD: H('907f001c 83bf001c 807f0018 3d20002a 3929b1e8 7d2903a6 4e800421'
                   ' 93bf001c 807f001c 3d200031 392934f0 7d2903a6 4e800421'),
    EGG_B: H('3d20032a 38697a10 38800000 38a00000 38c00000 38e00000 39000000 39200000 3d600103'
             ' 396b46d0 7d6903a6 4e800421 813f000c 81290000 3929002c 80090000 7c0903a6 801f000c'
             ' 813f0008 7c030378 7d244b78 4e800421 7c601b78 2f800000 419e0034 3d20032a 38697a30'
             ' 38800000 38a00000 38c00000 38e00000 39000000 39200000 3d600103 396b46d0 7d6903a6'
             ' 4e800421 81610000 800b0004 7c0803a6 83abfff4 83ebfffc 7d615b78 4e800020'),
    HOOK: H('9421ffd0 7c0802a6 90010034 93e1002c 7c3f0b78 3d200289 39299840 7d2903a6 4e800421'
            ' 7c601b78 901f0008 801f0008 2f800000 419e0088 807f0008 3d200288 3929dd80 7d2903a6'
            ' 4e800421 7c601b78 2f800000 419e0038 3d200330 3869aca8 38800000 38a00000 38c00000'
            ' 38e00000 39000000 39200000 3d600103 396b46d0 7d6903a6 4e800421 48000034 3d200330'
            ' 3869aca8 38800000 38a00000 38c00000 38e00000 39000000 39200000 3d600103 396b46d0'
            ' 7d6903a6 4e800421 38000000 7c030378 81610000 800b0004 7c0803a6 83ebfffc 7d615b78'
            ' 4e800020'),
    URL_ADDR: H('9421feb0 7c0802a6 90010154 93a10144 93e1014c 7c3f0b78 3d200289 39299840 7d2903a6'
                ' 4e800421 7c601b78 901f0008 801f0008 2f800000 419e010c 381f000c 7c030378 3d200272'
                ' 392980b0 7d2903a6 4e800421 381f000c 7c030378 38800000 38a00001 38c034bc 38e00001'
                ' 3d200271 39294988 7d2903a6 4e800421 7c601b78 2f800000 419e0050 801f0008 393f000c'
                ' 7c030378 7d244b78 3d20026b 3929e49c 7d2903a6 4e800421 7c601b78 2f800000 419e0040'
                ' 3d200330 3869abd8 3d200103 392946c8 7d2903a6 4cc63182 4e800421 48000020 3d200330'
                ' 386990c0 3d200103 392946c8 7d2903a6 4cc63182 4e800421 381f000c 7c030378 3d200271'
                ' 39297d80 7d2903a6 4e800421 4800003c 907f0138 83bf0138 381f000c 7c030378 3d200271'
                ' 39297d80 7d2903a6 4e800421 93bf0138 807f0138 3d200031 392934f0 7d2903a6 4e800421'
                ' 81610000 800b0004 7c0803a6 83abfff4 83ebfffc 7d615b78 4e800020'),
    STUB_S: H('9421feb0 7c0802a6 90010154 93a10144 93e1014c 7c3f0b78 3d200289'),
    LOADURL: H('9421ffe0'),
    HELP_SITES[0]: H('3d200270 39297a84'),
    HELP_SITES[1]: H('3d200270 39297a84'),
}
# autres patchs connus du paquet (ne doivent pas être recouverts)
OTHER = [(0x01826638, 4, 'BT capacité'), (0x0182664c, 4, 'BT cible'),
         (0x024f9fe8, 36, 'comodo'), (0x02521dc8, 4, 'comodo')]


# ---------------------------------------------------------------- encodeur PPC minimal
def _d(v): return v & 0xffff
def addi(rd, ra, imm): return (14 << 26) | (rd << 21) | (ra << 16) | _d(imm)
def addis(rd, ra, imm): return (15 << 26) | (rd << 21) | (ra << 16) | _d(imm)
def li(rd, imm): return addi(rd, 0, imm)
def lis(rd, imm): return addis(rd, 0, imm)
def ori(ra, rs, imm): return (24 << 26) | (rs << 21) | (ra << 16) | _d(imm)
def lwz(rd, d, ra): return (32 << 26) | (rd << 21) | (ra << 16) | _d(d)
def stw(rs, d, ra): return (36 << 26) | (rs << 21) | (ra << 16) | _d(d)
def stwu(rs, d, ra): return (37 << 26) | (rs << 21) | (ra << 16) | _d(d)
def mr(ra, rs): return (31 << 26) | (rs << 21) | (ra << 16) | (rs << 11) | (444 << 1)
def cmpwi(crf, ra, imm): return (11 << 26) | (crf << 23) | (ra << 16) | _d(imm)
def cmpw(crf, ra, rb): return (31 << 26) | (crf << 23) | (ra << 16) | (rb << 11)
def mtctr(rs): return 0x7c0903a6 | (rs << 21)
MFLR_R0, MTLR_R0, BCTRL, BCTR = 0x7c0802a6, 0x7c0803a6, 0x4e800421, 0x4e800420


def hi_lo(v):
    lo = v & 0xffff
    return ((v >> 16) + (1 if lo & 0x8000 else 0)) & 0xffff, lo


def b(src, dst, link=False):
    disp = dst - src
    assert -0x2000000 <= disp < 0x2000000 and disp % 4 == 0, 'branche hors portée'
    return (18 << 26) | (disp & 0x03fffffc) | (1 if link else 0)


def cmplwi(crf, ra, imm): return (10 << 26) | (crf << 23) | (ra << 16) | _d(imm)


def blt_cr7(src, dst):
    disp = dst - src
    assert -0x8000 <= disp < 0x8000 and disp % 4 == 0
    return (16 << 26) | (12 << 21) | (28 << 16) | (disp & 0xfffc)


def bne_cr7(src, dst):
    disp = dst - src
    assert -0x8000 <= disp < 0x8000 and disp % 4 == 0
    return (16 << 26) | (4 << 21) | (30 << 16) | (disp & 0xfffc)


def call(addr):          # lis r9 ; addi r9 ; mtctr r9 ; bctrl
    h, l = hi_lo(addr)
    return [lis(9, h), addi(9, 9, l), mtctr(9), BCTRL]


def words(ws): return b''.join(struct.pack('>I', w & 0xffffffff) for w in ws)


def assemble(prog, place):
    """prog : liste d'entiers, ('label',n), ('bne',n), ('b',adresse). place(i) -> adresse du i-ème mot."""
    labels, flat = {}, []
    for it in prog:
        if isinstance(it, tuple) and it[0] == 'label':
            labels[it[1]] = len(flat)
        else:
            flat.append(it)
    out = []
    for i, it in enumerate(flat):
        a = place(i)
        if isinstance(it, tuple):
            if it[0] == 'bne':
                out.append(bne_cr7(a, place(labels[it[1]])))
            elif it[0] == 'blt':
                out.append(blt_cr7(a, place(labels[it[1]])))
            else:
                out.append(b(a, it[1]))
        else:
            out.append(it)
    return out


def build_egg2():
    fh, fl = hi_lo(FLAG)
    prog = [0x9421ffd0, MFLR_R0, 0x90010034, 0x93a10024, 0x93e1002c, 0x7c3f0b78,  # prologue d'origine
            li(0, 0), stw(0, 0x18, 31),            # 0x18(r31)=NULL pour le pad d'origine
            lwz(11, 0, 31), lwz(9, 0x40, 11), cmpwi(7, 9, VKEY), ('bne', 'out'),
            lwz(29, 0x38, 11),                     # r29 = this (C_HMI_CONFIG_APP_BASE*)
            lis(9, fh), lis(0, MAGIC >> 16), ori(0, 0, MAGIC & 0xffff), stw(0, fl, 9),
            stwu(1, -MSG_FRAME, 1),
            addi(3, 1, 8)] + call(SYSMSG_C1) + [
            addi(3, 1, 8), li(4, INT_APP), li(5, INT_OPEN_HELP), li(6, FROM_CONFIG)] + call(CREATE_NOTIF) + [
            mr(3, 29), addi(4, 1, 8)] + call(SEND_MSG) + [
            addi(3, 1, 8)] + call(SYSMSG_D1) + [
            addi(1, 1, MSG_FRAME),
            ('label', 'out'),
            lwz(11, 0, 1), lwz(0, 4, 11), MTLR_R0, lwz(29, -0xc, 11), lwz(31, -4, 11), mr(1, 11),
            ('b', CFG_RESUME)]
    na = EGG_A_WORDS - 1                           # dernier mot de la zone A = saut vers B
    def place(i):
        return EGG_A + 4 * i if i < na else EGG_B + 4 * (i - na)
    flat = assemble(prog, place)
    a_part = flat[:na] + [b(EGG_A + 4 * na, EGG_B)]
    b_part = flat[na:]
    assert EGG_B + 4 * len(b_part) <= EGG_B_END
    return words(a_part), words(b_part)


def build_hook():
    fh, fl = hi_lo(FLAG)
    uh, ul = hi_lo(URL_ADDR)
    prog = [0x9421ffd0, MFLR_R0, 0x90010034, 0x93e1002c, 0x7c3f0b78,   # = prologue du FDE de la zone
            stw(3, 8, 31), stw(4, 0xc, 31),
            lis(9, fh), lwz(0, fl, 9), lis(11, MAGIC >> 16), ori(11, 11, MAGIC & 0xffff),
            cmpw(7, 0, 11), ('bne', 'out'),
            # std::wstring Dinkumware (mesuré en RAM QEMU le 2026-12-02) : +0 proxy, +4 _Bx (tampon de
            # 8 wchar_t ou pointeur), +0x14 _Mysize, +0x18 _Myres ; texte sur le tas si _Myres >= 8.
            lwz(0, 0x18, 4), cmplwi(7, 0, 8), addi(9, 4, 4), ('blt', 'court'),
            lwz(9, 4, 4),
            ('label', 'court'),
            lwz(0, 0, 9), lis(11, 0x0071), ori(11, 11, 0x0072), cmpw(7, 0, 11), ('bne', 'out'),   # "qr"
            lwz(0, 4, 9), lis(11, 0x0063), ori(11, 11, 0x003a), cmpw(7, 0, 11), ('bne', 'out'),   # "c:"
            mr(3, 4), lis(4, uh), addi(4, 4, ul)] + call(WSTR_ASSIGN) + [
            ('label', 'out'),
            lwz(3, 8, 31), lwz(4, 0xc, 31),
            lwz(11, 0, 1), lwz(0, 4, 11), MTLR_R0, lwz(31, -4, 11), mr(1, 11),
            0x9421ffe0, ('b', LOADURL + 4)]                # instruction écrasée + reprise
    flat = assemble(prog, lambda i: HOOK + 4 * i)
    assert HOOK + 4 * len(flat) <= HOOK_END
    return words(flat)


def build_stub():
    fh, fl = hi_lo(FLAG)
    ch, cl = hi_lo(CREATE_NOTIF)
    return words([lis(9, fh), li(0, 0), stw(0, fl, 9), lis(9, ch), addi(9, 9, cl), mtctr(9), BCTR])


def url_blob(url):
    if url.strip() == 'proxy':
        raise SystemExit('URL « proxy » interdite (loadUrl la traite comme un réglage de proxy)')
    raw = url.encode('utf-16-be') + b'\0\0'
    raw += b'\0' * (-len(raw) % 4)
    if URL_ADDR + len(raw) > URL_END:
        raise SystemExit('URL trop longue (max %d caractères)' % ((URL_END - URL_ADDR) // 2 - 1))
    return raw


def jt_addr(case): return JT_BASE + 4 * (case - JT_FIRST)
def jt_word(target): return struct.pack('>i', target - JT_BASE)


def build_patches(url, au_relachement):
    egg_a, egg_b = build_egg2()
    sh, sl = hi_lo(STUB_S)
    p = [(jt_addr(0x400), jt_word(KIM_DEFAULT), jt_word(KIM_STUB),
          'KIM_15 : cas 0x400 (Internet appui long) -> bloc 0x02497b00'),
         (KIM_STUB, ORIG[KIM_STUB], words([li(4, DEST_CONFIG), li(5, VKEY), b(KIM_STUB + 8, KIM_SEND)]),
          'li r4,0x64d1 ; li r5,0x48 ; b 0x014dcd74 -> SendKeyEventNoAutoRepeat(this,0x64d1,0x48,0)'),
         (CFG_HOOK, ORIG[CFG_HOOK], words([b(CFG_HOOK, EGG_A, link=True)]),
          'HandleKeyboardMessage : « b 0x0249f490 » -> « bl 0x02497a78 » (EGG2)'),
         (EGG_A, ORIG[EGG_A], egg_a, 'EGG2 partie 1 : touche 0x48 -> drapeau + message INT_OPEN_HELP_MENU'),
         (EGG_B, ORIG[EGG_B][:len(egg_b)], egg_b, 'EGG2 partie 2 (après le pad d\'exception d\'origine)'),
         (LOADURL, ORIG[LOADURL], words([b(LOADURL, HOOK)]),
          'CreateLoadURL : « stwu r1,-0x20(r1) » -> « b HOOK »'),
         (HOOK, ORIG[HOOK][:len(build_hook())], build_hook(),
          'HOOK : si drapeau et URL "qrc:..." -> wstring = URL fixe ; puis CreateLoadURL d\'origine'),
         (STUB_S, ORIG[STUB_S], build_stub(), 'STUB Aide interactive : drapeau = 0 ; b CreateNotificationCommand')]
    blob = url_blob(url)
    p.append((URL_ADDR, ORIG[URL_ADDR][:len(blob)], blob, 'URL UTF-16BE « %s »' % url))
    for site in HELP_SITES:
        p.append((site, ORIG[site], words([lis(9, sh), addi(9, 9, sl)]),
                  'Aide interactive : CreateNotificationCommand -> STUB (remise à zéro du drapeau)'))
    if au_relachement:
        p.append((jt_addr(0x3fd), jt_word(KIM_INTERNET), jt_word(KIM_DEFAULT), 'KIM_15 : cas 0x3fd -> default'))
        p.append((jt_addr(0x3fe), jt_word(KIM_DEFAULT), jt_word(KIM_INTERNET), 'KIM_15 : cas 0x3fe -> ex-0x3fd'))
    return p


def check(data, patches):
    ok = True
    for addr, orig, new, _w in patches:
        off = addr - APP_BASE
        cur = bytes(data[off:off + len(new)])
        if cur != orig:
            print('ERREUR 0x%08x : attendu %s, trouvé %s' % (addr, orig.hex(), cur.hex()))
            ok = False
    spans = sorted((a, a + len(n)) for a, _o, n, _w in patches)
    for (a1, e1), (a2, e2) in zip(spans, spans[1:]):
        if a2 < e1:
            print('ERREUR : chevauchement 0x%08x / 0x%08x' % (a1, a2)); ok = False
    lp = ORIG[LANDING_PAD]
    if bytes(data[LANDING_PAD - APP_BASE:LANDING_PAD - APP_BASE + len(lp)]) != lp:
        print('ERREUR : pad d\'exception inattendu'); ok = False
    for a, e in spans:
        if a < LANDING_PAD + len(lp) and LANDING_PAD < e:
            print('ERREUR : 0x%08x recouvre le pad d\'exception' % a); ok = False
        for oa, ol, name in OTHER:
            if a < oa + ol and oa < e:
                print('ERREUR : 0x%08x recouvre le patch %s 0x%08x' % (a, name, oa)); ok = False
    return ok


def show(patches):
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_PPC, capstone.CS_MODE_32 | capstone.CS_MODE_BIG_ENDIAN)
    for addr, orig, new, why in patches:
        print('-- 0x%08x (offset 0x%07x, %d o) : %s' % (addr, addr - APP_BASE, len(new), why))
        if addr == URL_ADDR or JT_BASE <= addr < JT_BASE + 0x200:
            print('   avant %s\n   après %s' % (orig.hex(), new.hex()))
            continue
        for i in range(0, len(new), 4):
            ins = next(md.disasm(new[i:i + 4], addr + i), None)
            print('   %08x  %s  %s' % (addr + i, new[i:i + 4].hex(), (ins.mnemonic + ' ' + ins.op_str) if ins else '??'))


# ---------------------------------------------------------------- émulation unicorn
def emulate(img, url):
    from unicorn import Uc, UC_ARCH_PPC, UC_MODE_PPC32, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
    from unicorn import ppc_const as P
    R = lambda n: getattr(P, 'UC_PPC_REG_%d' % n)
    SP, OBJ, HEAP, SENT = 0x10080000, 0x10010000, 0x10040000, 0x0100de00
    fails = []

    def expect(cond, msg):
        print(('  OK   ' if cond else '  ÉCHEC ') + msg)
        if not cond:
            fails.append(msg)

    def make():
        mu = Uc(UC_ARCH_PPC, UC_MODE_PPC32 | UC_MODE_BIG_ENDIAN)
        mu.mem_map(APP_BASE, 0x02800000)               # 0x01000000..0x03800000 (image + bss + drapeau)
        mu.mem_write(APP_BASE, bytes(img))
        mu.mem_map(0x10000000, 0x100000)
        for n in range(13, 32):
            mu.reg_write(R(n), 0x13130000 + n)
        return mu

    def rd32(mu, a): return struct.unpack('>I', bytes(mu.mem_read(a, 4)))[0]
    def wr32(mu, a, v): mu.mem_write(a, struct.pack('>I', v))
    def wstr(mu, p):
        s = b''
        while True:
            c = bytes(mu.mem_read(p + len(s), 2))
            if c == b'\0\0':
                return s.decode('utf-16-be')
            s += c

    def run(mu, start, stop, stubs, n=4000):
        calls = []
        def hk(uc, addr, size, ud):
            if addr in stubs:
                name, fn = stubs[addr]
                calls.append((name, [uc.reg_read(R(k)) for k in (3, 4, 5, 6)], rd32(uc, FLAG)))
                if fn:
                    fn(uc)
                uc.reg_write(P.UC_PPC_REG_PC, uc.reg_read(P.UC_PPC_REG_LR))
            if addr == stop:
                uc.emu_stop()
        mu.hook_add(UC_HOOK_CODE, hk)
        mu.emu_start(start, 0xffffffff, count=n)
        return calls

    def nonvol_ok(mu, skip=()):
        return all(mu.reg_read(R(n)) == 0x13130000 + n for n in range(13, 32) if n not in skip)

    print('[1] KIM : HandleKbdEvent_NotDiag_NotEC_15(cmd)')
    for cmd in (0x400, 0x3fd, 0x401):
        mu = make()
        mu.reg_write(R(1), SP); mu.reg_write(R(3), 0x10020000); mu.reg_write(R(4), cmd)
        mu.reg_write(P.UC_PPC_REG_LR, SENT)
        calls = run(mu, 0x014dcc58, SENT, {0x014da78c: ('SendKey', None), 0x014db228: ('Fct6', lambda u: u.reg_write(R(3), 0)),
                                           0x014db11c: ('Fct9', lambda u: u.reg_write(R(3), 0)), 0x014db1a4: ('Fct8', lambda u: u.reg_write(R(3), 0)),
                                           0x014da89c: ('DarkWakeUP', None)})
        sk = [c[1] for c in calls if c[0] == 'SendKey']
        if cmd == 0x400:
            expect(sk == [[0x10020000, DEST_CONFIG, VKEY, 0]], 'cmd 0x400 -> SendKeyEventNoAutoRepeat(this,0x64d1,0x48,0) %s' % sk)
        elif cmd == 0x3fd:
            expect(any(s[1] == 0x64ca and s[2] == 0x46 for s in sk), 'cmd 0x3fd -> inchangé (0x64ca,\'F\')')
        else:
            expect(sk == [], 'cmd 0x401 -> rien')
        expect(mu.reg_read(R(1)) == SP, '   pile restaurée')

    print('[2] Config : HandleKeyboardMessage, touche relâchée')
    for key in (0x48, 0x41):
        mu = make()
        mu.reg_write(R(1), SP); mu.reg_write(R(31), SP)
        wr32(mu, SP + 0x40, key); wr32(mu, SP + 0x38, OBJ)
        calls = run(mu, CFG_HOOK, CFG_RESUME, {SYSMSG_C1: ('C1', None), CREATE_NOTIF: ('Create', None),
                                               SEND_MSG: ('SendMessage', None), SYSMSG_D1: ('D1', None)})
        names = [c[0] for c in calls]
        ok_regs = mu.reg_read(R(1)) == SP and nonvol_ok(mu, skip=(31,)) and mu.reg_read(R(31)) == SP
        if key == 0x48:
            msg = SP - 0x30 - MSG_FRAME + 8
            expect(names == ['C1', 'Create', 'SendMessage', 'D1'], 'touche 0x48 -> %s' % names)
            cr = dict((c[0], c) for c in calls)
            expect(cr['C1'][1][0] == msg and cr['D1'][1][0] == msg, '   message sur la pile @0x%08x' % msg)
            expect(cr['Create'][1] == [msg, INT_APP, INT_OPEN_HELP, FROM_CONFIG],
                   '   CreateNotificationCommand(msg, 8, 0x35, 0x16) %s' % [hex(x) for x in cr['Create'][1]])
            expect(cr['SendMessage'][1][:2] == [OBJ, msg], '   SendMessage(this, msg)')
            expect(cr['C1'][2] == MAGIC, '   drapeau = MAGIC avant l\'envoi')
        else:
            expect(names == [] and rd32(mu, FLAG) == 0, 'touche 0x41 -> aucun appel, drapeau inchangé')
        expect(ok_regs, '   r1/r29/r31 et r13..r30 restaurés, retour en 0x0249f490')

    print('[3] CreateLoadURL (accroche) — wstring Dinkumware : +4 tampon/pointeur, +0x14 taille, +0x18 capacité')
    def mkws(mu, ws, txt, data_p):
        raw = txt.encode('utf-16-be') + b'\0\0'
        res = max(7, len(txt)) if len(txt) < 8 else (len(txt) | 0xf)
        wr32(mu, ws, ws + 4)
        if res >= 8:
            mu.mem_write(data_p, raw); wr32(mu, ws + 4, data_p)
        else:
            mu.mem_write(ws + 4, raw)
        wr32(mu, ws + 0x14, len(txt)); wr32(mu, ws + 0x18, res)
    def rdws(mu, ws):
        return wstr(mu, rd32(mu, ws + 4) if rd32(mu, ws + 0x18) >= 8 else ws + 4)
    for flag, start in ((MAGIC, 'qrc:/UserGuide/index_FR.html'), (0, 'qrc:/UserGuide/index_FR.html'),
                        (MAGIC, 'http://portail/'), (MAGIC, 'qrc:/a'), (0, 'qrc:/a')):
        mu = make()
        wr32(mu, FLAG, flag)
        data_p, ws = HEAP + 0x100, HEAP
        mkws(mu, ws, start, data_p)
        mu.reg_write(R(1), SP); mu.reg_write(R(3), OBJ); mu.reg_write(R(4), ws)
        mu.reg_write(P.UC_PPC_REG_LR, SENT)
        newp = HEAP + 0x800
        def assign(u):     # std::wstring::operator=(const wchar_t*) simulé (Dinkumware) : texte sur le tas
            s2 = wstr(u, u.reg_read(R(4))); o = u.reg_read(R(3))
            u.mem_write(newp, s2.encode('utf-16-be') + b'\0\0')
            wr32(u, o + 4, newp); wr32(u, o + 0x14, len(s2)); wr32(u, o + 0x18, len(s2) | 0xf)
        calls = run(mu, LOADURL, LOADURL + 4, {WSTR_ASSIGN: ('assign', assign)})
        res = rdws(mu, ws)
        frame_ok = (mu.reg_read(R(1)) == SP - 0x20 and rd32(mu, SP - 0x20) == SP and mu.reg_read(R(3)) == OBJ
                    and mu.reg_read(R(4)) == ws and mu.reg_read(P.UC_PPC_REG_LR) == SENT and nonvol_ok(mu))
        want = url if (flag == MAGIC and start.startswith('qrc:')) else start
        expect(res == want, 'drapeau=%#x url=%s -> %s' % (flag, start, res))
        if want == url:
            expect(calls and calls[0][1][0] == ws, '   operator=(&url, L"...") appelé sur la wstring de l\'appelant')
        else:
            expect(not calls, '   operator= non appelé')
        expect(frame_ok, '   reprise en 0x026f3cf8 avec cadre 0x20, r3/r4/LR/r13..r31 intacts')

    print('[4] Aide interactive (2 sites)')
    for site in HELP_SITES:
        mu = make()
        wr32(mu, FLAG, MAGIC)
        mu.reg_write(R(3), 0x10030000); mu.reg_write(R(4), 8); mu.reg_write(R(5), 0x35); mu.reg_write(R(6), 0x16)
        calls = run(mu, site, site + 0x10, {CREATE_NOTIF: ('Create', None)})
        expect(len(calls) == 1 and calls[0][1] == [0x10030000, 8, 0x35, 0x16] and calls[0][2] == 0,
               '0x%08x -> drapeau = 0 puis CreateNotificationCommand(msg,8,0x35,0x16)' % site)
        expect(nonvol_ok(mu), '   r13..r31 intacts')
    print('ÉMULATION : %s' % ('OK' if not fails else '%d ÉCHEC(S)' % len(fails)))
    return not fails


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('sortie', nargs='?', help='fichier .dec patché à écrire (jamais l\'original)')
    ap.add_argument('--source', default=SRC)
    ap.add_argument('--url', default=DEFAULT_URL)
    ap.add_argument('--json', help='écrit aussi le patch au format patchlab / repack_smeg.py')
    ap.add_argument('--internet-au-relachement', action='store_true')
    ap.add_argument('--verifier', action='store_true', help='contrôle seulement')
    ap.add_argument('--emuler', action='store_true', help='contrôle + émulation unicorn')
    a = ap.parse_args()

    data = bytearray(open(a.source, 'rb').read())
    if len(data) != SRC_SIZE:
        raise SystemExit('ABANDON : %s fait %d o (attendu %d)' % (a.source, len(data), SRC_SIZE))
    patches = build_patches(a.url, a.internet_au_relachement)
    if not check(data, patches):
        raise SystemExit('ABANDON : octets d\'origine non conformes, rien n\'est écrit')
    show(patches)
    img = bytearray(data)
    for addr, _o, new, _w in patches:
        img[addr - APP_BASE:addr - APP_BASE + len(new)] = new
    if a.emuler and not emulate(img, a.url):
        raise SystemExit('ABANDON : émulation en échec')
    if a.verifier or a.emuler or not a.sortie:
        print('OK : octets d\'origine conformes (aucun fichier écrit)')
        return
    if os.path.abspath(a.sortie).lower() == os.path.abspath(a.source).lower():
        raise SystemExit('ABANDON : la sortie doit être différente de l\'original')
    with open(a.sortie, 'wb') as fh:
        fh.write(img)
    print('écrit : %s' % a.sortie)
    if a.json:
        spec = {'name': 'Faux mirror : appui long Internet -> notice sur %s' % a.url,
                'description': 'Voir repack/mirror_plan.md. Remplace l\'easter egg (mêmes P1/P2/P3).',
                'firmware': 'SMEG 5.43.A.R2 — NAV f_BigQuick (flux 1) @ 0x01000000',
                'patches': [{'addr': '0x%08x' % addr, 'orig': orig.hex(), 'new': new.hex(), 'comment': why}
                            for addr, orig, new, why in patches]}
        with open(a.json, 'w', encoding='utf-8') as fh:
            json.dump(spec, fh, ensure_ascii=False, indent=2)
        print('écrit : %s' % a.json)


if __name__ == '__main__':
    sys.exit(main())
