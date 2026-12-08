# -*- coding: utf-8 -*-
"""Crochet « bandeau » : recopie vers la fenêtre du mirror (8/62) les mises à jour d'affichage destinées
à la barre d'état (temp. ext. 22/4, heure 22/3, source audio 3/58, temp. clim 21/11-14).

C_GUI_WindowManager::SendMessageToGUI(this=r3, fenêtre=r4, appli=r5, C_HMI_ToVideoMessage& r6) @0205852c
(ordre vérifié en QEMU : l'heure 22/3 arrive avec r4=3, r5=22).
Message : tampon msg+0x10, longueur msg+0x0c, position de lecture msg+0x120 ;
mots 32 bits gros-boutistes [fenêtre][appli][action][instance]…
Si (appli, fenêtre, instance) est dans la table : mots remplacés provisoirement par 62 / 8 / instance du
bandeau, appel de l'original (trampoline, sans repasser par le crochet), mots remis, traitement normal.
Cache : le message transformé est gardé (tampon malloc, pointeur dans dr_test_api, variable jamais
référencée) ; tout message destiné à 8/62 (ouverture du mirror…) déclenche un rejeu des valeurs gardées
(au plus une fois par 50 tops d'horloge). Seule l'action 2 (texte) est gardée : la même instance reçoit
aussi l'action 0x18 (indicateur d'1 octet) qui écraserait le texte. Seule l'action 2 est même transmise au bandeau : EnableBlink(false) (0x18) reçu pendant que la
fenêtre est cachée laisse le champ invisible (heure vide, constaté en QEMU). Texte vide non gardé : la page Audio
efface la station de la barre (texte "") en masquant celle-ci.
Code logé dans C_BCM_NAV_HMI_test_operator @02d6cfbc (fonction de test, référencée seulement par une table).
Usage : py build_hook.py <THEME> -> hook_<THEME>.json (addr/orig/new, pour ecrit_ram.py et repack)."""
import json, os, struct, sys
import keystone

HERE = os.path.dirname(os.path.abspath(__file__))
THEME = sys.argv[1] if len(sys.argv) > 1 else 'ELLIPTIC'
BIN = os.path.join(HERE, '..', '..', 'SMEG_PLUS_UPG', 'NAV', 'AppBin', 'f_BigQuick.bin.dec')
B = open(BIN, 'rb').read()
rd = lambda a, n: B[a - 0x01000000:a - 0x01000000 + n]
SMG = 0x0205852c
CAVE = 0x02d6cfbc
inst = json.load(open(os.path.join(HERE, '..', 'gui', 'bandeau_%s.json' % THEME)))['instances']

src = {'temp_ext': [(22, 4)], 'heure': [(22, 3)], 'radio': [(3, 58)], 'temp_habitacle': [(21, w) for w in (11, 12, 13, 14)]}
table = []
for role, wins in src.items():
    for (a, w) in wins:
        for old, new in inst[role].items():
            table.append(((a << 16) | w, int(old), new))
