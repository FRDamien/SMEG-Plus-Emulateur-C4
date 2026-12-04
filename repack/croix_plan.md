# Croix de l'écran notice en mode mirror : analyse et patch proposé

Firmware NAV 5.43.A.R2. Analyse en lecture seule du 2026-12-04. **Aucun paquet construit, rien n'est testé
dans QEMU ni dans la voiture.** À lire après `mirror_plan.md`.

## Verdict
- La croix n'est **pas dessinée par la page web**. Elle n'est pas non plus créée par du code C++ : c'est un
  **bouton du gabarit graphique** de l'écran notice (thème HARMONY, fenêtre appli 8 / écran 0x3e = 62).
  Le moteur GUI du **flux 1** (QGraphicsScene) l'affiche au-dessus de la vue web.
- La vue web fait **déjà 800x480 en (0,0)**, dans les 4 thèmes. Il n'y a rien à agrandir : la croix est
  posée **par-dessus** la page et en cache le coin haut-gauche.
- Patch proposé, **flux 1 uniquement**, 2 blocs. Quand l'écran 0x3e s'affiche avec le drapeau `MIRR`, la
  vue web passe au premier plan (z + 1000) et recouvre la croix. Sans le drapeau, elle revient à son plan
  d'origine : la vraie notice (« Aide interactive ») garde sa croix.
- Pour sortir sans la croix : les **touches de façade d'appli** (Navigation, Audio, Téléphone, Réglages,
  Clim, Voiture) et le **comodo patché**. Elles passent par KIM puis le bureau, sans dépendre de l'écran
  affiché. En roulant, la vue web est retirée et la croix redevient visible et utilisable.

## 1. Qui dessine la croix (preuves)

### Le gabarit de l'écran
Le gabarit est décodé avec `emu/gui/binxml.py` (thème réel de la voiture = GRAPHIC, harmony7). Fenêtre
(appli 8, n° 62) :

```
window 800x480
 ├ label  fond 800x480 (couleur 217 = noir)
 ├ frame  800x480
 │  ├ browser (type 15) 800x480, champs 35/36 instance 1500 (=0x5dc)   <- la vue web
 │  ├ label  instance 1000, posy 221, texte 2218                        <- message « interdit en roulant »
 │  └ frame  114x57 en (0,0)                                            <- LA CROIX
 │     ├ label fond 116x58 couleur 217 (noir)
 │     ├ label fond 113x55 couleur 409 (gris clair 164,169,179 = bordure)
 │     ├ button 109x53 couleur 401 (gris foncé), picto image 38 (croix), son 3,
 │     │        events type 5 et 17 instance 500, champ 10 (visibilité) instance 500
 │     └ label 105x21 couleur 289 (blanc 8 % = reflet)
 └ label (image 0)
```

- Le rendu de ce gabarit (`emu/gui/render.py`, thème GRAPHIC) donne un rectangle gris avec une croix
  blanche bordée de rouge en haut à gauche. C'est ce que l'utilisateur voit.
- Le bloc mesure **114x57**. L'utilisateur l'estimait à environ 130x60.
- ELLIPTIC, CUBIC et H4 ont aussi un browser de 800x480 dans cette fenêtre.

### Côté code
**Flux 2 :** `C_HMI_INET_UserGuide_BSC_Z1`
- `GetItemType` @04cd3490 : élément 500 -> type 0, les autres -> 3.
- `HandleScreenEvent` @04cd355c : `return 0`.
- Aucune création de bouton.
- `SetScreenProperties` @04cd3c48 ne fait que `HideWidget(0x3e, 1000, roulant)`, pour le message de
  verrou.
- La vue web est insérée par `embedUserGuideWebView` @04c8f790 :
  `C_HMI_ToVideoMessage::CreateEmbeddedWebView(msg, 0x3e, 8, 0x5dc, show)` (@02712e90).

**Flux 1 :** `C_MENU_STATE::HandleTouchEvent` @026dbf08
- Un clic sur un élément de **type 0** appelle `vtable+0x34`, c'est-à-dire **ProcessEscKeyPress**
  @026de8e8 : notification bureau 0x12/0x0c et `DestroyMenuScreen`. La croix (500) est donc le bouton
  « Échap » générique.
- Un appui long sur cet élément appelle `vtable+0x38` (ProcessEscKeyLongPress).

