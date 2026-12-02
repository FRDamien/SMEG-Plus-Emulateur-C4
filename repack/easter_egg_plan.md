# Easter egg : appui long INTERNET → « Coucou c'est Damien »

Firmware SMEG 5.43.A.R2, NAV, `f_BigQuick.bin` **flux 1** inflaté = `SMEG_PLUS_UPG\NAV\AppBin\f_BigQuick.bin.dec`
(39 863 376 o, chargé à **0x01000000** ⇒ offset fichier = adresse − 0x01000000 ; vérifié : les octets
lus à ces offsets redonnent le code décompilé, ex. 0x0249f1fc = `9421ffa0`).
`f_BigQuick_2.bin.dec` est le **flux 2** (module Internet) : non concerné, `repack_smeg.py` le recopie tel quel.

Statut : analyse terminée, patch écrit et vérifié **hors ligne** (octets d'origine + émulation unicorn
des deux chemins). **Pas encore testé dans l'émulateur QEMU ni dans la voiture.**

---

## 1. Comment marche l'appui long sur Réglages (preuves)

| Étape | Où | Preuve |
|---|---|---|
| La façade envoie (touche, **état**). L'état « long » vient du **micro de façade**, pas d'une minuterie IHM | `C_BCM_FP_KBD_PRESENTATION::UpdateData` @0128c680 → `C_KEYBOARD::UpdateKeyCommand(param_1[1]=touche, param_1[3]=état)` | KRoper `ui_control.py` : `'versions': (0x17, 4)`, `'cheat': (0x15, 4)`, `'config': (0x17, 2)` ; nos `c4_panel.py` envoient 1 (appui) puis 2 (relâchement) |
| Commande = base(touche) + (état − 1) | `C_KEYBOARD::UpdateKeyCommand` @0128e588 : `GetKeyMainCommand(touche) + GetKeyOffsetCommand(état)` ; `GetKeyOffsetCommand` @0128dd54 : état 1..10 → 0..9 | — |
| base(touche) = table FMUX | `C_KEYBOARD_FMUX::UpdateEnumTabKeyKnob` @0128f5b4 : `tab[k] = fonctions[blob[k]]` (fonctions en this+0x38c) ; blob = `up_config.sqlite` UP_Keys `keyboard/FMUX_Config` | blob[0x17]=0x22 → **0x335** ; blob[0x1b]=0x38 → **0x3fd** (idem 0x14→0x353, 0x15→0x2f9, 0x16→0x321, 0x18→0x411, 0x1a→0x407 ; cohérent avec les valeurs par défaut du constructeur @0128ea54 this+0x54..0x70) |
| Aiguillage | `C_BCM_KIM::HandleMessage` @014da914 → `HandleKbdEvent_NotDiag_NotEC` @014dd0ac (0x2fd..0x33b → _12 ; 0x3bc..0x44c → _15) | — |
| Réglages : 0x336 (état 2) → touche virtuelle **'C' 0x43** ; **0x338 (état 4) → 'H' 0x48** vers 0x64ca | `HandleKbdEvent_NotDiag_NotEC_12` @014dc928 : `if (param_1 == 0x338) { iVar1 = 0x48; SendKeyEventNoAutoRepeat(this,0x64ca,iVar1,0) }` | — |
| 0x64ca = destination n°0 = **bureau** | `C_BCM_KIM::RegisterAsDestination` @014da590 (0→0x64ca … 7→0x64d1, 8→0x64d2) | — |
| Le bureau traduit la touche par **SQL** | `C_BCM_DesktopServices::ProcessKey` @014ffb10 → `C_BCM_DesktopServicesMenu::ProcessKey` @01505ea0 (requête sur `current_menu`) → `ShowMenuItem` | `desktopServices.sqlite`, `current_menu` : `(22016, …, key_event_keycode 72, application_ID 22, 'System Info')` |
| 22016 = 0x5600 = écran version | `C_HMI_CONFIG_APP_BASE::RegisterMenu` @02490a14 : `new C_HMI_CONFIG_SystemInformation_M3Z_Z1(0x16,0x1d,…)` puis `RegisterScreen(…,0x5600,…)` | — |