# station radio : fenêtre 10/17, instance 2000, action 2 (« 87.50 MHz », sondé en QEMU) -> même champ que 3/58
table.append(((10 << 16) | 17, 2000, list(inst['radio'].values())[0]))
ASM = r"""
entree:
    stwu r1, -0x60(r1)
    mflr r0
    stw r0, 0x64(r1)
    stmw r24, 0x20(r1)
    mr r31, r3
    mr r30, r4
    mr r29, r5
    mr r28, r6
    lwz r27, 0x10(r28)
    cmpwi r27, 0
    beq sortie
    lwz r0, 0xc(r28)
    cmplwi r0, 16
    blt sortie
    lis r9, {VAR_HA:#x}
    lwz r26, {VAR_LO}(r9)
    cmpwi r26, 0
    bne pret
    li r3, {TAILLE}
    lis r12, {MALLOC_HI:#x}
    ori r12, r12, {MALLOC_LO:#x}
    mtctr r12
    bctrl
    mr. r26, r3
    beq sortie
    li r0, {TAILLE4}
    mtctr r0
    addi r9, r26, -4
    li r0, 0
raz:
    stwu r0, 4(r9)
    bdnz raz
    lis r9, {VAR_HA:#x}
    stw r26, {VAR_LO}(r9)
pret:
    slwi r25, r29, 16
    or r25, r25, r30
    lis r9, 8
    ori r9, r9, 62
    cmpw r25, r9
    beq rejeu
    lwz r24, 12(r27)
    lis r11, {TAB_HI:#x}
    ori r11, r11, {TAB_LO:#x}
    addi r10, r26, 64
boucle:
    lwz r9, 0(r11)
    cmpwi r9, 0
    beq sortie
    cmpw r9, r25
    bne suivant
    lwz r9, 4(r11)
    cmpw r9, r24
    bne suivant
    lwz r0, 8(r27)
    cmpwi r0, 2
    bne sortie
    lwz r9, 8(r11)
    lwz r8, 0(r27)
    stw r8, 0x48(r1)
    lwz r8, 4(r27)
    stw r8, 0x4c(r1)
    li r0, 62
    stw r0, 0(r27)
    li r0, 8
    stw r0, 4(r27)
    stw r9, 12(r27)
    lwz r0, 16(r27)
    cmpwi r0, 0
    beq pas_cache
    lwz r8, 0xc(r28)
    cmplwi r8, {SLOT_MAX}
    bgt pas_cache
    stw r8, 0(r10)
    lwz r0, 0x120(r28)
    stw r0, 4(r10)
    addi r8, r8, 3
    srwi r8, r8, 2
    mtctr r8
    addi r9, r27, -4
    addi r7, r10, 4
copie:
    lwzu r0, 4(r9)
    stwu r0, 4(r7)
    bdnz copie
pas_cache:
    lwz r0, 0x120(r28)
    stw r0, 0x50(r1)
    mr r3, r31
    li r4, 62
    li r5, 8
    mr r6, r28
    bl orig
    lwz r0, 0x50(r1)
    stw r0, 0x120(r28)
    lwz r0, 0x48(r1)
    stw r0, 0(r27)
    lwz r0, 0x4c(r1)
    stw r0, 4(r27)
    stw r24, 12(r27)
    b sortie
suivant:
    addi r11, r11, 12
    addi r10, r10, 256
    b boucle
rejeu:
    mr r3, r31
    mr r4, r30
    mr r5, r29
    mr r6, r28
    bl orig
    lis r12, {TICK_HI:#x}
    ori r12, r12, {TICK_LO:#x}
    mtctr r12
    bctrl
    lwz r9, 0(r26)
    subf r0, r9, r3
    cmplwi r0, 50
    blt fin_directe
    stw r3, 0(r26)
    lwz r0, 0x10(r28)
    stw r0, 0x48(r1)
    lwz r0, 0xc(r28)
    stw r0, 0x4c(r1)
    lwz r0, 0x120(r28)
    stw r0, 0x50(r1)
    addi r25, r26, 64
    li r24, {NENT}
rboucle:
    lwz r0, 0(r25)
    cmpwi r0, 0
    beq rsuivant
    stw r0, 0xc(r28)
    addi r0, r25, 8
    stw r0, 0x10(r28)
    lwz r0, 4(r25)
    stw r0, 0x120(r28)
    mr r3, r31
    li r4, 62
    li r5, 8
    mr r6, r28
    bl orig
rsuivant:
    addi r25, r25, 256
    addic. r24, r24, -1
    bne rboucle
    lwz r0, 0x48(r1)
    stw r0, 0x10(r28)
    lwz r0, 0x4c(r1)
    stw r0, 0xc(r28)
    lwz r0, 0x50(r1)
    stw r0, 0x120(r28)
fin_directe:
    lmw r24, 0x20(r1)
    lwz r0, 0x64(r1)
    mtlr r0
    addi r1, r1, 0x60
    blr
sortie:
    mr r3, r31
    mr r4, r30
    mr r5, r29
    mr r6, r28
    lmw r24, 0x20(r1)
    lwz r0, 0x64(r1)
    mtlr r0
    addi r1, r1, 0x60
orig:
    stwu r1, -0x40(r1)
    .long 0xdead0000
"""

VAR = 0x036deea8            # dr_test_api : jamais référencée par le code NAV (balayage lis/addi + pointeurs)
MALLOC, TICKGET = 0x00272f34, 0x0058c248
MALLOC_HI, MALLOC_LO, TICK_HI, TICK_LO = MALLOC >> 16, MALLOC & 0xffff, TICKGET >> 16, TICKGET & 0xffff
TAB = CAVE + 0x400
TAB_HI, TAB_LO = TAB >> 16, TAB & 0xffff
NENT = len(table); SLOT_MAX = 248
TAILLE = 64 + 256 * NENT; TAILLE4 = TAILLE // 4
VAR_HA = (VAR + 0x8000) >> 16; VAR_LO = VAR - (VAR_HA << 16)
assert TAILLE < 0x8000
asm = ASM.format(**globals())
import re
asm = re.sub(r'\br(\d{1,2})\b', r'\1', asm)
ks = keystone.Ks(keystone.KS_ARCH_PPC, keystone.KS_MODE_PPC32 | keystone.KS_MODE_BIG_ENDIAN)
code, _ = ks.asm(asm, CAVE)
code = bytearray(code)
def br(src, dst, lk):   # keystone encode mal les sauts longs : calculés ici
    d = dst - src
    assert -(1 << 25) <= d < (1 << 25)
    return struct.pack('>I', 0x48000000 | (d & 0x3fffffc) | lk)
