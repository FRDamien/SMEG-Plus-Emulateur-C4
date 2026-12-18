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
THEME = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else 'ELLIPTIC'
# --minuteur[=ms] : minuteur Qt dans la tâche de l'IHM (voir plus bas, « 3e crochet »)
MIN = [a for a in sys.argv if a.startswith('--minuteur')]
PERIODE = int(MIN[0].split('=')[1]) if MIN and '=' in MIN[0] else 100
# --copie (avec --minuteur) : tâche native tSmegCp (voir « 4e partie ») qui alimente l'emplacement libre
COPIE = MIN and '--copie' in sys.argv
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
# logo de la station (18/12) : écrans radio FM/AM/DAB 10/9, 10/10, 10/11, instance 1500, action 0x11 (image du thème,
# 1504 = logo générique sans RDS, accepté pour le seul widget logo) ou 0x13 (chemin du PNG,
# « …/logo/Large/… » 280 px) -> widget logo du bandeau ; le chemin est réécrit en « …/logo/Small/… » (48 px, même
# longueur) le temps de l'envoi vers 8/62 (et dans le cache), puis remis tel quel pour l'écran radio (LOGO_AVANT/APRES).
if 'logo' in inst:
    for w in (9, 10, 11):
        table.append(((10 << 16) | w, 1500, list(inst['logo'].values())[0]))
# EMPLACEMENT LIBRE (dernier du cache, jamais rempli par le crochet : clé 0xffffffff impossible) : un message
# déposé là par le shell (telnet) est rejoué vers 8/62 comme les autres -> essai « voie GPU A » : action 0x13/0x27
# (fond = fichier .pvr/.raw) vers le widget vidéo 7900. Adresse : *dr_test_api + 64 + 256*(NENT-1).
# flèches ◀ ▶ du bandeau (18/12) : PNG du paquet (/SYSTEM/Data_base/smeg/), affichés par chemin (action 0x13) dans
# les widgets image 7260 / 7060 ; aucun message de l'IHM ne les vise : leurs emplacements de cache sont PRÉCHARGÉS à
# l'allocation du cache (INIT_CACHE) et rejoués à chaque ouverture du mirror. Clés 0xfffe000x jamais émises.
FLECHES = [(7260, '/SYSTEM/Data_base/smeg/fleche_g.png'), (7060, '/SYSTEM/Data_base/smeg/fleche_d.png')]
for k, (fi, _) in enumerate(FLECHES):
    table.append((0xfffe0001 + k, 0, fi))