**Flux 1 :** `C_GUI_WebView::processMessage` @021321f8, champ 0x23
- Le premier affichage crée un `QGraphicsProxyWidget(parent = this+8)`. Ensuite :
  `QWidget::setGeometry(webview, QRect(0,0,(int)w,(int)h))`, avec w et h lus en this+0x84 et this+0x88
  (taille du widget du gabarit, soit 800x480), puis `setWidget` et `QGraphicsItem::show(proxy+8)`.
- La page est donc un élément de la scène. Le cadre de la croix est un frère déclaré **après** elle,
  avec le même z : il est dessiné au-dessus.

### Ce qui ne marche pas proprement
- **Cacher l'élément 500** (`C_HMI_INT_Screen::HideWidget(0x3e,500,false)`, avec
  `CreateUpdateShowData` @02714988 suivi de `C_GUI_BaseWidget::processMessage` champ 10, qui fait
  hide() ou show()) ne cache que le bouton.
- Les 3 fonds du cadre n'ont pas d'instance et ne peuvent pas être visés par message. Il resterait un
  **rectangle gris clair 113x55**.
- Ce n'est donc pas le résultat voulu, et il faudrait en plus patcher le flux 2.

## 2. Options classées par risque

| # | Option | Effet | Risque / coût |
|---|---|---|---|
| **A (retenue)** | Flux 1 : après `show(proxy)` dans `C_GUI_WebView::processMessage`, si écran 0x3e, appli 8 et drapeau `MIRR`, alors z(vue web) += 1000. Sinon, si la vue est levée, z -= 1000. | La page recouvre la croix (vrai plein écran) en mirror seulement. La notice garde sa croix. | Faible : 2 blocs dans le flux 1, zone morte déjà validée, appel d'une fonction Qt existante. Pas de FDE propre (voir §6). |
| B | Flux 2 : `HideWidget(0x3e,500,false)` en mirror | Croix effacée, mais rectangle gris restant | Moyen : patch du flux 2 (repack à adapter), résultat incomplet |
| C | Thème : déplacer le cadre 114x57 hors écran dans BIG_HARMONY (GRAPHIC, fenêtre 8/62) | Plus de croix | Élevé : touche **aussi la vraie notice**, re-zlib du thème, ctrl/contrat. Une erreur de thème casse toute l'IHM. |
| D | Agrandir la vue web | Rien à gagner | Elle fait déjà 800x480 |

## 3. Patch A (octets vérifiés dans `f_BigQuick.bin.dec` d'origine)

| Adresse | Avant | Après | Rôle |
|---|---|---|---|
| 0x021326f8 | `4800007c` (`b 0x02132774`) | `487575a8` (`b 0x02889ca0`) | Dans `C_GUI_WebView::processMessage` : juste après `QGraphicsItem::show(proxy+8)` (bctrl @021326f4), le saut vers l'épilogue passe par CAVE |
| 0x02889ca0 (128 o) | début de `do_test_Rosace_status` : `9421feb07c0802a69001015493a1014493e1014c7c3f0b783d200289392998407d2903a64e8004217c601b78901f0008801f00082f800000419e010c381f000c7c0303783d200272392980b07d2903a64e800421381f000c7c0303783880000038a0000138c034bc38e000013d200271392935947d2903a64e8004217c601b78` | `813f00342f89003e409e006c813f00382f890008409e0060807f00483863000881230004c02900143d800289c00c9d18c1ac9d1c3d400378800ad7003d604d49616b5252ff8168007f005800409a0010409c0024ec21002a4800000c419c0018ec2100283d2001da3929500c7d2903a64e8004214b8a8a60447a000043fa0000` | CAVE + constantes 1000.0f et 500.0f |

### Code de CAVE (désassemblé par capstone)
```
02889ca0 lwz   r9,0x34(r31)      ; écran (GetEmbeddedWebViewData -> local en r31+0x34)
02889ca4 cmpwi cr7,r9,0x3e
02889ca8 bne   cr7,OUT
02889cac lwz   r9,0x38(r31)      ; appli
02889cb0 cmpwi cr7,r9,8
02889cb4 bne   cr7,OUT
02889cb8 lwz   r3,0x48(r31)      ; this (C_GUI_WebView*)
02889cbc addi  r3,r3,8           ; QGraphicsItem* (même +8 que le parent donné au proxy)
02889cc0 lwz   r9,4(r3)          ; d_ptr          } = QGraphicsItem::zValue @01d9809c
02889cc4 lfs   f1,0x14(r9)       ; z courant      }
02889cc8 lis   r12,0x289
02889ccc lfs   f0,-0x62e8(r12)   ; 1000.0 (@02889d18)
02889cd0 lfs   f13,-0x62e4(r12)  ; 500.0  (@02889d1c)
02889cd4 lis   r10,0x378
02889cd8 lwz   r0,-0x2900(r10)   ; drapeau 0x0377d700
02889cdc lis   r11,0x4d49
02889ce0 ori   r11,r11,0x5252    ; 'MIRR'
02889ce4 fcmpu cr7,f1,f13
02889ce8 cmpw  cr6,r0,r11
02889cec bne   cr6,NOTMIRR
02889cf0 bge   cr7,OUT           ; déjà levée
02889cf4 fadds f1,f1,f0          ; z += 1000
02889cf8 b     CALL
02889cfc NOTMIRR: blt cr7,OUT    ; pas levée : on ne touche à rien
02889d00 fsubs f1,f1,f0          ; z -= 1000 (retour au plan d'origine)
02889d04 CALL: lis r9,0x1da ; addi r9,r9,0x500c ; mtctr r9 ; bctrl   ; QGraphicsItem::setZValue(item, z)
02889d14 OUT: b 0x02132774       ; épilogue d'origine de processMessage
02889d18 447a0000 43fa0000
```

