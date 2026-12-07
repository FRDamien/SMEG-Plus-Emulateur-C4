"""Patch flux 1 « ST » (essai voiture du 07/12 midi : écran noir du mirror en arrivant à un stop et en
repartant). Cause (QEMU, emu/wsl/stop_pile.py) : C_HMI_INT_APP_BASE::HandleDBusMessage, cas 0xaf3
(état de conduite changé), écran 0x3e -> C_HMI_INT_APP_BASE::RefreshCurrentMenuScreen @04c95a3c
(appel en 0x04cb17e0) -> C_HMI_MENU_MGR::RefreshCurrentMenuScreen @026d4a38 -> SetScreenProperties
de l'écran notice -> la page du mirror est rechargée (2 fois), écran noir jusqu'à la 1re image.
Correctif : à l'entrée de C_HMI_MENU_MGR::RefreshCurrentMenuScreen, si l'appelant est
INT_APP_BASE::RefreshCurrentMenuScreen (LR 0x04c95ad4), lui-même appelé depuis le cas 0xaf3 écran
0x3e (adresse de retour 0x04cb17e4 sauvée en 0x34(r1)) et si MIRR est posé : retour immédiat.
Cave feuille (r11, r12, cr7) dans do_test_Rosace_update (mort) 0x02889c48..0x02889c94.
Usage : py patch_stop_reload.py  -> affiche les deux entrées JSON."""
import re, json, keystone
B = 0x01000000
d = open(r'C:/SMEG/SMEG_PLUS_UPG/NAV/AppBin/f_BigQuick.bin.dec', 'rb').read()
CAVE = 0x02889c48; HOOK = 0x026d4a38
src = f'''
 mflr r12
 lis r11, 0x04c9
 ori r11, r11, 0x5ad4
 cmpw cr7, r12, r11
 bne cr7, ORIG
 lwz r12, 0x34(r1)
 lis r11, 0x04cb
 ori r11, r11, 0x17e4
 cmpw cr7, r12, r11
 bne cr7, ORIG
 lis r11, 0x0378
 lwz r12, -0x2900(r11)
 lis r11, 0x4d49
 ori r11, r11, 0x5252
 cmpw cr7, r12, r11
 bne cr7, ORIG
 blr
ORIG:
 stwu r1, -0x30(r1)
 b {HOOK + 4:#x}
'''
ks = keystone.Ks(keystone.KS_ARCH_PPC, keystone.KS_MODE_PPC32 | keystone.KS_MODE_BIG_ENDIAN)
dereg = lambda s: re.sub(r'(?<!\w)(?:r|f|cr)(\d+)', lambda m: m.group(1), s)
code = bytes(ks.asm(dereg(src), CAVE)[0])
hook = bytes(ks.asm(f'b {CAVE:#x}', HOOK)[0])
assert d[HOOK - B:HOOK - B + 4].hex() == '9421ffd0'
assert CAVE + len(code) <= 0x02889ca0
out = [
    {'addr': '%08x' % CAVE, 'orig': d[CAVE - B:CAVE - B + len(code)].hex(), 'new': code.hex(),
     'comment': "ST (do_test_Rosace_update, zone libre) : MENU_MGR::RefreshCurrentMenuScreen appelé par le cas 0xaf3 "
                "(état de conduite) écran 0x3e avec MIRR -> retour sans rafraîchir (plus de rechargement du mirror aux arrêts)"},
    {'addr': '%08x' % HOOK, 'orig': d[HOOK - B:HOOK - B + 4].hex(), 'new': hook.hex(),
     'comment': 'ST : C_HMI_MENU_MGR::RefreshCurrentMenuScreen, 1re instruction -> b ST'}]
print(json.dumps(out, indent=1, ensure_ascii=False))