table.append((0xffffffff, 0, 0))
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
    .long 0xdead0005
    lis r9, {VAR_HA:#x}
    stw r26, {VAR_LO}(r9)
pret:
{APPEL_MIN}
    slwi r25, r29, 16
    or r25, r25, r30
    lis r9, 8
    ori r9, r9, 62
    cmpw r25, r9
    beq rejeu
    lwz r0, 60(r26)
    cmpwi r0, 0
    beq normal
    li r0, 0
    stw r0, 60(r26)
    lwz r0, {SLOT_LIBRE}(r26)
    cmpwi r0, 0
    beq normal
    lwz r9, 0x10(r28)
    stw r9, 0x48(r1)
    lwz r9, 0xc(r28)
    stw r9, 0x4c(r1)
    lwz r9, 0x120(r28)
    stw r9, 0x50(r1)
    stw r0, 0xc(r28)
    addi r9, r26, {SLOT_LIBRE8}
    stw r9, 0x10(r28)
    lwz r9, {SLOT_LIBRE4}(r26)
    stw r9, 0x120(r28)
    mr r3, r31
    li r4, 62
    li r5, 8
    mr r6, r28
    bl orig
    lwz r9, 0x48(r1)
    stw r9, 0x10(r28)
    lwz r9, 0x4c(r1)
    stw r9, 0xc(r28)
    lwz r9, 0x50(r1)
    stw r9, 0x120(r28)
normal:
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
    .long 0xdead0002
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
    .long 0xdead0004
    nop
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
    .long 0xdead0003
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
# DRAPEAU « image à envoyer » (P+60) : mis à 1 par le shell après dépôt d'un message dans l'emplacement libre ;
# au prochain appel de SendMessageToGUI (n'importe quelle fenêtre : heure, radio…), le crochet le remet à 0 et
# rejoue l'emplacement libre vers 8/62, PUIS traite le message normalement -> l'image change mirror OUVERT.
SLOT_LIBRE = 64 + 256 * (NENT - 1); SLOT_LIBRE4 = SLOT_LIBRE + 4; SLOT_LIBRE8 = SLOT_LIBRE + 8
TAILLE = 64 + 256 * NENT; TAILLE4 = TAILLE // 4
VAR_HA = (VAR + 0x8000) >> 16; VAR_LO = VAR - (VAR_HA << 16)
assert TAILLE < 0x8000
APPEL_MIN = '    .long 0xdead0001' if MIN else ''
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
CAVE3 = (TAB + 12 * (NENT + 1) + 15) & ~15          # après la table (calculée plus bas, même taille)
# sous-programmes du logo (18/12), dans la zone libre après le sous-programme clim (CAVE+0xe04..+0xea0)
LOGO_AVANT = CAVE + 0xec0
ASM_LOGO = r"""
logo_avant:
    li r12, 0
    stw r12, 0x54(r1)
    lwz r0, 8(r27)
    cmpwi r0, 2
    beqlr
    cmpwi r0, 0x11
    bne l0a
    lwz r12, 8(r11)
    cmpwi r12, {LOGO_INST}
    blr
l0a:
    cmpwi r0, 0x0a
    bne l13
    lwz r12, 8(r11)
    cmpwi r12, {FLOCON_INST}
    blr
l13:
    cmpwi r0, 0x13
    bnelr
    lwz r8, 16(r27)
    addi r7, r27, 20
    add r8, r7, r8
    addi r8, r8, -10
lb:
    cmplw r7, r8
    bgt lfin
    lhz r12, 0(r7)
    cmpwi r12, 0x4c
    bne ls
    lhz r12, 2(r7)
    cmpwi r12, 0x61
    bne ls
    lhz r12, 4(r7)
    cmpwi r12, 0x72
    bne ls
    lhz r12, 6(r7)
    cmpwi r12, 0x67
    bne ls
    lhz r12, 8(r7)
    cmpwi r12, 0x65
    bne ls
    stw r7, 0x54(r1)
    li r12, 0x53
    sth r12, 0(r7)
    li r12, 0x6d
    sth r12, 2(r7)
    li r12, 0x61
    sth r12, 4(r7)
    li r12, 0x6c
    sth r12, 6(r7)
    sth r12, 8(r7)
    b lfin
ls:
    addi r7, r7, 2
    b lb
lfin:
    cmpw r0, r0
    blr
logo_apres:
    lwz r7, 0x54(r1)
    cmpwi r7, 0
    beqlr
    li r12, 0x4c
    sth r12, 0(r7)
    li r12, 0x61
    sth r12, 2(r7)
    li r12, 0x72
    sth r12, 4(r7)
    li r12, 0x67
    sth r12, 6(r7)
    li r12, 0x65
    sth r12, 8(r7)
    blr
cache_test:
    lwz r0, 16(r27)
    cmpwi r0, 0
    bnelr
    lwz r0, 8(r27)
    cmpwi r0, 2
    blr
init_cache:
    li r0, {TAILLE4}
    mtctr r0
    addi r9, r26, -4
    li r0, 0
ic_raz:
    stwu r0, 4(r9)
    bdnz ic_raz
    lis r11, {PRE_HI:#x}
    ori r11, r11, {PRE_LO:#x}
ic_bloc:
    lwz r10, 0(r11)
    cmpwi r10, 0
    beqlr
    lwz r0, 4(r11)
    mtctr r0
    add r10, r26, r10
    addi r10, r10, -4
    addi r11, r11, 4
ic_mot:
    lwzu r0, 4(r11)
    stwu r0, 4(r10)
    bdnz ic_mot
    addi r11, r11, 4
    b ic_bloc
"""
_ks = keystone.Ks(keystone.KS_ARCH_PPC, keystone.KS_MODE_PPC32 | keystone.KS_MODE_BIG_ENDIAN)
LOGO_INST = list(inst['logo'].values())[0] if 'logo' in inst else 0x7fff
# flocon de la température extérieure (22/4 instance 2000 -> bandeau) : visible seulement par grand froid ; l'IHM le
# commande par l'action 0x0a (visibilité, 1 octet 1/0), acceptée pour ce seul widget (18/12). cache_test : n'écarte du
# cache que le TEXTE vide (avant : tout message dont le mot 16 vaut 0, donc aussi « masquer »).
FLOCON_INST = inst['temp_ext'].get('2000', 0x7ffe) if 'temp_ext' in inst else 0x7ffe
_fmt = dict(LOGO_INST=LOGO_INST, FLOCON_INST=FLOCON_INST, TAILLE4=TAILLE4, PRE_HI=0, PRE_LO=0)
_n_logo = len(_ks.asm(re.sub(r'\br(\d{1,2})\b', r'\1', ASM_LOGO.format(**_fmt)), LOGO_AVANT)[0])
PRE = (LOGO_AVANT + _n_logo + 15) & ~15           # blocs préchargés : [décalage][nb mots][mots…] … [0]
_pre = b''
for k, (fi, chemin) in enumerate(FLECHES):
    _p = chemin.encode('utf-16-be')
    _m = struct.pack('>5I', 62, 8, 0x13, fi, len(_p)) + _p + b'\x00\x01'
    assert len(_m) <= SLOT_MAX
    _slot = struct.pack('>2I', len(_m), 16) + _m + b'\0' * (-len(_m) % 4)
    _idx = next(i for i, t in enumerate(table) if t[0] == 0xfffe0001 + k)
    _pre += struct.pack('>2I', 64 + 256 * _idx, len(_slot) // 4) + _slot
_pre += b'\0' * 4
_fmt.update(PRE_HI=PRE >> 16, PRE_LO=PRE & 0xffff)
code_logo = bytes(_ks.asm(re.sub(r'\br(\d{1,2})\b', r'\1', ASM_LOGO.format(**_fmt)), LOGO_AVANT)[0])
assert len(code_logo) == _n_logo
code_logo = code_logo + b'\0' * (PRE - LOGO_AVANT - len(code_logo)) + _pre
assert LOGO_AVANT + len(code_logo) <= 0x02d6e200, hex(LOGO_AVANT + len(code_logo))   # FERME_LOIN (RA3) au-delà
CACHE_TEST = LOGO_AVANT + code_logo.index(bytes.fromhex('801b0010'))
INIT_CACHE = CACHE_TEST + 24
assert CACHE_TEST > LOGO_APRES if 'LOGO_APRES' in dir() else True
LOGO_APRES = LOGO_AVANT + 4 * (ASM_LOGO.split('logo_apres:')[0].count('\n    '))
assert code_logo[LOGO_APRES - LOGO_AVANT:LOGO_APRES - LOGO_AVANT + 4] == bytes.fromhex('80e10054'), 'logo_apres mal placé'
assert LOGO_AVANT + len(code_logo) <= CAVE + 5352

# Écran clim caché (18/12) : C_HMI_DisplayScreen::HandleTouchMess @026a4578 ignore un appui si l'écran n'est pas
# affiché (état != 3) et compare sa fenêtre (+0x40, -1 quand caché) : les boutons ◀ ▶ du bandeau, remappés vers la clim,
# arrivaient à l'appli clim (HandleTouchMessage 024e7b00) mais jamais à C_HMI_CLIMATE_F1_Z0::HandleTouchEvent.
# 0x026a45c8 (cmpwi cr7,r0,3) -> b CLIM_CACHE : affiché -> chemin d'origine ; caché ET objet = C_HMI_CLIMATE_F1_Z0
# (vtable 0x032b8540) -> appel direct de HandleTouchEvent (0x026a463c) ; sinon refus d'origine. Seul l'écran clim
# principal est concerné ; les appuis vers un écran caché ne viennent que du bandeau.
TM_CMP = 0x026a45c8
CLIM_CACHE = 0x02d6e280
assert rd(TM_CMP, 8) == bytes.fromhex('2f800003409e00dc')
ASM_CC = """
    cmpwi cr7, r0, 3
    beq cr7, cc_retour
    lwz r9, 0x18(r31)
    lwz r9, 0(r9)
    lis r0, 0x032b
    ori r0, r0, 0x8540
    cmpw cr7, r9, r0
    beq cr7, cc_direct
cc_retour:
    .long 0xdead0007
cc_direct:
    .long 0xdead0008
"""
_cc = bytearray(_ks.asm(re.sub(r'\br(\d{1,2})\b', r'\1', ASM_CC), CLIM_CACHE)[0])
for o in range(0, len(_cc), 4):
    w = struct.unpack('>I', _cc[o:o + 4])[0]
    if w == 0xdead0007: _cc[o:o + 4] = br(CLIM_CACHE + o, TM_CMP + 4, 0)
    if w == 0xdead0008: _cc[o:o + 4] = br(CLIM_CACHE + o, 0x026a463c, 0)
code_cc = bytes(_cc)
assert CLIM_CACHE + len(code_cc) <= CAVE + 5352
CIBLES = {0xdead0000: (SMG + 4, 0), 0xdead0001: (CAVE3, 1), 0xdead0002: (LOGO_AVANT, 1), 0xdead0003: (LOGO_APRES, 1),
          0xdead0004: (CACHE_TEST, 1), 0xdead0005: (INIT_CACHE, 1)}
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
      (list(inst.get('auto', {'6500': 7300}).values())[0], 6500),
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
    li r5, 21
    b {CLIM:#x}
t_suiv:
    addi r11, r11, 8
    b t_boucle
t_fin:
    stwu r1, -0x1d0(r1)
    .long 0xdead0000
"""
# Écran clim de destination : PAS toujours 0. Chaque gestionnaire de C_HMI_CLIMATE_F1_Z0::HandleTouchEvent
# (choisi par Z0+0x58 = écran clim courant) n'accepte qu'une touche venue de SON écran (RFTA_ZO 0, RFT_ZO 1,
# RFTA_MONO 2, RFT_MONO 5…). Z0+0x58 vaut -1 tant que l'écran clim n'a pas été affiché depuis le démarrage.
# ⚠ NE PAS appeler GetCurrentScreenId ici : il interroge le serveur clim par DBus (synchrone) depuis la tâche de
# l'IHM -> IHM bloquée (constaté en QEMU le 11/12 : minuteur figé). Sous-programme CLIM, SANS AUCUN APPEL :
#   écran = *(F1 + 0x7c) si >= 0 (F1 = *C_HMI_CLIMATE_F1::m_p_class_instance 0x036d40b8 ; Z0 = F1+0x24) ;
#   sinon calculé comme GetCurrentScreenId : cfg = *( *C_BCM_CLIM::m_pInstance (0x03677944) + 0x84 ) ;
#   config = GetClimConfig (cfg+4 = 2 -> 3 - (cfg+8 == 0) ; 3 -> 5 - (cfg+8 == 0) ; sinon (cfg+4 == 1)) ;
#   écran = [4, 3, 5, 1, 2, 0][config] (table de sauts @032b2f40) ; 1 si inconnu (valeur par défaut du firmware).
# Seuls r0, r4, r9-r12 sont modifiés ; retour en t_fin.
CLIM = CAVE + 0xe04
a2 = re.sub(r'\br(\d{1,2})\b', r'\1', ASM2.format(**globals()))
_c2 = bytes(ks.asm(a2, CAVE2)[0]); T_FIN = CAVE2 + _c2.index(bytes.fromhex('9421fe30'))   # t_fin = stwu r1,-0x1d0(r1)
assert T_FIN % 4 == 0
ASM_CLIM = r"""
    lis r12, 0x036d
    lwz r12, 0x40b8(r12)
    cmpwi r12, 0
    beq k_cfg
    lwz r4, 0x7c(r12)
    cmpwi r4, 0
    bge k_fin
k_cfg:
    li r4, 1
    lis r12, 0x0367
    lwz r12, 0x7944(r12)
    cmpwi r12, 0
    beq k_fin
    lwz r12, 0x84(r12)
    cmpwi r12, 0
    beq k_fin
    lwz r0, 4(r12)
    lbz r11, 8(r12)
    li r10, 0
    cmpwi r0, 2
    bne k_3
    li r10, 3
    b k_z
k_3:
    cmpwi r0, 3
    bne k_1
    li r10, 5
    b k_z
k_1:
    cmpwi r0, 1
    bne k_t
    li r10, 1
    b k_t
k_z:
    cmpwi r11, 0
    bne k_t
    addi r10, r10, -1
k_t:
    lis r9, {TH:#x}
    ori r9, r9, {TL:#x}
    lbzx r4, r9, r10
k_fin:
    b {T_FIN:#x}
"""
_n = len(ks.asm(re.sub(r'\br(\d{1,2})\b', r'\1', ASM_CLIM.format(T_FIN=T_FIN, TH=0, TL=0)), CLIM)[0])
TABLE_ECRAN = CLIM + _n
code_clim = bytes(ks.asm(re.sub(r'\br(\d{1,2})\b', r'\1', ASM_CLIM.format(T_FIN=T_FIN, TH=TABLE_ECRAN >> 16, TL=TABLE_ECRAN & 0xffff)), CLIM)[0])
assert len(code_clim) == _n
code_clim += bytes([4, 3, 5, 1, 2, 0, 0, 0])
assert CLIM + len(code_clim) <= CAVE + 5352
code2, _ = ks.asm(a2, CAVE2)
code2 = bytearray(code2)
for o in range(0, len(code2), 4):
    if struct.unpack('>I', code2[o:o + 4])[0] == 0xdead0000: code2[o:o + 4] = br(CAVE2 + o, TOUCH + 4, 0)
code2 = bytes(code2)
assert CAVE2 + len(code2) <= TTAB
assert rd(TOUCH, 4) == bytes.fromhex('9421fe30')
ttab = b''.join(struct.pack('>2I', *t) for t in tt) + b'\0' * 8
hook2 = br(TOUCH, CAVE2, 0)
# ---- 3e crochet (option --minuteur) : minuteur Qt dans la tâche de l'IHM ----
# Au 1er message (sous-programme « demarre », appelé depuis « pret: »), QObject::startTimer(PERIODE) sur le
# C_GUI_WindowManager (this de SendMessageToGUI, rangé en P+48 ; identifiant du minuteur en P+52).
# QObject::timerEvent @01a63210 n'est qu'un « blr » (aucun alias ; le WindowManager ne le redéfinit pas : entrée 9
# de sa vtable) -> remplacé par « b minuteur ». À chaque battement (QTimerEvent+0xc = identifiant) : compteur
# P+56 +1 ; si le drapeau P+60 est levé et l'emplacement libre rempli : drapeau remis à 0, message construit SUR
# LA PILE (compteur d'images envoyées P+44 ; C_HMI_ToVideoMessage() @027180b0, 0x124 o), champs +0xc/+0x10/+0x120 pointés sur l'emplacement libre
# (comme le rejeu du 1er crochet), envoi par le trampoline « orig » vers 8/62, champs remis, destructeur @02717d80.
# Sous-type (msg+8) mis à 6 : C_HMI_ToVideoMessage::GetUpdateType @0270c790 ignore tout autre sous-type
# (le constructeur met 1 ; constaté en QEMU le 11/12 : message consommé mais image inchangée).
# Tout se passe dans la tâche de l'IHM : aucun accès concurrent à l'affichage.
P3 = []
if MIN:
    STARTTIMER, TIMEREVENT, CTOR, DTOR = 0x01a644a8, 0x01a63210, 0x027180b0, 0x02717d80
    assert rd(TIMEREVENT, 4) == bytes.fromhex('4e800020') and rd(TIMEREVENT + 4, 4) == bytes.fromhex('4e800020')
    ORIG = CAVE + code.index(bytes.fromhex('9421ffc0'), len(code) - 8)      # trampoline « orig » (stwu r1,-0x40)
    ASM3 = r"""
demarre:
    mflr r0
    stwu r1, -16(r1)
    stw r0, 20(r1)
{SPAWN}
d_minuteur:
    lwz r0, 52(r26)
    cmpwi r0, 0
    bne d_fin
    stw r31, 48(r26)
    mr r3, r31
    li r4, {PERIODE}
    .long 0xdead0002
    stw r3, 52(r26)
d_fin:
    lwz r0, 20(r1)
    mtlr r0
    addi r1, r1, 16
    blr
minuteur:
    lis r9, {VAR_HA:#x}
    lwz r9, {VAR_LO}(r9)
    cmpwi r9, 0
    beqlr
    lwz r0, 52(r9)
    cmpwi r0, 0
    beqlr
    lwz r10, 0xc(r4)
    cmpw r10, r0
    bnelr
    lwz r10, 48(r9)
    cmpw r10, r3
    bnelr
    lwz r10, 56(r9)
    addi r10, r10, 1
    stw r10, 56(r9)
    lwz r0, 60(r9)
    cmpwi r0, 0
    beqlr
    lwz r0, {SLOT_LIBRE}(r9)
    cmpwi r0, 0
    beqlr
    stwu r1, -0x180(r1)
    mflr r0
    stw r0, 0x184(r1)
    stmw r28, 0x170(r1)
    mr r31, r9
    li r0, 0
    stw r0, 60(r31)
    lwz r9, 44(r31)
    addi r9, r9, 1
    stw r9, 44(r31)
    addi r30, r1, 0x20
    mr r3, r30
    .long 0xdead0003
    li r0, 6
    stw r0, 8(r30)
    lwz r0, 0x10(r30)
    stw r0, 0x150(r1)
    lwz r0, 0xc(r30)
    stw r0, 0x154(r1)
    lwz r0, 0x120(r30)
    stw r0, 0x158(r1)
    lwz r0, {SLOT_LIBRE}(r31)
    stw r0, 0xc(r30)
    addi r0, r31, {SLOT_LIBRE8}
    stw r0, 0x10(r30)
    lwz r0, {SLOT_LIBRE4}(r31)
    stw r0, 0x120(r30)
    lwz r3, 48(r31)
    li r4, 62
    li r5, 8
    mr r6, r30
    .long 0xdead0004
    lwz r0, 0x150(r1)
    stw r0, 0x10(r30)
    lwz r0, 0x154(r1)
    stw r0, 0xc(r30)
    lwz r0, 0x158(r1)
    stw r0, 0x120(r30)
    mr r3, r30
    .long 0xdead0005
    lmw r28, 0x170(r1)
    lwz r0, 0x184(r1)
    mtlr r0
    addi r1, r1, 0x180
    blr
"""
    # ---- 4e partie (option --copie) : tâche native de copie tSmegCp ----
    # Lancée UNE fois (P+40 = identifiant de tâche) au 1er message de l'IHM : taskSpawn("tSmegCp", 200, 0, 16 Ko,
    # copieur, P). Boucle : nfsMount("192.168.0.2", "/tmp/nfs", "/pi") (refait toutes les 5 s tant que /pi/n
    # est illisible) ; toutes les 10 ms, si le drapeau P+60 est retombé (image précédente envoyée par le minuteur) :
    # lit le numéro d'image (4 o, /pi/n, écrit par le Pi APRÈS l'image) ; s'il a changé, copie /pi/f<n mod 8 en 8
    # chiffres hexa>.raw : anneau de 8 noms que le Pi remplace par renommage (fichier complet), une image n'étant
    # remplacée que 8 images plus tard (pi/video/flux_video.sh). Vers
    # /PORTAL_RAMDISK_CACHE/smeg_<a|b>.raw (noms alternés : le SMEG ignore un chemin déjà affiché), par
    # open/read/write/close et un tampon de 64 Ko (pas copy() : il écrit sur la console à chaque image),
    # puis dépose le message « fond RAW 800x360 » (chemin local) dans l'emplacement libre et lève le drapeau.
    # NB : jamais « addi rX, r0, n » (r0 en base = constante 0 en PowerPC : compteurs figés à 1, piège du 11/12).
    # Mesures (lisibles au shell) : P+28 = images copiées, P+32 = durée de la dernière copie en tops (500/s),
    # P+36 = dernier numéro lu dans /pi/n, P+40 = identifiant de la tâche, P+24/P+20 = dernière étape
    # (1 ouverture source, 2 ouverture destination, 3 lecture, 4 écriture) et sa valeur de retour.
    # L'IHM ne lit JAMAIS à travers NFS (cause des coupures réseau en voiture, 11/12) : seule cette tâche le fait.
    def loin(a):   # appel d'une fonction du noyau (à plus de 32 Mo : pas de « bl » direct)
        return 'lis r12, %#x\n    ori r12, r12, %#x\n    mtctr r12\n    bctrl' % (a >> 16, a & 0xffff)
    COPIEUR = CAVE4 = (CAVE3 + 0x200 + 15) & ~15
    DATA = CAVE4 + 0x500
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'pi', 'test_nfs'))
    import msg_video
    def cz(t, n): b = t.encode() + b'\0'; assert len(b) <= n; return b + b'\0' * (n - len(b))
    ma = msg_video.message('/PORTAL_RAMDISK_CACHE/smeg_a.raw'); mb = msg_video.message('/PORTAL_RAMDISK_CACHE/smeg_b.raw')
    data = (cz('192.168.0.2', 16) + cz('/tmp/nfs', 16) + cz('/pi', 16) + cz('/pi/n', 16)
            + cz('/PORTAL_RAMDISK_CACHE/smeg_a.raw', 48) + cz('/PORTAL_RAMDISK_CACHE/smeg_b.raw', 48) + cz('tSmegCp', 16))
    assert len(data) == 176
    for m in (ma, mb): assert len(m) <= 124; data += struct.pack('>I', len(m)) + m + b'\0' * (124 - len(m))
    # chemin de la fenêtre du bandeau DANS LE PAQUET (18/12 : le Pi n'apporte plus que les images) : modèle de 40 o
    # recopié sur la pile (0x10(r1)..0x37), signature du thème écrite en hexa à la place des X
    FEN_MODELE = b'/SYSTEM/Data_base/smeg/fen_XXXXXXXX.bin\0'
    assert len(FEN_MODELE) == 40
    FENOFF = len(data); FENOFF4 = FENOFF - 4; HEXPOS = 0x10 + FEN_MODELE.index(b'X') - 1
    data += FEN_MODELE
    DHI, DLO = DATA >> 16, DATA & 0xffff
    if COPIE:
        SPAWN = '''    lwz r0, 40(r26)
    cmpwi r0, 0
    bne d_minuteur
    lis r3, {DHI:#x}
    ori r3, r3, {DLO:#x}
    addi r3, r3, 160
    li r4, 200
    li r5, 0
    lis r6, 1
    lis r7, {CHI:#x}
    ori r7, r7, {CLO:#x}
    mr r8, r26
    {LOIN_SPAWN}
    stw r3, 40(r26)'''.format(LOIN_SPAWN=loin(0x005887bc), DHI=DHI, DLO=DLO, CHI=COPIEUR >> 16, CLO=COPIEUR & 0xffff)
    else:
        SPAWN = ''
    a3 = re.sub(r'\br(\d{1,2})\b', r'\1', ASM3.format(**globals()))
    code3, _ = ks.asm(a3, CAVE3)
    code3 = bytearray(code3)
    C3 = {0xdead0002: (STARTTIMER, 1), 0xdead0003: (CTOR, 1), 0xdead0004: (ORIG, 1), 0xdead0005: (DTOR, 1),
          }
    for o in range(0, len(code3), 4):
        w = struct.unpack('>I', code3[o:o + 4])[0]
        if w in C3: code3[o:o + 4] = br(CAVE3 + o, *C3[w])
    code3 = bytes(code3)
    assert all(struct.unpack('>I', code3[o:o + 4])[0] >> 16 != 0xdead for o in range(0, len(code3), 4))
    MINUTEUR = CAVE3 + len(ks.asm(a3.split('\nminuteur:')[0] + '\n', CAVE3)[0])   # adresse de l'étiquette minuteur
    assert code3[MINUTEUR - CAVE3:MINUTEUR - CAVE3 + 8] == bytes.fromhex('3d20036e') + code3[MINUTEUR - CAVE3 + 4:MINUTEUR - CAVE3 + 8]
    assert CAVE3 >= TAB + len(tab) and CAVE3 + len(code3) <= CAVE + 5352, (hex(CAVE3), len(code3))
    assert CAVE3 + len(code3) <= CAVE4, len(code3)
    P3 = [{'addr': '%08x' % CAVE3, 'orig': rd(CAVE3, len(code3)).hex(), 'new': code3.hex(), 'note': 'minuteur (code)'}]
    if COPIE:
        F = dict(NFSMOUNT=0x0047957c, OPEN=0x00490808, READ=0x00490074, WRITE=0x004900a0, CLOSE=0x0048ff80,
                 DELAY=0x00589b6c, MALLOC=0x00272f34, MEMCPY=0x002cb648)
        ASM4 = r'''
copieur:
    stwu r1, -0x80(r1)
    mflr r0
    stw r0, 0x84(r1)
    stmw r23, 0x5c(r1)
    mr r31, r3
    lis r28, {DHI:#x}
    ori r28, r28, {DLO:#x}
    li r30, -1
    li r29, 0
    lis r3, 1
    .long 0xdead0106
    mr. r25, r3
    beq c_fin
    li r0, 0
    stw r0, 0x38(r1)
    b c_attente
c_monter:
    mr r3, r28
    addi r4, r28, 16
    addi r5, r28, 32
    .long 0xdead0100
c_attente:
    li r3, 5
    .long 0xdead0105
    lwz r0, 60(r31)
    cmpwi r0, 0
    bne c_attente
    lis r9, 0x036d
    lwz r24, 0x3880(r9)
    cmpwi r24, 0
    beq c_lire_n
    lwz r26, 0x10(r24)
    cmpwi r26, 0
    beq c_lire_n
    lwz r0, 0x38(r1)
    cmpw r0, r26
    beq c_lire_n
    lwz r3, 0x20(r24)
    li r4, 8
    bl c_cherche
    cmpwi r3, 0
    beq c_lire_n
    lwz r3, 0x14(r3)
    li r4, 62
    bl c_cherche
    cmpwi r3, 0
    beq c_lire_n
    addi r27, r3, 0x10
    addi r9, r28, {FENOFF4}
    addi r10, r1, 0xc
    li r0, 10
    mtctr r0
cf_copie:
    lwzu r0, 4(r9)
    stwu r0, 4(r10)
    bdnz cf_copie
    lwz r11, 0(r26)
    addi r10, r1, {HEXPOS}
    li r9, 8
    mtctr r9
cf_hexa:
    rotlwi r11, r11, 4
    andi. r12, r11, 15
    cmplwi r12, 10
    blt cf_chiffre
    addi r12, r12, 0x27
cf_chiffre:
    addi r12, r12, 0x30
    stbu r12, 1(r10)
    bdnz cf_hexa
    addi r3, r1, 0x10
    li r4, 0
    li r5, 0
    .long 0xdead0101
    mr. r23, r3
    blt c_lire_n
    mr r4, r25
    lis r5, 1
    .long 0xdead0102
    mr r24, r3
    mr r3, r23
    .long 0xdead0104
    cmpwi r24, 64
    blt c_lire_n
    mr r3, r24
    .long 0xdead0106
    mr. r23, r3
    beq c_lire_n
    mr r4, r25
    mr r5, r24
    .long 0xdead0107
    subf r0, r26, r23
    stw r0, 0(r27)
    stw r23, 0x3c(r1)
    stw r26, 0x38(r1)
c_lire_n:
    addi r3, r28, 48
    li r4, 0
    li r5, 0
    .long 0xdead0101
    cmpwi r3, 0
    bge c_ouvert
    li r3, 2500
    .long 0xdead0105
    b c_monter
c_ouvert:
    mr r27, r3
    addi r4, r31, 36
    li r5, 4
    .long 0xdead0102
    mr r24, r3
    stw r3, 12(r31)
    mr r3, r27
    .long 0xdead0104
    cmpwi r24, 4
    bne c_attente
    lwz r23, 36(r31)
    stw r30, 16(r31)
    cmpw r23, r30
    beq c_attente
    li r0, 5
    stw r0, 24(r31)
    .long 0xdead0108
    stw r3, 0x30(r1)
    lis r12, 0x2f70
    ori r12, r12, 0x692f
    stw r12, 0x10(r1)
    li r12, 0x66
    stb r12, 0x14(r1)
    addi r10, r1, 0x14
    andi. r11, r23, 7
    li r9, 8
    mtctr r9
c_hexa:
    rotlwi r11, r11, 4
    andi. r12, r11, 15
    cmplwi r12, 10
    blt c_chiffre
    addi r12, r12, 0x27
c_chiffre:
    addi r12, r12, 0x30
    stbu r12, 1(r10)
    bdnz c_hexa
    li r12, 0x2e
    stbu r12, 1(r10)
    li r12, 0x72
    stbu r12, 1(r10)
    li r12, 0x61
    stbu r12, 1(r10)
    li r12, 0x77
    stbu r12, 1(r10)
    li r12, 0
    stbu r12, 1(r10)
    addi r3, r1, 0x10
    li r4, 0
    li r5, 0
    .long 0xdead0101
    stw r3, 20(r31)
    li r0, 1
    stw r0, 24(r31)
    mr. r27, r3
    blt c_attente
    mulli r0, r29, 48
    addi r3, r28, 64
    add r3, r3, r0
    li r4, 0x602
    li r5, 0x1ff
    .long 0xdead0101
    stw r3, 20(r31)
    li r0, 2
    stw r0, 24(r31)
    mr. r26, r3
    bge c_boucle
    mr r3, r27
    .long 0xdead0104
    b c_attente
c_boucle:
    mr r3, r27
    mr r4, r25
    lis r5, 1
    .long 0xdead0102
    stw r3, 20(r31)
    li r0, 3
    stw r0, 24(r31)
    mr. r24, r3
    ble c_fini
    mr r3, r26
    mr r4, r25
    mr r5, r24
    .long 0xdead0103
    stw r3, 20(r31)
    li r0, 4
    stw r0, 24(r31)
    cmpw r3, r24
    beq c_boucle
    li r24, -1
c_fini:
    mr r3, r26
    .long 0xdead0104
    mr r3, r27
    .long 0xdead0104
    cmpwi r24, 0
    bne c_attente
    li r0, 0
    stw r0, {SLOT_LIBRE}(r31)
    mulli r0, r29, 128
    addi r24, r28, 176
    add r24, r24, r0
    addi r3, r31, {SLOT_LIBRE8}
    addi r4, r24, 4
    lwz r5, 0(r24)
    .long 0xdead0107
    li r0, 16
    stw r0, {SLOT_LIBRE4}(r31)
    lwz r0, 0(r24)
    stw r0, {SLOT_LIBRE}(r31)
    li r0, 1
    stw r0, 60(r31)
    lwz r9, 28(r31)
    addi r9, r9, 1
    stw r9, 28(r31)
    .long 0xdead0108
    lwz r0, 0x30(r1)
    subf r3, r0, r3
    stw r3, 32(r31)
    mr r30, r23
    xori r29, r29, 1
    b c_attente
c_fin:
    lmw r23, 0x5c(r1)
    lwz r0, 0x84(r1)
    mtlr r0
    addi r1, r1, 0x80
    blr
c_cherche:
    cmpwi r3, 0
    beq cc_rien
    lwz r5, 4(r3)
    li r6, 64
    mtctr r6
cc_boucle:
    cmpw r5, r3
    beq cc_rien
    lwz r6, 0xc(r5)
    cmpw r6, r4
    beq cc_ok
    blt cc_droite
    lwz r5, 0(r5)
    bdnz cc_boucle
    b cc_rien
cc_droite:
    lwz r5, 8(r5)
    bdnz cc_boucle
cc_rien:
    li r3, 0
    blr
cc_ok:
    mr r3, r5
    blr
'''
        for k, a in {0xdead0100: F['NFSMOUNT'], 0xdead0101: F['OPEN'], 0xdead0102: F['READ'], 0xdead0103: F['WRITE'],
                     0xdead0104: F['CLOSE'], 0xdead0105: F['DELAY'], 0xdead0106: F['MALLOC'], 0xdead0107: F['MEMCPY'],
                     0xdead0108: TICKGET}.items():
            ASM4 = ASM4.replace('.long %#x' % k, loin(a))
        a4 = re.sub(r'\br(\d{1,2})\b', r'\1', ASM4.format(**globals()))
        code4, _ = ks.asm(a4, CAVE4)
        code4 = bytearray(code4)
        code4 = bytes(code4)
        assert all(struct.unpack('>I', code4[o:o + 4])[0] >> 16 != 0xdead for o in range(0, len(code4), 4))
        assert CAVE4 + len(code4) <= DATA and DATA + len(data) <= CAVE + 5352, (len(code4), hex(DATA + len(data)))
        assert DATA + len(data) <= CLIM, (hex(DATA + len(data)), hex(CLIM))
        P3 = [{'addr': '%08x' % DATA, 'orig': rd(DATA, len(data)).hex(), 'new': data.hex(), 'note': 'copieur (données)'},
              {'addr': '%08x' % CAVE4, 'orig': rd(CAVE4, len(code4)).hex(), 'new': code4.hex(), 'note': 'copieur (code)'}] + P3
    P3_BR = [{'addr': '%08x' % TIMEREVENT, 'orig': '4e800020', 'new': br(TIMEREVENT, MINUTEUR, 0).hex(),
              'note': 'QObject::timerEvent -> minuteur (%d ms)' % PERIODE}]
P = P3 + [{'addr': '%08x' % CAVE, 'orig': rd(CAVE, len(code)).hex(), 'new': code.hex(), 'note': 'crochet bandeau (code)'},
     {'addr': '%08x' % TAB, 'orig': rd(TAB, len(tab)).hex(), 'new': tab.hex(), 'note': 'table (appli<<16|fen, instance, instance bandeau)'},
     # le branchement en DERNIER (le code doit être en place avant)
     {'addr': '%08x' % CLIM, 'orig': rd(CLIM, len(code_clim)).hex(), 'new': code_clim.hex(), 'note': 'touches : écran clim courant (sous-programme)'},
     {'addr': '%08x' % LOGO_AVANT, 'orig': rd(LOGO_AVANT, len(code_logo)).hex(), 'new': code_logo.hex(), 'note': 'logo radio : Large -> Small (sous-programmes)'},
     {'addr': '%08x' % CLIM_CACHE, 'orig': rd(CLIM_CACHE, len(code_cc)).hex(), 'new': code_cc.hex(), 'note': 'clim cachée : appui du bandeau accepté (code)'},
     {'addr': '%08x' % TM_CMP, 'orig': rd(TM_CMP, 4).hex(), 'new': br(TM_CMP, CLIM_CACHE, 0).hex(), 'note': 'DisplayScreen::HandleTouchMess -> clim cachée'},
     {'addr': '%08x' % CAVE2, 'orig': rd(CAVE2, len(code2)).hex(), 'new': code2.hex(), 'note': 'crochet touches bandeau (code)'},
     {'addr': '%08x' % TTAB, 'orig': rd(TTAB, len(ttab)).hex(), 'new': ttab.hex(), 'note': 'table touches (instance bandeau, instance écran clim 21/0)'},
     {'addr': '%08x' % SMG, 'orig': rd(SMG, 4).hex(), 'new': hook.hex(), 'note': 'SendMessageToGUI -> crochet bandeau'},
     {'addr': '%08x' % TOUCH, 'orig': rd(TOUCH, 4).hex(), 'new': hook2.hex(), 'note': 'SendTouchMessageToEH -> crochet touches'}]
if MIN: P = P + P3_BR       # branchement du minuteur en tout dernier
Z = sorted((int(p['addr'], 16), int(p['addr'], 16) + len(p['new']) // 2, p['note']) for p in P)
for (a0, b0, n0), (a1, b1, n1) in zip(Z, Z[1:]):
    assert b0 <= a1, 'chevauchement %s / %s' % (n0, n1)
out = os.path.join(HERE, 'hook_%s%s.json' % (THEME, ('_video' if COPIE else '_minuteur') if MIN else ''))
json.dump(P, open(out, 'w'), indent=1)
print(out, len(code), 'o de code,', NENT, 'correspondances, cache', TAILLE, 'o', ('; minuteur %d o @%x, battement @%x' % (len(code3), CAVE3, MINUTEUR)) if MIN else '')
if '-d' in sys.argv:
    from capstone import Cs, CS_ARCH_PPC, CS_MODE_32, CS_MODE_BIG_ENDIAN
    md = Cs(CS_ARCH_PPC, CS_MODE_32 | CS_MODE_BIG_ENDIAN)
    for c, a in ((code, CAVE), (code2, CAVE2)):
        for i in md.disasm(c, a):
            print(hex(i.address), i.mnemonic, i.op_str)
