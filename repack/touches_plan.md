# Touches : Internet au relâchement + appui long comodo vers la notice mirror

Firmware SMEG 5.43.A.R2, NAV, flux 1 `f_BigQuick.bin.dec` (base 0x01000000, offset = adresse − 0x01000000).
Point de départ : `emu/patches/c4_complet_2026-12-04.json` (19 entrées).
Résultat : **`emu/patches/c4_complet_2026-12-04b.json`** (22 entrées = les 19 + 3 nouvelles), produit par
`repack/patch_touches.py` (`py -I repack\patch_touches.py [--ecrire]`).

Statut : analyse terminée. Patch vérifié **hors ligne** : octets d'origine, absence de chevauchement, émulation
unicorn du dispatcher KIM sur l'image patchée complète. **Pas de paquet construit. Rien testé dans QEMU ni en voiture.**

Constats en voiture :
- (A) Un appui long sur Internet affiche d'abord l'onglet Internet, puis la fausse notice. Réglages ne fait pas ça.
- (B) On veut aussi ouvrir la fausse notice par un appui long sur le bouton du comodo.

---

## 1. Rappel du mécanisme (certain : code désassemblé)

La façade envoie des paires (touche, état). La commande vaut `base(touche) + état − 1`, puis
`C_BCM_KIM::HandleKbdEvent_NotDiag_NotEC` @014dd0ac l'aiguille. Le registre `r3` (this = KIM) est transmis
intact aux sous-gestionnaires.