### Règles respectées
- On s'exécute **dans le cadre de pile de processMessage**, sans nouveau cadre. On n'utilise que des
  registres volatils (r0, r3, r9 à r12, f0, f1, f13, cr6, cr7).
- LR est écrasé par `bctrl`, mais l'épilogue @02132774 le recharge depuis la pile. r29 et r31 ne sont pas
  touchés.
- `setZValue(QGraphicsItem*, qreal)` : dans ce Qt, qreal est un **float**. Preuves : `stfs f31,0x14(d)`
  et `zValue` = `lfs f1,0x14(d)`. Le paramètre est passé dans f1.
- Le test « déjà levée » (z >= 500) rend le patch idempotent : z ne monte pas à l'infini à chaque
  réaffichage, et ne descend que si la vue a été levée.

### Contrôles faits
- **Octets d'origine** relus dans `SMEG_PLUS_UPG/NAV/AppBin/f_BigQuick.bin.dec` (base 0x01000000).
- **Pas de chevauchement** avec les 15 entrées de `emu/patches/bt_mirror_comodo.json`, ni avec toute la
  place possible de l'URL du mirror (0x028899e4..0x02889b44 = 175 caractères au maximum).
- CAVE est dans `do_test_Rosace_status` (0x02889ca0..0x02889e00). Cette fonction fait partie de la zone
  morte 0x028899e4..0x0288a038, déjà vérifiée sans référence pour `mirror_plan.md` §8. Le mirror n'utilise
  que Rosace_enable (URL), Rosace_update (STUB) et TFT_available (HOOK).
- **Émulation unicorn** (CAVE seule, `setZValue` simulé), 9 cas, tous conformes. À chaque fois : retour en
  0x02132774, r1 et r31 intacts.

| Écran | Appli | Drapeau | z avant | Résultat |
|---|---|---|---|---|
| 0x3e | 8 | MIRR | 0 | `setZValue(this+8, 1000)` |
| 0x3e | 8 | MIRR | -1 | `setZValue(this+8, 999)` |
| 0x3e | 8 | MIRR | 1000 | aucun appel |
| 0x3e | 8 | 0 | 1000 | `setZValue(this+8, 0)` |
| 0x3e | 8 | 0 | 0 | aucun appel |
| 0x3e | 8 | autre valeur | 999 | `setZValue(this+8, -1)` |
| 4 | 8 | MIRR | 0 | aucun appel (navigateur complet) |
| 1 | 8 | MIRR | 0 | aucun appel |
| 0x3e | 7 | MIRR | 0 | aucun appel |

- JSON d'essai (même format addr/orig/new) : `emu/patches/croix_mirror.json` (générateur : `repack/patch_croix.py`).
  Script : `...\scratchpad\croix.py`. Ils sont dans le scratchpad, à recopier si on les garde. À fusionner
  avec `bt_mirror_comodo.json`.

## 4. Conditionnement mirror / vraie notice (Q3)
- Le drapeau `MIRR` (0x0377d700) est posé par EGG2 **avant** l'envoi d'INT_OPEN_HELP_MENU. Le message
  0x23 show=true arrive ensuite (`embedUserGuideWebView(true)`, appelé quand la page est prête). La vue
  est alors levée.
- Les deux sites « Aide interactive » passent par le STUB, qui remet le drapeau à 0 **avant**
  l'ouverture. Au show suivant, la vue redescend (z -= 1000) et la croix réapparaît, même si l'objet
  `C_GUI_WebView` de l'écran 0x3e est réutilisé.
