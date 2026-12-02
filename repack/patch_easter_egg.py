#!/usr/bin/env py
# -*- coding: utf-8 -*-
"""Easter egg SMEG+ : appui LONG sur la touche façade INTERNET -> popup « Coucou c'est Damien ».

    py -I repack\\patch_easter_egg.py SORTIE.dec                 # image inflatée patchée (flux 1)
    py -I repack\\patch_easter_egg.py SORTIE.dec --json SORTIE.json   # + patch au format patchlab
    py -I repack\\patch_easter_egg.py SORTIE.dec --internet-au-relachement
    py -I repack\\patch_easter_egg.py --verifier                 # contrôle seul, rien n'est écrit

Entrée : C:\\SMEG\\SMEG_PLUS_UPG\\NAV\\AppBin\\f_BigQuick.bin.dec = flux 1 inflaté de f_BigQuick.bin,
chargé à 0x01000000 (offset fichier = adresse - 0x01000000). (f_BigQuick_2.bin.dec est le FLUX 2,
module Internet : il n'est PAS concerné.) L'original n'est jamais modifié ; SORTIE doit être
différente de l'entrée. Le JSON produit (addr/orig/new) se donne tel quel à repack_smeg.py, puis
slim_c4.py régénère ctrl.bin et contract.dat.

Chaîne existante (Réglages long, preuve dans easter_egg_plan.md) :
  façade touche 0x17 état 4 -> C_KEYBOARD::UpdateKeyCommand = 0x335+3 = 0x338
  -> C_BCM_KIM::HandleKbdEvent_NotDiag_NotEC_12 -> SendKeyEventNoAutoRepeat(0x64ca,'H'=0x48,0)
  -> bureau (desktopServices.sqlite current_menu : touche 72 -> item 22016=0x5600, appli 22)
  -> écran C_HMI_CONFIG_SystemInformation_M3Z_Z1.
Internet = touche 0x1b -> commandes 0x3fd..0x406 ; seul 0x3fd (état 1 = appui) est traité
(-> 'F' 0x46 vers le bureau). 0x400 (état 4 = appui long) tombe dans le « default » (rien).

Patch (aucune table SQL ni fichier autre que f_BigQuick touché) :
  P1  table de saut de HandleKbdEvent_NotDiag_NotEC_15 (base 0x02f47ab0), entrée 0x400
      -> petit bloc KIM : li r4,0x64d1 ; li r5,0x48 ; b 0x014dcd74
      (0x64d1 = destination n°7 = appli Configuration, enregistrée par C_HMI_CONFIG_APP_BASE ;
       0x014dcd74 = bloc commun existant « SendKeyEventNoAutoRepeat(this,r4,r5,0) ; return »).
  P2  C_HMI_CONFIG_APP_BASE::HandleKeyboardMessage @0x0249f2d4 : le « b 0x0249f490 » (touche
      relâchée ni 0x54 ni 0x1000055) devient « bl EGG ».
  P3  EGG remplace le corps de do_test_engg_cheat_code (commande de debug shell, aucun appel dans
      l'image) : même prologue que l'original (le FDE .eh_frame reste juste), puis
      si touche == 0x48 : m_cheatcodeMessage(this+0x50e88) = TEXTE ; ActivateConfigPopup(this,0x55f8)
      (popup C_HMI_CONFIG_POPUP_EngineModeFeedback_INF_Z2, qui affiche m_cheatcodeMessage) ;
      sortie : épilogue d'origine puis « b 0x0249f490 » (reprise normale de la fonction appelante).
  P4  le texte ASCII terminé par 0, à 0x02497b50 (zone morte de la même fonction).
  Option --internet-au-relachement (P5) : l'action normale d'Internet passe de l'état 1 (appui)
      à l'état 2 (relâchement court), comme Réglages (0x336). Sans elle, un appui long ouvre
      d'abord Internet (dès l'appui) puis la popup s'affiche par-dessus.
"""
import argparse
import json
import os
import struct
import sys

APP_BASE = 0x01000000
SRC = r'C:\SMEG\SMEG_PLUS_UPG\NAV\AppBin\f_BigQuick.bin.dec'
SRC_SIZE = 39863376
DEFAULT_TEXT = "Coucou c'est Damien"

