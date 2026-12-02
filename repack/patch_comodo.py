#!/usr/bin/env py
# -*- coding: utf-8 -*-
"""Bouton d'ordinateur de bord (bout de manette du comodo) -> page principale SUIVANTE.

    py -I repack\\patch_comodo.py SORTIE.dec                    # image inflatée patchée (flux 1)
    py -I repack\\patch_comodo.py SORTIE.dec --json SORTIE.json  # + patch au format patchlab
    py -I repack\\patch_comodo.py SORTIE.dec --sans-raz          # + appui long : plus de remise à zéro
    py -I repack\\patch_comodo.py --verifier                    # contrôle seul, rien n'est écrit
    py -I repack\\patch_comodo.py --emuler                      # contrôle + émulation unicorn (origine/patché)

Entrée : C:\\SMEG\\SMEG_PLUS_UPG\\NAV\\AppBin\\f_BigQuick.bin.dec = flux 1 inflaté de f_BigQuick.bin,
chargé à 0x01000000 (offset fichier = adresse - 0x01000000). L'original n'est jamais modifié ; SORTIE
doit être différente de l'entrée. Le JSON (addr/orig/new) se fusionne avec bt_latence_*.json et
easter_egg.json (aucune adresse commune) puis passe dans repack_smeg.py / slim_c4.py.

Chaîne d'origine (preuves dans repack\\comodo_plan.md) :
  micro de façade : touche 0x30, état 2 (relâchement court)
  -> C_KEYBOARD::UpdateKeyCommand : base 0x1b9 (C_KEYBOARD_FMUX, this+0xc4) + 1 = 0x1ba
  -> C_BCM_KIM::HandleKbdEvent_NotDiag_NotEC_6 : SendKeyEventNoAutoRepeat(0x64cf, 'I'=0x49, 0x2000000)
     (0x64cf = destination n°5, enregistrée par C_HMI_DRIVE_APP_BASE)
  -> C_HMI_DRIVE_APP_BASE::HandleKeyboardMessage -> C_HMI_DRIVE_POPUP::HandleKeyboardMessage
     (touche 0x2000049) -> C_HMI_DRIVE_APP_BASE::SwitchTrip @0x024f9fd4
  -> C_HMI_DRIVE_TripManagement::SwitchTrip -> popup 0x4e27 / 0x4e28 / 0x4e29 (instantané / trajet 1 / 2).

Patch : le corps de C_HMI_DRIVE_APP_BASE::SwitchTrip (appelée UNIQUEMENT par ce chemin) devient
      GetDesktopClientPointer() -> C_BCM_HMI_DESKTOP_SERVICE_CLIENT::RequestNextApplication()
  = méthode existante (jamais appelée par l'IHM d'origine) du bureau : C_BCM_DesktopServicesCarrousel::
  RequestNextApplication passe à la position suivante du carrousel (1..8, en sautant les positions
  sans appli présente et visible) puis ChangeApplication + barre d'état, comme une touche de façade.
  Prologue et épilogue d'origine gardés (le FDE .eh_frame @0x03464734, pc_range 0x50, reste exact).
  Option --sans-raz : l'appui long (0x2000049 -> 0x4000049, ResetTrip) ne fait plus rien.
"""
import argparse
import json
import os
import struct
import sys

APP_BASE = 0x01000000
SRC = r'C:\SMEG\SMEG_PLUS_UPG\NAV\AppBin\f_BigQuick.bin.dec'
SRC_SIZE = 39863376