Autre chemin utile trouvé : **Audio long** (0x15 état 4 = 0x2fc) → `HandleKbdEvent_NotDiag_NotEC_11` @014dcaf8 :
`SendKeyEventNoAutoRepeat(this,0x64d1,0x54,0)`. 0x64d1 = destination n°7, enregistrée par
`C_HMI_CONFIG_APP_BASE` (`RegisterAsDestination(this_06,7,0x16)`, C_HMI_CONFIG_APP_BASE.c l. 2446) :
la touche arrive **directement à l'appli Configuration**, dans
`C_HMI_CONFIG_APP_BASE::HandleKeyboardMessage` @0249f1fc :
```c
iVar1 = GetVKeyReleasedData(local_24, local_4c, local_4c+1, local_4c+2);
if (iVar1 != 0) {
  if (local_4c[2] == 0x54) StartCheatCodeSession(local_28);          // @0249f2b8
  else if (local_4c[2] == 0x1000055 && …) ProcessCommand(22000,0x16,0);
}                                                                    // sinon : b 0x0249f490 (@0249f2d4)
```

## 2. Touche Internet (0x1b)

Commandes 0x3fd..0x406, traitées dans `HandleKbdEvent_NotDiag_NotEC_15` @014dcc58 (switch compilé en
**table de saut relative** : `addi r0,r4,-0x3d5 ; cmplwi cr7,r0,0x72 ; lis r9,0x2f4 ; addi r9,r9,0x7ab0 ; lwzx ; add ; bctr`,
table à **0x02f47ab0**, entrée = cible − 0x02f47ab0) :

- **0x3fd (état 1 = APPUI)** → @014dcf00 : FctCondition_6/9/8 puis `SendKeyEventNoAutoRepeat(0x64ca,'F'=0x46,0)` + `SendDarkWakeUP` → bureau → carrousel appli 8 « Internet » (ou popup `DESK_INETNotAvailable_INF_Z2` via table `execute` si `SW_OPTION_INTERNET` absent).
- 0x3fe..0x406 (dont **0x400 = état 4 = appui long**) → `default` @014dcd1c (rien). **Aucun cas « long » pour Internet.**
- Contrairement à Réglages (action au relâchement court, état 2), Internet agit dès l'**appui** : sans précaution, un appui long ouvre d'abord Internet.

## 3. Comment afficher le texte