- Le navigateur Internet complet (écran 4 ou 1, instance 8000 ou 1000) n'est jamais touché, même si le
  drapeau est resté à `MIRR`.

## 5. Sortir de l'écran sans croix (critère de sécurité)
1. **Touches de façade d'appli.** Chemin : façade, `C_KEYBOARD::UpdateKeyCommand`, `C_BCM_KIM` (flux 1),
   `SendKeyEventNoAutoRepeat(0x64ca = bureau)`, carrousel d'applis (`easter_egg_plan.md` §1-2). Touches :
   Nav 0x16, Audio 0x15, Téléphone 0x14, Réglages 0x17, Clim 0x18, Voiture 0x1a. Ce chemin est global et
   ne passe pas par l'écran notice, donc le patch ne le touche pas.
2. **Comodo** 0x30 patché : `RequestNextApplication`, appli suivante (`comodo_plan.md`).
3. **En roulant** : `SetScreenProperties` retire la vue web (`embedUserGuideWebView(false)`, qui fait
   `hide` du proxy) et affiche le message 1000. La vue levée ne dessine alors plus rien (gabarit sans
   fond), donc **la croix redevient visible**. Point non prouvé : il n'est pas sûr qu'elle reçoive encore
   les clics (voir §6).
4. **Internet 0x1b** court : renvoie vers l'appli 8 (déjà active). Il n'est pas sûr qu'il quitte la
   notice. Ne pas compter dessus.
5. **Coin haut-gauche** : les clics vont à la page web. La croix n'est plus accessible en mirror, c'est
   voulu.

## 6. Certain / hypothèse
**Certain (lu dans le code ou le gabarit) :**
- La croix est le bouton 500 du gabarit 8/62 (type 0 = Échap générique, géré par
  `C_MENU_STATE::HandleTouchEvent` puis `ProcessEscKeyPress`).
- La vue web fait 800x480 en (0,0) dans les 4 thèmes. La page est un `QGraphicsProxyWidget` enfant de
  `C_GUI_WebView+8`.
- Les octets, l'absence de chevauchement et le comportement de CAVE (unicorn).
- Le patch ne concerne que l'écran 0x3e de l'appli 8.

**Hypothèses (à valider dans QEMU) :**
- Dans la scène, le cadre de la croix et `C_GUI_WebView` sont **frères**, comme dans le gabarit. Lever le
  z de la vue suffit alors à la faire passer devant la croix.
  - Si le moteur leur donne des parents différents, ou des z explicites plus grands que 1000, le patch
    n'a aucun effet visible, mais rien ne casse.
  - Test simple : dans QEMU, la vue web est **noire et opaque** (« écran noir, seulement la croix »).
    Avec le patch, un appui long doit donner un écran **entièrement noir, sans croix**. « Aide
    interactive » doit ensuite montrer la croix à nouveau.
- Les touches de façade quittent bien la notice. C'est très probable, car le chemin bureau est global. À
  vérifier avec la façade virtuelle, en appuyant sur chaque touche d'appli depuis le mirror.
- En roulant, la croix redevient visible. Il n'est pas certain qu'elle reçoive les clics : l'élément
  `C_GUI_WebView` levé, même vide, pourrait les intercepter. Rien de grave, les touches de façade restent
  disponibles.
- Code ajouté sans FDE propre : si une exception C++ traversait `setZValue` pendant l'appel, le
  déroulement lirait le FDE de `do_test_Rosace_status` et ce serait faux. Qt n'en lève pas sur ce chemin.
  Risque jugé négligeable (même remarque que pour le HOOK du mirror).
- Le compagnon éventuel `this+0xd4` (`C_GUI_BaseWidget::setZOrder` @020a9ae4 le lève aussi) n'est pas
  déplacé. Pour la vue web, il est probablement nul (gabarit sans background2).

## 7. Suite proposée
1. Fusionner `croix.json` avec `bt_mirror_comodo.json`, puis lancer repack_smeg et slim_c4 (ce plan ne
   le fait pas).
2. QEMU :
   - appui long Internet : écran noir sans croix, RAM 0x0377d700 = MIRR ;
   - point d'arrêt 0x02889d10 : r3 = vue + 8, f1 = 1000 ;
   - « Aide interactive » : croix visible, z remis à 0 ;
   - touches Nav, Audio, Tél, Réglages, Clim, Voiture et comodo depuis le mirror : sortie ;
   - non-régression navigateur Internet (écran 4).
3. Voiture (à l'arrêt) : page Google en plein écran sans croix ; sortie par une touche de façade.