# ---------------------------------------------------------------- adresses (NAV 5.43.A.R2)
SWITCH_TRIP = 0x024f9fd4      # C_HMI_DRIVE_APP_BASE::SwitchTrip() (0x50 o)
HOOK = 0x024f9fe8             # 1re instruction après le prologue (mr r31,r1)
EPILOGUE = 0x024fa00c         # épilogue d'origine de SwitchTrip (lwz r11,0(r1) ... blr)
GET_DESKTOP = 0x024fd944      # C_HMI_DRIVE_APP_BASE::GetDesktopClientPointer() const (n'utilise pas this)
REQ_NEXT = 0x026053e0         # C_BCM_HMI_DESKTOP_SERVICE_CLIENT::RequestNextApplication()
TM_SWITCH = 0x0253e5e8        # C_HMI_DRIVE_TripManagement::SwitchTrip() (ancien effet)
POPUP_KBD = 0x02521c94        # C_HMI_DRIVE_POPUP::HandleKeyboardMessage(C_HMI_BaseMessage&)
RAZ_CALL = 0x02521dc8         # bctrl -> C_HMI_DRIVE_APP_BASE::ResetTrip (touche 0x4000049)
RESET_TRIP = 0x024f9f84       # C_HMI_DRIVE_APP_BASE::ResetTrip()
GET_VKEY = 0x027008c8         # C_HMI_KeyboardMessage::GetVKeyReleasedData(ulong&,ulong&,ulong&)
LOG_MSG = 0x02742558          # Log_msg
GET_CLIENT = 0x025fc324       # C_DBUS_Client_Factory::GetClient(int,int)
FDE_PTR = 0x03464734          # pc_begin du FDE .eh_frame de SwitchTrip

ORIG = {
    SWITCH_TRIP: ('9421ffe0 7c0802a6 90010024 93e1001c 7c3f0b78 907f0008 813f0008 3d290005'
                  ' 38090edc 7c030378 3d200254 3929e5e8 7d2903a6 4e800421 81610000 800b0004'
                  ' 7c0803a6 83ebfffc 7d615b78 4e800020'),
    RAZ_CALL: '4e800421',
    FDE_PTR: '024f9fd4 00000050',
}

NOP = 0x60000000


def b(src, dst, link=False):
    disp = dst - src
    assert -0x2000000 <= disp < 0x2000000 and disp % 4 == 0, 'branche hors portée'
    return (18 << 26) | (disp & 0x03fffffc) | (1 if link else 0)


def beq_cr7(src, dst):
    disp = dst - src
    assert -0x8000 <= disp < 0x8000 and disp % 4 == 0
    return (16 << 26) | (12 << 21) | (30 << 16) | (disp & 0xfffc)   # BO=12 (si vrai), BI=cr7.eq


CMPWI_CR7_R3_0 = 0x2f830000


def words(ws):
    return b''.join(struct.pack('>I', w & 0xffffffff) for w in ws)