# ---------------------------------------------------------------- adresses (NAV 5.43.A.R2)
JT_BASE = 0x02f47ab0          # table de saut de C_BCM_KIM::HandleKbdEvent_NotDiag_NotEC_15
JT_FIRST = 0x3d5              # premier cas de la table (cmplwi r0,0x72 après addi r0,r4,-0x3d5)
KIM_DEFAULT = 0x014dcd1c      # cible « default » (épilogue, return 0)
KIM_INTERNET = 0x014dcf00     # cas 0x3fd (Internet appui) -> 'F' vers le bureau
KIM_SEND = 0x014dcd74         # bloc commun : SendKeyEventNoAutoRepeat(r3=this,r4,r5,r6=0) ; return
CFG_HOOK = 0x0249f2d4         # HandleKeyboardMessage : « b 0x0249f490 » (touche non reconnue)
CFG_RESUME = 0x0249f490
EGG = 0x02497a78              # do_test_engg_cheat_code (392 o jusqu'à 0x02497c00, FDE pc_range 0x188)
KIM_STUB = 0x02497b00
LANDING_PAD = 0x02497b1c      # pad d'exception d'origine (gardé intact, 0x02497b1c..0x02497b50)
TEXT_ADDR = 0x02497b50
TEXT_END = 0x02497c00
STRING_ASSIGN = 0x02062634    # std::string::operator=(const char*)  (_ZNSsaSEPKc)
ACTIVATE_POPUP = 0x02491ae4   # C_HMI_CONFIG_APP_BASE::ActivateConfigPopup(unsigned long)
POPUP_ID = 0x55f8             # EngineModeFeedback_INF_Z2 (texte = m_cheatcodeMessage, 30 s)
MSG_OFF = 0x50e88             # C_HMI_CONFIG_APP_BASE::m_cheatcodeMessage (std::string)
DEST_CONFIG = 0x64d1          # CDD destination KIM n°7 (RegisterAsDestination(7,0x16))
VKEY = 0x48                   # 'H' : valide pour CheckRightKey, ignorée par l'appli Config

# octets d'origine attendus (relevés sur le .dec, désassemblés dans easter_egg_plan.md)
ORIG = {
    CFG_HOOK: '480001bc',
    EGG: ('9421ffd0 7c0802a6 90010034 93a10024 93e1002c 7c3f0b78 3d200249 3929753c'
          ' 7d2903a6 4e800421 7c601b78 901f000c 801f000c 2f800000 419e0134 38600124'
          ' 3d20002a 3929c0a8 7d2903a6 4e800421 7c601b78 901f0018 807f0018 3d200270'
          ' 3929200c 7d2903a6 4e800421 801f0018 901f0008 807f0008 38800000 38a00016'
          ' 38c00054 3d200270'),
    KIM_STUB: '39291534 7d2903a6 4e800421',
    LANDING_PAD: ('907f001c 83bf001c 807f0018 3d20002a 3929b1e8 7d2903a6 4e800421'
                  ' 93bf001c 807f001c 3d200031 392934f0 7d2903a6 4e800421'),
}


# ---------------------------------------------------------------- encodeur PPC minimal
def _d(v):
    return v & 0xffff


def addi(rd, ra, imm):  return (14 << 26) | (rd << 21) | (ra << 16) | _d(imm)
def addis(rd, ra, imm): return (15 << 26) | (rd << 21) | (ra << 16) | _d(imm)
def li(rd, imm):        return addi(rd, 0, imm)
def lis(rd, imm):       return addis(rd, 0, imm)
def lwz(rd, d, ra):     return (32 << 26) | (rd << 21) | (ra << 16) | _d(d)
def stw(rs, d, ra):     return (36 << 26) | (rs << 21) | (ra << 16) | _d(d)
def mr(ra, rs):         return (31 << 26) | (rs << 21) | (ra << 16) | (rs << 11) | (444 << 1)
def cmpwi(crf, ra, imm): return (11 << 26) | (crf << 23) | (ra << 16) | _d(imm)
def mtctr(rs):          return 0x7c0903a6 | (rs << 21)
MTLR_R0 = 0x7c0803a6
BCTRL = 0x4e800421


def b(src, dst, link=False):
    disp = dst - src
    assert -0x2000000 <= disp < 0x2000000 and disp % 4 == 0, 'branche hors portée'
    return (18 << 26) | (disp & 0x03fffffc) | (1 if link else 0)


def bne_cr7(src, dst):
    disp = dst - src
    assert -0x8000 <= disp < 0x8000 and disp % 4 == 0
    return (16 << 26) | (4 << 21) | (30 << 16) | (disp & 0xfffc)   # BO=4 (si faux), BI=cr7.eq


def hi_lo(v):
    lo = v & 0xffff
    hi = (v >> 16) + (1 if lo & 0x8000 else 0)
    return hi & 0xffff, lo


def words(ws):
    return b''.join(struct.pack('>I', w & 0xffffffff) for w in ws)