| Touche | base | Gestionnaire | Cas traités (d'origine) |
|---|---|---|---|
| Réglages 0x17 | 0x335 | `_12` @014dc928 (if/else) | **0x336 (état 2)** → 'C' 0x43 vers le bureau 0x64ca (+ FctCondition_6/9/8, SendDarkWakeUP) ; **0x338 (état 4)** → 'H' 0x48 vers 0x64ca (page version) |
| Audio 0x15 | 0x2f9 | `_11` @014dcaf8 | 0x2fa (état 2) → 'A' ; 0x2fc (état 4) → 'T' vers 0x64d1 (cheat-code) |
| Voiture 0x1a | 0x407 | `_15` | 0x408 (état 2) ; 0x40a (état 4) |
| **Internet 0x1b** | 0x3fd | `_15` @014dcc58, table de saut **0x02f47ab0** (index = cmd − 0x3d5) | **0x3fd (état 1, APPUI)** → @014dcf00 : FctCondition_6/9/8, 'F' 0x46 vers 0x64ca, SendDarkWakeUP. 0x3fe..0x406 → default @014dcd1c. Patch mirror actuel : 0x400 (état 4) → 0x02497b00 |
| Ventilation 0x18 | 0x411 | `_15` | 0x411 (état 1, appui) |
| **Comodo 0x30** | 0x1b9 (constructeur FMUX, hors blob) | `_6` @014dc1e0, table de saut **0x02f478c0** (index = cmd − 0x17e, borne `cmplwi 0x3d` ⇒ 0x17e..**0x1bb** seulement) | **0x1ba (état 2)** → 'I' 0x49 + 0x2000000 vers Drive 0x64cf (aujourd'hui : page suivante) ; **0x1bb (état 3)** → 'I' + 0x4000000 vers 0x64cf (ResetTrip, neutralisé à 0x02521dc8). 0x1bc (état 4) : hors table, rien |

Le firmware suit une règle nette :
- touche **avec** fonction longue (Réglages, Audio, Voiture) : action courte au **relâchement** (état 2), action longue à l'état 4 ;
- touche **sans** fonction longue (Internet, Ventilation) : action dès l'**appui** (état 1).

Internet n'avait pas de fonction longue. On lui en a ajouté une sans déplacer son action courte : d'où le défaut (A).

Les touches de type comodo/volant suivent un autre schéma : 2 = court, 3 = long (cas 0x41c/0x41d et
0x1ba/0x1bb, tous deux en 0x2000000/0x4000000). **L'appui long du comodo est donc l'état 3, pas l'état 4.**

## 2. (A) Internet au relâchement : choix et vérifications

**Patch** : échanger les deux entrées de la table KIM_15. C'est l'option `--internet-au-relachement` de
`patch_easter_egg.py` / `patch_mirror.py`.

| Adresse | Avant | Après | Effet |
|---|---|---|---|
| 0x02f47b50 (8 o) | `fe595450 fe59526c` | `fe59526c fe595450` | 0x3fd (appui) → default ; 0x3fe (relâchement court) → @014dcf00 (code Internet d'origine) |

**Compatibilité avec le mirror** : certaine. L'entrée 0x400 (0x02f47b5c → 0x02497b00) est un mot distinct, non
touché, et il n'y a pas de chevauchement (contrôle automatique). Le code @014dcf00 n'utilise pas la valeur de la
commande (r4) : il ne dépend que de r31 = this. Il reste dans KIM_15, avec le même cadre et la même FDE.
`SendEquivalentFPCommand` / `SendFPCommandToBcmKIM` n'ont aucun appelant hors KIM : aucun autre code ne
synthétise la commande 0x3fd.

**Un appui long rouvre-t-il Internet au relâchement (état 2 après un état 4) ?**
- Côté SMEG, rien ne filtre : KIM traite chaque commande séparément. Si la façade envoyait 2 après 4, Internet
  s'ouvrirait après la notice.
- C'est exactement le modèle de Réglages : 0x336 (2) court, 0x338 (4) long, sans aucun garde. Audio et Voiture
  font pareil. Le constructeur a donc conçu ces touches pour une façade qui n'envoie **pas** l'état 2 après un
  long. C'est aussi ce que modélise `c4_panel.py` (appui long = 1 puis 4, rien au relâchement).
- En voiture, l'appui long Réglages affiche la page version sans passer par le menu Réglages. C'est cohérent.
- **Hypothèse forte, non prouvée** : on ne sait pas si l'état 2 arrive *après* la page version. Il suffit de
  vérifier en voiture que la page version **reste affichée** après un appui long Réglages relâché. Si le menu
  Réglages la remplace, la façade envoie 2 après 4 : il faudrait alors un garde (mot RAM « dernier = 0x400 »,
  libre en 0x0377d704 à vérifier), non fait.

**Conséquence voulue** :
- Internet court (1 puis 2) : rien à l'appui, Internet au relâchement.
- Internet long (1 puis 4) : seulement la notice mirror.
- Petit changement : Internet s'ouvre au relâchement et non plus à l'appui (comme Réglages).

## 3. (B) Appui long comodo → même envoi que l'appui long Internet

**Où arrive l'appui long comodo** (certain) : 0x30 état 3 → 0x1bb → `HandleKbdEvent_NotDiag_NotEC_6`, dans le
thread KIM, **quel que soit l'écran affiché**. Les seuls filtres sont amont et communs à toutes les touches :
`IsKimSwitchOn` et mode diagnostic (`FctCondition_4`). Le cas 0x1bb n'a aucune FctCondition.

D'origine, la touche partait ensuite vers l'appli Drive (destination 5), qui la transmettait à
`C_HMI_DRIVE_POPUP::HandleKeyboardMessage` dès que l'objet popup existe (`app+0x50df8 != 0`), quelle que soit
la page.

**Choix** : agir dans KIM et non dans l'appli Drive.
- `this` vaut déjà KIM (r3), et on rejoint le chemin Internet long déjà validé :
  `SendKeyEventNoAutoRepeat(kim, 0x64d1, 0x48, 0)` → appli Réglages → `HandleKeyboardMessage` → EGG2
  0x02497a78 → drapeau MIRR + INT_OPEN_HELP_MENU.
- Rejeté : appeler EGG2 ou KIM depuis le popup Drive. Ce n'est pas le bon `this` (popup), c'est un autre
  thread, et EGG2 lit le cadre de `C_HMI_CONFIG_APP_BASE::HandleKeyboardMessage`.
- Rejeté : utiliser le bloc commun de KIM_6 @014dc228. Il force `r6 = 0x2000000`, donc la touche arriverait
  sous la forme 0x2000048 et EGG2 ne la reconnaîtrait pas.

**Difficulté** : le bloc d'envoi réutilisable (0x02497b00 → 0x014dcd74) se termine par l'épilogue de **KIM_15**
(cadre 0x20 : r28@0x10, r31@0x1c, LR@0x24). KIM_6 a un autre cadre (0x10 : r30@8, r31@0xc, LR@0x14).

**Solution en 4 mots** : convertir le cadre en place. Avec C = r1 de l'appelant :
- r31 de l'appelant est déjà en C−4 (= 0x1c du nouveau cadre) ;
- LR est déjà en C+4 (= 0x24 du nouveau cadre).

Il reste à agrandir le cadre, à recharger r30 et à ranger r28 :

```
02497b0c  9421fff0  stwu r1,-0x10(r1)     ; r1 = C-0x20 (taille du cadre KIM_15)
02497b10  83c10018  lwz  r30,0x18(r1)     ; r30 de l'appelant (sauvé par KIM_6 en C-8) : KIM_15 ne le restaure pas
02497b14  93810010  stw  r28,0x10(r1)     ; l'épilogue KIM_15 recharge r28 d'ici
02497b18  4bffffe8  b    0x02497b00       ; li r4,0x64d1 ; li r5,0x48 ; b 0x014dcd74
                                          ; 014dcd74 : li r6,0 ; bctrl SendKeyEventNoAutoRepeat(r3=kim) ; b épilogue KIM_15 (li r3,0 ; blr)
```

L'appel part de 0x014dcd84, donc depuis l'intérieur de KIM_15. Si une exception traversait
`SendKeyEventNoAutoRepeat`, le déroulement utiliserait la FDE de KIM_15, qui décrit exactement le cadre construit.
Le stub lui-même ne fait aucun appel.

| Adresse | Avant | Après | Rôle |
|---|---|---|---|
| 0x02f479b4 | `fe5949c4` (→ 014dc284 : 'I'\|0x4000000 → Drive) | `ff55024c` (→ 0x02497b0c) | KIM_6 cas 0x1bb (comodo long) |
| 0x02497b0c (16 o) | `7c601b78 2f800000 409e003c 480000cc` (suite de `do_test_engg_cheat_code`) | `9421fff0 83c10018 93810010 4bffffe8` | COMODO-LONG |

**Zone 0x02497b0c..0x02497b1c** : c'étaient les 4 mots marqués libres dans `mirror_plan.md` §5, entre le stub KIM
0x02497b00 et le pad d'exception 0x02497b1c, qui reste intact. Aucune branche ni paire lis/addi n'y mène, ni dans
l'image d'origine ni dans le code patché : EGG2 saute en 0x02497b50/0x02497b78, le HOOK en 0x0249f490.

Le patch 0x02521dc8 (nop de ResetTrip) devient inutile, puisque 0x4000049 n'est plus envoyé. Il est **conservé**
tel quel, sans effet et sans risque.

## 4. Contrôles faits (`patch_touches.py`)

- Les octets d'origine des 22 entrées sont vérifiés dans le `.dec` d'origine, sans aucun chevauchement (même
  contrôle que `fusion.py`). Aucune nouvelle adresse ne tombe dans la zone URL de repli 0x028899e4..0x02889b44.
- Émulation unicorn de l'image **patchée complète** depuis le dispatcher 0x014dd0ac.
  - Bouchons : `SendKeyEventNoAutoRepeat`, `SendDarkWakeUP` et `FctCondition_6/9/8` (qui renvoient 0).
  - À chaque cas, contrôle du retour à l'appelant avec r1 et r28..r31 intacts.
  - Pour l'appel venant de KIM_15, contrôle du cadre vu par la FDE : CFA, r28, r31 et LR à leur place.

| Cmd | Origine | Patché |
|---|---|---|
| 0x1b9 comodo 1 | rien | rien |
| 0x1ba comodo 2 (court) | 0x64cf 'I' 0x2000000 | **identique** (page suivante intacte) |
| 0x1bb comodo 3 (long) | 0x64cf 'I' 0x4000000 | **0x64d1 0x48 0**, cadre KIM_15 OK |
| 0x1bc comodo 4 | rien | rien |
| 0x3fd Internet 1 | Fct6/9/8, 0x64ca 'F', DarkWakeUP | **rien** |
| 0x3fe Internet 2 | rien | **Fct6/9/8, 0x64ca 'F', DarkWakeUP** |
| 0x3ff / 0x401 | rien | rien |
| 0x400 Internet 4 (long) | rien (d'origine) | 0x64d1 0x48 0 |
| 0x336 / 0x338 Réglages | 'C' / 'H' vers 0x64ca | **identiques** |

Non émulé : la suite côté appli Réglages (EGG2 → notice). C'est le même chemin que l'appui long Internet,
déjà validé dans QEMU et en voiture.

## 5. Risques

1. **Comodo long = état 3** : déduit du code d'origine (ResetTrip sur 0x1bb), pas observé.
   - Si le Renesas envoyait 4, rien ne se passerait (0x1bc est hors table).
   - Si le Renesas répétait l'état 3 tant qu'on tient le bouton, la notice serait redemandée plusieurs fois
     (INT_OPEN_HELP_MENU répété : rechargement, a priori sans danger).
   - À observer dans le journal KIM / au point d'arrêt.
2. **État 2 après un long** : voir §2. Cela vaut pour Internet (Internet s'ouvrirait après la notice) et pour le
   comodo (page suivante après la notice). Le firmware d'origine suppose que non (Réglages, Audio, Voiture ; et
   comodo 2/3 pour SwitchTrip/ResetTrip).
3. **Internet au relâchement** :
   - réaction un peu plus tardive (au relâchement) ;
   - si la façade n'envoyait jamais l'état 2 pour 0x1b, Internet ne s'ouvrirait plus du tout. C'est peu probable,
     car toutes les touches de façade l'envoient (Réglages et Audio en dépendent). À tester en premier.
4. **Comodo court** : son entrée 0x02f479b0 n'est pas modifiée, la page suivante reste intacte.
5. **Réglages court et long** : non touchés (gestionnaire `_12`, aucun patch).
6. **Écran éteint / veille** : le chemin long ne fait pas `SendDarkWakeUP`, comme l'appui long Internet actuel.

## 6. Plan de test QEMU (quand l'émulateur sera libre)

Fabrication : `repack_smeg.py emu\patches\c4_complet_2026-12-04b.json …` puis `slim_c4.py`, installation.
Injection (QMP `frontpanel-event` = (touche << 8) | état, ou `ui_control.py --key T E`) :

| # | Séquence | Attendu |
|---|---|---|
| 1 | Internet court : `0x1b 1`, pause 0,2 s, `0x1b 2` | rien après le 1 ; onglet Internet après le 2 |
| 2 | Internet long : `0x1b 1`, puis `0x1b 4` après 1,5 s | **aucun** onglet Internet ; notice mirror seule ; RAM 0x0377d700 = 0x4d495252 |
| 3 | Comodo court : `0x30 1`, `0x30 2` | page principale suivante (inchangé) |
| 4 | Comodo long : `0x30 1`, `0x30 3` (depuis Radio, Nav, Réglages, Voiture) | notice mirror, drapeau MIRR ; pas de RAZ trajet ; pas de changement de page |
| 5 | `0x30 4` seul | rien |
| 6 | Réglages court `0x17 1/2` ; long `0x17 1/4` | menu Réglages ; page version |
| 7 | Audio long `0x15 4` | saisie cheat-code |
| 8 | Réglages → Aide interactive après 2/4 | vraie notice (drapeau remis à 0) |

Points d'arrêt GDB :
- 0x02497b0c : COMODO-LONG atteint ?
- 0x014dcd84 : r3 = KIM, r4 = 0x64d1, r5 = 0x48, r6 = 0 ; et `x/4wx $r1+0x10`, CFA = r1 + 0x20.
- 0x02497a78 : EGG2.
- 0x014dcf00 : Internet ; doit être atteint seulement à l'état 2.
- Après retour : r30 et r31 du dispatcher intacts (pas de plantage KIM aux touches suivantes).

En voiture :
1. Internet court / long.
2. Comodo court / long.
3. **Réglages long : la page version reste-t-elle affichée après le relâchement ?** (preuve « pas d'état 2 après 4 »)