CIBLES = {0xdead0000: (SMG + 4, 0)}
for o in range(0, len(code), 4):
    w = struct.unpack('>I', code[o:o + 4])[0]
    if w in CIBLES: code[o:o + 4] = br(CAVE + o, *CIBLES[w])
code = bytes(code)
assert len(code) <= TAB - CAVE, len(code)
tab = b''.join(struct.pack('>3I', *t) for t in table) + b'\0' * 12
assert TAB - CAVE + len(tab) <= 5352
hook = br(SMG, CAVE, 0)

# ---- 2e crochet : touches du bandeau -> écran clim ----
# C_GUI_Manager::SendTouchMessageToEH(this, r4=fenêtre, r5=appli, r6=type 2/3/5, r7=instance, r8=QVariant&) @020420dc
# (sondé en QEMU : appui sur « + » du bandeau = (62, 8, 2/3/5, 7000)). Écrans clim 0..5 -> même gestionnaire
# C_HMI_CLIMATE_F1_Z0::HandleTouchEvent ; écran 21/0 : 1500/500 = temp. gauche haut/bas (cmd 1/2),
# 5500/5000 = ventilation +/- (cmd 5/6), 6500 = AUTO (cmd 0xf).
TOUCH = 0x020420dc
CAVE2 = CAVE + 0x300
TTAB = CAVE + 0x380
TTAB_HI, TTAB_LO = TTAB >> 16, TTAB & 0xffff
assert len(code) <= CAVE2 - CAVE, len(code)
tt = [(inst['temp_plus'] and list(inst['temp_plus'].values())[0], 1500),
      (list(inst['temp_moins'].values())[0], 500),
      (list(inst['auto'].values())[0], 6500),
      (7400, 5000), (7500, 5500)]
ASM2 = r"""
    cmpwi r4, 62
    bne t_fin
    cmpwi r5, 8
    bne t_fin
    lis r11, {TTAB_HI:#x}
    ori r11, r11, {TTAB_LO:#x}
t_boucle:
    lwz r12, 0(r11)
    cmpwi r12, 0
    beq t_fin
    cmpw r12, r7
    bne t_suiv
    lwz r7, 4(r11)
    li r4, 0
    li r5, 21
    b t_fin
t_suiv:
    addi r11, r11, 8
    b t_boucle
t_fin:
    stwu r1, -0x1d0(r1)
    .long 0xdead0000
"""
a2 = re.sub(r'\br(\d{1,2})\b', r'\1', ASM2.format(**globals()))
code2, _ = ks.asm(a2, CAVE2)
code2 = bytearray(code2)
for o in range(0, len(code2), 4):
    if struct.unpack('>I', code2[o:o + 4])[0] == 0xdead0000: code2[o:o + 4] = br(CAVE2 + o, TOUCH + 4, 0)
code2 = bytes(code2)
assert CAVE2 + len(code2) <= TTAB
assert rd(TOUCH, 4) == bytes.fromhex('9421fe30')
ttab = b''.join(struct.pack('>2I', *t) for t in tt) + b'\0' * 8
hook2 = br(TOUCH, CAVE2, 0)
P = [{'addr': '%08x' % CAVE, 'orig': rd(CAVE, len(code)).hex(), 'new': code.hex(), 'note': 'crochet bandeau (code)'},
     {'addr': '%08x' % TAB, 'orig': rd(TAB, len(tab)).hex(), 'new': tab.hex(), 'note': 'table (appli<<16|fen, instance, instance bandeau)'},
     # le branchement en DERNIER (le code doit être en place avant)
     {'addr': '%08x' % CAVE2, 'orig': rd(CAVE2, len(code2)).hex(), 'new': code2.hex(), 'note': 'crochet touches bandeau (code)'},
     {'addr': '%08x' % TTAB, 'orig': rd(TTAB, len(ttab)).hex(), 'new': ttab.hex(), 'note': 'table touches (instance bandeau, instance écran clim 21/0)'},
     {'addr': '%08x' % SMG, 'orig': rd(SMG, 4).hex(), 'new': hook.hex(), 'note': 'SendMessageToGUI -> crochet bandeau'},
     {'addr': '%08x' % TOUCH, 'orig': rd(TOUCH, 4).hex(), 'new': hook2.hex(), 'note': 'SendTouchMessageToEH -> crochet touches'}]
out = os.path.join(HERE, 'hook_%s.json' % THEME)
json.dump(P, open(out, 'w'), indent=1)
print(out, len(code), 'o de code,', NENT, 'correspondances, cache', TAILLE, 'o')
if '-d' in sys.argv:
    from capstone import Cs, CS_ARCH_PPC, CS_MODE_32, CS_MODE_BIG_ENDIAN
    md = Cs(CS_ARCH_PPC, CS_MODE_32 | CS_MODE_BIG_ENDIAN)
    for c, a in ((code, CAVE), (code2, CAVE2)):
        for i in md.disasm(c, a):
            print(hex(i.address), i.mnemonic, i.op_str)