def build_stub():
    """0x024f9fe8..0x024fa00b (9 mots) ; l'épilogue d'origine en 0x024fa00c est réutilisé."""
    a = HOOK
    out = [b(a, GET_DESKTOP, link=True),           # r3 = client bureau (DBus 0x14/600)
           CMPWI_CR7_R3_0,
           beq_cr7(a + 8, EPILOGUE),               # pas de client : ne rien faire
           b(a + 12, REQ_NEXT, link=True),         # RequestNextApplication(client)
           b(a + 16, EPILOGUE)]                    # -> épilogue d'origine (blr)
    out += [NOP] * ((EPILOGUE - a) // 4 - len(out))
    assert a + 4 * len(out) == EPILOGUE
    return words(out)


def build_patches(sans_raz):
    o = bytes.fromhex(ORIG[SWITCH_TRIP].replace(' ', ''))
    p = [(HOOK, o[HOOK - SWITCH_TRIP:EPILOGUE - SWITCH_TRIP], build_stub(),
          'C_HMI_DRIVE_APP_BASE::SwitchTrip : TripManagement::SwitchTrip -> '
          'RequestNextApplication(GetDesktopClientPointer()) (page principale suivante)')]
    if sans_raz:
        p.append((RAZ_CALL, bytes.fromhex(ORIG[RAZ_CALL]), words([NOP]),
                  'C_HMI_DRIVE_POPUP::HandleKeyboardMessage : appui long (0x4000049) -> plus de ResetTrip'))
    return p


def check(data, patches):
    ok = True
    for addr, hexs in ORIG.items():
        exp = bytes.fromhex(hexs.replace(' ', ''))
        cur = bytes(data[addr - APP_BASE:addr - APP_BASE + len(exp)])
        if cur != exp:
            print('ERREUR 0x%08x : attendu %s, trouvé %s' % (addr, exp.hex(), cur.hex()))
            ok = False
    for addr, orig, new, _w in patches:
        cur = bytes(data[addr - APP_BASE:addr - APP_BASE + len(new)])
        if cur != orig or len(orig) != len(new):
            print('ERREUR 0x%08x : octets d\'origine non conformes' % addr)
            ok = False
    # zones des autres patches (BT, easter egg) : aucune intersection
    others = [(0x02497a78, 0x02497c00), (0x02f47b50, 0x02f47b60), (0x0249f2d4, 0x0249f2d8),
              (0x01826638, 0x0182663c), (0x0182664c, 0x01826650)]
    for addr, _o, new, _w in patches:
        for lo, hi in others:
            if addr < hi and lo < addr + len(new):
                print('ERREUR : 0x%08x recouvre une zone déjà patchée (0x%08x..0x%08x)' % (addr, lo, hi))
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
        print('   avant %s\n   après %s' % (orig.hex(), new.hex()))
        if md:
            for i in range(0, len(new), 4):
                ins = next(md.disasm(new[i:i + 4], addr + i), None)
                print('   %08x  %s  %s' % (addr + i, new[i:i + 4].hex(),
                                          (ins.mnemonic + ' ' + ins.op_str) if ins else '??'))


# ---------------------------------------------------------------- émulation hors ligne (unicorn)
def emulate(data, label):
    """Appelle C_HMI_DRIVE_POPUP::HandleKeyboardMessage avec plusieurs touches ; renvoie le journal."""
    from unicorn import Uc, UC_ARCH_PPC, UC_MODE_PPC32, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
    from unicorn.ppc_const import (UC_PPC_REG_PC, UC_PPC_REG_LR, UC_PPC_REG_1, UC_PPC_REG_3,
                                   UC_PPC_REG_4, UC_PPC_REG_6, UC_PPC_REG_31)
    SENTINEL, STACK, OBJ = 0x30000000, 0x10000000, 0x20000000
    POPUP, APP, MSG, CLIENT = OBJ, OBJ + 0x1000, OBJ + 0x2000, OBJ + 0x3000
    results = []
    for key, client in ((0x2000049, CLIENT), (0x2000049, 0), (0x4000049, CLIENT), (0x41, CLIENT)):
        mu = Uc(UC_ARCH_PPC, UC_MODE_PPC32 | UC_MODE_BIG_ENDIAN)
        mu.mem_map(APP_BASE, 0x2800000)
        mu.mem_write(APP_BASE, bytes(data))
        for base in (STACK - 0x10000, OBJ, SENTINEL):
            mu.mem_map(base, 0x10000)
        mu.mem_write(POPUP + 0x9c, struct.pack('>I', APP))   # C_HMI_DRIVE_POPUP::m_app (this+0x9c)
        log = []
        stubs = {GET_VKEY: 'GetVKeyReleasedData', LOG_MSG: 'Log_msg', GET_CLIENT: 'GetClient',
                 REQ_NEXT: 'RequestNextApplication', TM_SWITCH: 'TripManagement::SwitchTrip',
                 RESET_TRIP: 'ResetTrip'}

        def hook(uc, addr, size, _u):
            if addr == SENTINEL:
                uc.emu_stop()
                return
            name = stubs.get(addr)
            if not name:
                return
            r3 = uc.reg_read(UC_PPC_REG_3)
            ret = 0
            if name == 'GetVKeyReleasedData':
                uc.mem_write(uc.reg_read(UC_PPC_REG_6), struct.pack('>I', key))
                ret = 1
            elif name == 'GetClient':
                log.append('GetClient(0x%x,%d)' % (r3, uc.reg_read(UC_PPC_REG_4)))
                ret = client
            elif name != 'Log_msg':
                log.append('%s(r3=0x%x)' % (name, r3))
            uc.reg_write(UC_PPC_REG_3, ret)
            uc.reg_write(UC_PPC_REG_PC, uc.reg_read(UC_PPC_REG_LR))

        mu.hook_add(UC_HOOK_CODE, hook)
        sp = STACK - 0x100
        mu.reg_write(UC_PPC_REG_1, sp)
        mu.reg_write(UC_PPC_REG_31, 0x31313131)
        mu.reg_write(UC_PPC_REG_3, POPUP)
        mu.reg_write(UC_PPC_REG_4, MSG)
        mu.reg_write(UC_PPC_REG_LR, SENTINEL)
        mu.emu_start(POPUP_KBD, SENTINEL, count=5000)
        pc = mu.reg_read(UC_PPC_REG_PC)
        okframe = (mu.reg_read(UC_PPC_REG_1) == sp and mu.reg_read(UC_PPC_REG_31) == 0x31313131
                   and pc == SENTINEL)
        results.append((key, client, log, okframe))
        print('[%s] touche 0x%07x client=%s : %s ; retour/pile/r31 %s'
              % (label, key, 'oui' if client else 'NULL', ', '.join(log) or '(aucun appel)',
                 'OK' if okframe else 'ERREUR pc=0x%x' % pc))
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('sortie', nargs='?', help='fichier .dec patché à écrire (jamais l\'original)')
    ap.add_argument('--source', default=SRC)
    ap.add_argument('--json', help='écrit aussi le patch au format patchlab / repack_smeg.py')
    ap.add_argument('--sans-raz', action='store_true',
                    help='appui long sur le bouton : supprime la remise à zéro du trajet')
    ap.add_argument('--verifier', action='store_true', help='contrôle seulement')
    ap.add_argument('--emuler', action='store_true', help='contrôle + émulation unicorn origine/patché')
    a = ap.parse_args()

    data = bytearray(open(a.source, 'rb').read())
    if len(data) != SRC_SIZE:
        raise SystemExit('ABANDON : %s fait %d o (attendu %d : flux 1 NAV 5.43.A.R2)'
                         % (a.source, len(data), SRC_SIZE))
    patches = build_patches(a.sans_raz)
    if not check(data, patches):
        raise SystemExit('ABANDON : octets d\'origine non conformes, rien n\'est écrit')
    show(patches)
    patched = bytearray(data)
    for addr, _o, new, _w in patches:
        patched[addr - APP_BASE:addr - APP_BASE + len(new)] = new
    if a.emuler:
        r0 = emulate(data, 'origine')
        r1 = emulate(patched, 'patché ')
        app = 0x20001000
        good = all(x[3] for x in r0 + r1)
        # origine : touche courte -> TripManagement::SwitchTrip(app+0x50edc) ; longue -> ResetTrip(app)
        good &= r0[0][2] == ['TripManagement::SwitchTrip(r3=0x%x)' % (app + 0x50edc)]
        good &= r0[2][2] == ['ResetTrip(r3=0x%x)' % app]
        # patché : touche courte -> GetClient(0x14,600) puis RequestNextApplication(client)
        good &= r1[0][2] == ['GetClient(0x14,600)', 'RequestNextApplication(r3=0x20003000)']
        good &= r1[1][2] == ['GetClient(0x14,600)']          # client NULL : rien d'autre
        good &= r1[2][2] == ([] if a.sans_raz else ['ResetTrip(r3=0x%x)' % app])
        good &= r0[3][2] == [] and r1[3][2] == []            # autre touche : aucun appel
        print('ÉMULATION : %s' % ('OK' if good else 'ÉCHEC'))
        if not good:
            raise SystemExit(1)
    if a.verifier or not a.sortie:
        print('OK : octets d\'origine conformes (aucun fichier écrit)')
        return
    if os.path.abspath(a.sortie).lower() == os.path.abspath(a.source).lower():
        raise SystemExit('ABANDON : la sortie doit être différente de l\'original')
    with open(a.sortie, 'wb') as fh:
        fh.write(patched)
    print('écrit : %s' % a.sortie)
    if a.json:
        spec = {
            'name': 'Comodo : bouton ordinateur de bord -> page principale suivante',
            'description': 'Voir repack/comodo_plan.md. Touche 0x30 état 2 (0x1ba) -> KIM -> \'I\' 0x2000049 '
                           'vers l\'appli Drive -> C_HMI_DRIVE_APP_BASE::SwitchTrip remplacée par '
                           'C_BCM_HMI_DESKTOP_SERVICE_CLIENT::RequestNextApplication (carrousel du bureau).',
            'firmware': 'SMEG 5.43.A.R2 — NAV f_BigQuick (flux 1) @ 0x01000000',
            'patches': [{'addr': '0x%08x' % addr, 'orig': orig.hex(), 'new': new.hex(), 'comment': why}
                        for addr, orig, new, why in patches],
        }
        with open(a.json, 'w', encoding='utf-8') as fh:
            json.dump(spec, fh, ensure_ascii=False, indent=2)
        print('écrit : %s' % a.json)


if __name__ == '__main__':
    sys.exit(main())