Popup existante à texte libre : **0x55f8 = `C_HMI_CONFIG_POPUP_EngineModeFeedback_INF_Z2`** (créée dans
C_HMI_CONFIG_POPUP.c l. 248-267 : écran 0x23, xml 0x565c, minuterie 30 000 ms). Son
`InitScreenData` @024a4054 affiche `C_HMI_CONFIG_APP_BASE::GetCheatCodeMessage()` = `std::string` en
**this+0x50e88** (`m_cheatcodeMessage`), converti par `ConvertStrToWStr` → widget 1000. C'est la
popup des résultats de cheat-code (`LaunchCheatCode` @02492cb0 : `ActivateConfigPopup(local_28,0x55f8)`).
→ Pas de table de traduction à modifier, pas de place limitée par une chaîne existante : le texte est
une chaîne C ASCII que l'on pose dans une zone morte (max 175 car.). Apostrophe ASCII 0x27 : simple
octet → wchar, pas de souci attendu (à confirmer à l'écran).

Rejeté : remplacer une chaîne gui_texts (toucherait aussi un autre écran + system.bin/contrat),
réutiliser la page version (Réglages long changerait aussi), ajouter une ligne SQL au bureau
(fichier `system.bin` en plus et la page cible n'affiche pas de texte libre), OSD direct
(`DisplayCheatCodeResults`, reste affiché).

## 4. Patch (script `repack\patch_easter_egg.py`)

Zone de code neuf : corps de **`do_test_engg_cheat_code` @02497a78** (commande de debug shell, 392 o
jusqu'à 0x02497c00 ; aucune branche ni `lis/addi` vers elle dans toute l'image — seul renvoi :
son FDE `.eh_frame` @0345a634, pc_range 0x188). Le prologue d'origine est conservé à l'identique
(FDE toujours exact) et le pad d'exception d'origine 0x02497b1c..0x02497b4f est laissé intact.

| # | Adresse | Offset .dec | Avant | Après | Rôle |
|---|---|---|---|---|---|
| P1 | 0x02f47b5c | 0x1f47b5c | `fe59526c` (→ default 014dcd1c) | `ff550050` (→ 02497b00) | table KIM_15, cas **0x400** |
| P2 | 0x02497b00 | 0x1497b00 | `39291534 7d2903a6 4e800421` | `388064d1 38a00048 4b04526c` | `li r4,0x64d1 ; li r5,0x48 ; b 0x014dcd74` (bloc commun existant : `SendKeyEventNoAutoRepeat(this,r4,r5,0) ; return 0`, même schéma que le cas 0x3f3 @014dce7c) |
| P3 | 0x0249f2d4 | 0x149f2d4 | `480001bc` (`b 0x249f490`) | `4bff87a5` (`bl 0x2497a78`) | HandleKeyboardMessage Config : touche relâchée inconnue → EGG |
| P4 | 0x02497a78 | 0x1497a78 | 34 mots d'origine (vérifiés) | EGG, ci-dessous | |
| P5 | 0x02497b50 | 0x1497b50 | zone morte | `436f75636f752063276573742044616d69656e00` | « Coucou c'est Damien\0 » |
| P6 (option) | 0x02f47b50 / 0x02f47b54 | 0x1f47b50 / 0x1f47b54 | `fe595450` / `fe59526c` | `fe59526c` / `fe595450` | `--internet-au-relachement` : Internet court passe de l'état 1 à l'état 2 (comme Réglages) |

EGG (0x02497a78) :
```
stwu r1,-0x30(r1) ; mflr r0 ; stw r0,0x34(r1) ; stw r29,0x24(r1) ; stw r31,0x2c(r1) ; mr r31,r1   (= original)
li r0,0 ; stw r0,0x18(r31)          ; si une exception passe, le pad d'origine fera delete(NULL)
lwz r11,0(r31)                      ; cadre de l'appelant (r1 = r31 en -O0)
lwz r9,0x40(r11) ; cmpwi cr7,r9,0x48 ; bne cr7,sortie
lwz r29,0x38(r11)                   ; this
addis r3,r29,5 ; addi r3,r3,0xe88   ; &m_cheatcodeMessage
lis r4,0x249 ; addi r4,r4,0x7b50    ; texte
lis r9,0x206 ; addi r9,r9,0x2634 ; mtctr r9 ; bctrl      ; std::string::operator=(const char*)
mr r3,r29 ; li r4,0x55f8
lis r9,0x249 ; addi r9,r9,0x1ae4 ; mtctr r9 ; bctrl      ; ActivateConfigPopup(this,0x55f8)
sortie: lwz r11,0(r1) ; lwz r0,4(r11) ; mtlr r0 ; lwz r29,-0xc(r11) ; lwz r31,-4(r11) ; mr r1,r11
b 0x0249f490                        ; reprise normale de HandleKeyboardMessage
```
Touche 0x48 choisie car : acceptée par `C_HMI_KeyboardMessage::CheckRightKey` @02700144, jamais
envoyée à 0x64d1 par le firmware, aucune comparaison à 0x48 dans `C_HMI_CONFIG_*`, `C_MENU_STATE`,
`C_HMI_POPUP*`.

Vérifs faites : octets d'origine conformes (contrôlés par le script avant écriture) ; émulation
unicorn sur l'image patchée : KIM cmd 0x400 → `SendKeyEventNoAutoRepeat(this,0x64d1,0x48,0)` ;
0x3fd inchangé (variante A) ou déplacé à 0x3fe (variante B) ; 0x401 rien ; Config touche 0x48 →
`operator=(this+0x50e88,"Coucou c'est Damien")` puis `ActivateConfigPopup(this,0x55f8)` et retour
à 0x0249f490 avec r1/r29/r31 restaurés ; touche 0x41 → aucun appel.

Chaîne de fabrication :
```
py -I repack\patch_easter_egg.py <SORTIE>.dec --json repack\out\easter_egg.json [--internet-au-relachement]
py repack\repack_smeg.py repack\out\easter_egg.json repack\out\SMEG_PLUS_UPG_egg.zip   (CRC f_BigQuick/.inf/smeg.inf/ctrl)
py repack\slim_c4.py repack\out\SMEG_PLUS_UPG_egg.zip repack\out\SMEG_PLUS_UPG_C4_egg.zip   (contract.dat régénéré)
```
(Pour cumuler avec le correctif Bluetooth : fusionner les deux listes `patches` dans un seul JSON.)

## 5. Risques / incertitudes

1. **Le micro de façade envoie-t-il l'état 4 pour la touche 0x1b ?** Probable (il le fait pour 0x15 et 0x17, et le sens des touches est décidé côté SMEG par FMUX), non prouvé pour la voiture.
2. **FMUX de la voiture** : le calcul suppose le blob du paquet (`up_config.sqlite`, 0x1b → fonction 56 → 0x3fd). Si la voiture a un autre blob, la base d'Internet peut différer ⇒ le cas 0x400 ne serait pas atteint (rien ne casse, l'easter egg ne marche pas).
3. **Popup affichée hors de l'appli Réglages** : `ActivateConfigPopup` est déjà appelée en arrière-plan ailleurs (popups de thème 0x55f3/0x55f9 sur signal DRIVE dans `HandleDBUSMessage`), mais 0x55f8 n'a été vue qu'avec Réglages au premier plan. À vérifier.
4. **Variante A** : Internet s'ouvre à l'appui puis la popup apparaît par-dessus. **Variante B** : rien à l'appui, Internet au relâchement court ; si la façade envoyait aussi l'état 2 après un appui long, Internet s'ouvrirait après la popup (même comportement que Réglages long dans ce cas).
5. Exceptions C++ : seul un `bad_alloc` dans `operator=` pourrait en lever ; FDE et pad d'origine restent cohérents (prologue identique, 0x18(r31)=NULL). `do_test_engg_cheat_code` appelée depuis le shell VxWorks n'aurait plus son effet (commande de debug).
6. `m_cheatcodeMessage` est écrasé (sans effet : il n'est relu qu'après un nouveau cheat-code). La popup se ferme seule après 30 s ; `Close` arrête la minuterie cheat-code (sans effet si elle ne tourne pas).

## 6. Tests émulateur à faire (dans l'ordre)

1. Paquet patché installé (variante A d'abord), démarrage normal.
2. Internet **court** (0x1b état 1 puis 2) : Internet s'ouvre comme avant, pas de popup.
3. Internet **long** (0x1b état 1 puis **4**, puis 2/3 selon ce que fait la façade) depuis Radio, Nav, Réglages : popup « Coucou c'est Damien » (vérifier apostrophe, fermeture tactile et à 30 s).
4. Non-régression : Réglages court (0x17,2) → menu Réglages ; Réglages long (0x17,4) → page version ; Audio long (0x15,4) → saisie cheat-code ; autres touches.
5. En cas d'échec, points d'arrêt GDB : 0x02497b00 (KIM reçoit 0x400 ?), 0x0249f2d4 / 0x02497a78 (Config reçoit 0x48 ?), 0x02491ae4 (popup demandée ?).
6. Puis variante B (`--internet-au-relachement`) et choix avec l'utilisateur.
7. Voiture : seulement après validation émulateur ; tester d'abord un appui long Internet → si rien, risque n°1 ou n°2.