def build_egg(text_addr):
    """Corps de remplacement de do_test_engg_cheat_code @0x02497a78 (34 instructions)."""
    a = EGG
    out = []
    # prologue IDENTIQUE à l'original (le FDE .eh_frame de 0x02497a78 reste exact)
    out += [0x9421ffd0, 0x7c0802a6, 0x90010034, 0x93a10024, 0x93e1002c, 0x7c3f0b78]
    out += [li(0, 0), stw(0, 0x18, 31)]          # 0x18(r31)=NULL : le pad d'origine fera delete(NULL)
    out += [lwz(11, 0, 31),                       # r11 = r1 de l'appelant = son r31 (cadre -O0)
            lwz(9, 0x40, 11),                     # touche relâchée (stockée par l'appelant en 0x40)
            cmpwi(7, 9, VKEY)]
    bne_at = a + 4 * len(out)
    out.append(None)                              # bne cr7, sortie (résolu plus bas)
    s_hi, s_lo = hi_lo(text_addr)
    f_hi, f_lo = hi_lo(STRING_ASSIGN)
    p_hi, p_lo = hi_lo(ACTIVATE_POPUP)
    m_hi, m_lo = hi_lo(MSG_OFF)
    out += [lwz(29, 0x38, 11),                    # r29 = this (C_HMI_CONFIG_APP_BASE*)
            addis(3, 29, m_hi), addi(3, 3, m_lo), # r3 = &m_cheatcodeMessage
            lis(4, s_hi), addi(4, 4, s_lo),       # r4 = TEXTE
            lis(9, f_hi), addi(9, 9, f_lo), mtctr(9), BCTRL,
            mr(3, 29), li(4, POPUP_ID),
            lis(9, p_hi), addi(9, 9, p_lo), mtctr(9), BCTRL]
    exit_at = a + 4 * len(out)
    out[(bne_at - a) // 4] = bne_cr7(bne_at, exit_at)
    # épilogue d'origine, mais retour par « b 0x0249f490 » au lieu de blr
    out += [lwz(11, 0, 1), lwz(0, 4, 11), MTLR_R0, lwz(29, -0xc, 11), lwz(31, -4, 11), mr(1, 11)]
    out.append(b(a + 4 * len(out), CFG_RESUME))
    assert len(out) == 34, len(out)
    return words(out)


def jt_addr(case):
    return JT_BASE + 4 * (case - JT_FIRST)


def jt_word(target):
    return struct.pack('>i', target - JT_BASE)


def build_patches(text, au_relachement):
    raw = text.encode('ascii')                    # ConvertStrToWStr : on reste en ASCII
    blob = raw + b'\x00'
    blob += b'\x00' * (-len(blob) % 4)
    if TEXT_ADDR + len(blob) > TEXT_END:
        raise SystemExit('texte trop long (max %d caractères)' % (TEXT_END - TEXT_ADDR - 1))
    p = []
    p.append((jt_addr(0x400), jt_word(KIM_DEFAULT), jt_word(KIM_STUB),
              "KIM_15 : cas 0x400 (Internet, état 4 = appui long) -> bloc 0x02497b00 (au lieu du default)"))
    p.append((KIM_STUB, bytes.fromhex(ORIG[KIM_STUB].replace(' ', '')),
              words([li(4, DEST_CONFIG), li(5, VKEY), b(KIM_STUB + 8, KIM_SEND)]),
              "li r4,0x64d1 ; li r5,0x48 ; b 0x014dcd74 -> SendKeyEventNoAutoRepeat(this,0x64d1,0x48,0)"))
    p.append((CFG_HOOK, bytes.fromhex(ORIG[CFG_HOOK]), words([b(CFG_HOOK, EGG, link=True)]),
              "HandleKeyboardMessage : « b 0x0249f490 » -> « bl 0x02497a78 » (EGG)"))
    p.append((EGG, bytes.fromhex(ORIG[EGG].replace(' ', '')), build_egg(TEXT_ADDR),
              "EGG : si touche==0x48 -> m_cheatcodeMessage=TEXTE ; ActivateConfigPopup(0x55f8)"))
    p.append((TEXT_ADDR, None, blob, 'texte « %s » (ASCII, NUL final)' % text))
    if au_relachement:
        p.append((jt_addr(0x3fd), jt_word(KIM_INTERNET), jt_word(KIM_DEFAULT),
                  'KIM_15 : cas 0x3fd (Internet appui) -> default'))
        p.append((jt_addr(0x3fe), jt_word(KIM_DEFAULT), jt_word(KIM_INTERNET),
                  'KIM_15 : cas 0x3fe (Internet relâchement court) -> ancien code du cas 0x3fd'))
    return p


def check(data, patches):
    ok = True
    for addr, orig, new, why in patches:
        off = addr - APP_BASE
        cur = bytes(data[off:off + len(new)])
        if orig is not None and cur != orig:
            print('ERREUR 0x%08x : attendu %s, trouvé %s' % (addr, orig.hex(), cur.hex()))
            ok = False
    # le pad d'exception d'origine doit rester intact et hors des zones écrites
    lp = bytes.fromhex(ORIG[LANDING_PAD].replace(' ', ''))
    if bytes(data[LANDING_PAD - APP_BASE:LANDING_PAD - APP_BASE + len(lp)]) != lp:
        print('ERREUR : pad d\'exception 0x%08x inattendu' % LANDING_PAD)
        ok = False
    for addr, _o, new, _w in patches:
        if addr < LANDING_PAD + len(lp) and LANDING_PAD < addr + len(new):
            print('ERREUR : le patch 0x%08x recouvre le pad d\'exception' % addr)
            ok = False
    return ok


def show(patches):
    try:
        import capstone
        md = capstone.Cs(capstone.CS_ARCH_PPC, capstone.CS_MODE_32 | capstone.CS_MODE_BIG_ENDIAN)
    except ImportError:
        md = None
    for addr, orig, new, why in patches:
        print('-- 0x%08x (offset fichier 0x%07x) : %s' % (addr, addr - APP_BASE, why))
        if addr in (TEXT_ADDR, jt_addr(0x400), jt_addr(0x3fd), jt_addr(0x3fe)) or md is None:
            print('   avant %s\n   après %s' % (orig.hex() if orig else '(non vérifié : zone morte)', new.hex()))
            continue
        for i in range(0, len(new), 4):
            w = new[i:i + 4]
            ins = next(md.disasm(w, addr + i), None)
            print('   %08x  %s  %s' % (addr + i, w.hex(), (ins.mnemonic + ' ' + ins.op_str) if ins else '??'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('sortie', nargs='?', help='fichier .dec patché à écrire (jamais l\'original)')
    ap.add_argument('--source', default=SRC)
    ap.add_argument('--texte', default=DEFAULT_TEXT)
    ap.add_argument('--json', help='écrit aussi le patch au format patchlab / repack_smeg.py')
    ap.add_argument('--internet-au-relachement', action='store_true',
                    help='Internet court déclenché au relâchement (état 2) comme Réglages')
    ap.add_argument('--verifier', action='store_true', help='contrôle seulement')
    a = ap.parse_args()

    data = bytearray(open(a.source, 'rb').read())
    if len(data) != SRC_SIZE:
        raise SystemExit('ABANDON : %s fait %d o (attendu %d : flux 1 NAV 5.43.A.R2)'
                         % (a.source, len(data), SRC_SIZE))
    patches = build_patches(a.texte, a.internet_au_relachement)
    if not check(data, patches):
        raise SystemExit('ABANDON : octets d\'origine non conformes, rien n\'est écrit')
    show(patches)
    if a.verifier or not a.sortie:
        print('OK : octets d\'origine conformes (aucun fichier écrit)')
        return
    if os.path.abspath(a.sortie).lower() == os.path.abspath(a.source).lower():
        raise SystemExit('ABANDON : la sortie doit être différente de l\'original')
    for addr, _o, new, _w in patches:
        off = addr - APP_BASE
        data[off:off + len(new)] = new
    with open(a.sortie, 'wb') as fh:
        fh.write(data)
    print('écrit : %s' % a.sortie)
    if a.json:
        spec = {
            'name': 'Easter egg : appui long Internet -> « %s »' % a.texte,
            'description': 'Voir repack/easter_egg_plan.md. Touche façade 0x1b état 4 (0x400) -> KIM '
                           '-> touche 0x48 vers l\'appli Configuration -> popup 0x55f8 avec texte libre.',
            'firmware': 'SMEG 5.43.A.R2 — NAV f_BigQuick (flux 1) @ 0x01000000',
            'patches': [{'addr': '0x%08x' % addr,
                         'orig': (orig.hex() if orig else bytes(open(a.source, 'rb').read()
                                  [addr - APP_BASE:addr - APP_BASE + len(new)]).hex()),
                         'new': new.hex(), 'comment': why} for addr, orig, new, why in patches],
        }
        with open(a.json, 'w', encoding='utf-8') as fh:
            json.dump(spec, fh, ensure_ascii=False, indent=2)
        print('écrit : %s' % a.json)


if __name__ == '__main__':
    sys.exit(main())
