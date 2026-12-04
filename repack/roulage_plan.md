# Verrou « en roulant » de l'écran notice en mode mirror : analyse et patch proposé

Firmware NAV 5.43.A.R2. Analyse en lecture seule du 2026-12-04. **Aucun paquet construit, rien n'est testé
dans QEMU ni dans la voiture.** À lire après `mirror_plan.md` et `croix_plan.md`.

## Verdict
- L'état « roulant » est **calculé dans le flux 2** (serveur navigateur) à partir de la vitesse. Il arrive
  dans l'appli Internet par le **flux 1** (client D-Bus) et finit dans **un seul octet**, `app+0x50df4`
  (`C_HMI_INT_APP_BASE`). Toutes les décisions de verrouillage de l'écran notice (0x3e) lisent cet octet
  **dans le flux 2**.
- Le chemin qui **cache** la vue web en roulant est unique : `SetScreenProperties` @04cd3c48, branche
  « roulant ». Elle fait `embedUserGuideWebView(false)` puis `HideWidget(0x3e,1000,true)` (le message).
  Trois autres endroits **refusent de la remontrer** tant que l'octet vaut 1.
- `repack_smeg.py` ne sait patcher que le flux 1 : il garde le flux 2 octet pour octet. Le patch proposé
  reste donc **dans le flux 1**. Il intercepte les deux messages vers l'écran au moment où le flux 2 les
  fabrique. Ces deux fonctions (`C_HMI_ToVideoMessage::CreateEmbeddedWebView` et `CreateUpdateShowData`)
  sont dans le flux 1.
  - **H1 (indispensable)** : si l'appel vient de la branche « roulant » de SetScreenProperties (adresse de
    retour vérifiée), que l'écran est 0x3e de l'appli 8, que le drapeau vaut `MIRR` et que la 1re page est
    chargée, alors `show=false` devient `show=true`. La vue reste affichée en roulant et réapparaît après
    un popup ou un appel.
  - **H2 (optionnel)** : le message « interdit en roulant » (widget 1000) reste caché si `MIRR`.
- La vraie notice (drapeau ≠ `MIRR`), le navigateur Internet complet (écran 4) et ses propres verrous ne
  changent pas.
- Limite connue : un mirror **ouvert en roulant** reste noir jusqu'à l'arrêt ou jusqu'au prochain
  rafraîchissement de l'écran (voir §5). Pour l'éviter, il faudrait patcher le flux 2.

## 1. D'où vient l'état « roulant » (faits firmware)

| Étape | Où | Ce qui se passe |
|---|---|---|
| Vitesse | flux 2 `DBus::C_BCM_BRO_DBusClients::CheckInstSpeed` @04c0b498, appelé par le cas 0x21 de la boucle de requêtes (@04c13xxx, avec GetCurrentCoordinates et CheckInstTripData) | D-Bus `com.MM.Audio GetInstSpeed` -> vitesse (u16). Si elle change : `this+0x328` = 1 quand vitesse > max(seuil+2, 0) ; repasse à 0 quand vitesse <= max(seuil−2, 0). |
| Seuil | flux 2 `GetSpeedInternetLock` @04c0ffec | `com.MM.user_profile getInt("configuration.internet.Speed_Internet_Lock")` -> `this+0x74`. Valeur 1 dans up_config (`mirror_plan.md` §4), donc verrou au-dessus de 3 km/h et déverrouillage à 0 km/h. Écrit aussi par `C_RDBLID_2010_B5` (flux 1, télécodage : hypothèse sur l'origine réelle). |
| Lecture | flux 2 `ReadDrivingState` @04c09ff8 | `*b = this[0x328]` |
| Signal | flux 2 `Manager::C_BCM_BRO_Manager::ManageInstSpeedChanged` @04c1bc90 | si l'état change (`this+0x37c`) -> `DBUSSignal_DrivingStateChanged(bool)` (D-Bus com.MM.Browser) |
| Réception, flux 1 | `C_BCM_BROWSER_CLIENT::DBUSSignal_DrivingStateChanged` @027880e8 -> `C_BCM_HMI_BROWSER_CLIENT::DBUSSignal_DrivingStateChanged` @02788b94 | message HMI **0xaf3** (bool) envoyé à l'appli Internet |
| Lecture synchrone, flux 1 | `C_BCM_HMI_BROWSER_CLIENT::DBUS_ReadDrivingState` @0278b454 | appelée à l'init par `InitJavascriptInterface` @04c91818 et `GetBrowserData` @04c93ed8, écrit directement `app+0x50df4` |
| Mémorisation, flux 2 | `C_HMI_INT_APP_BASE::HandleDBusMessage` @04cadeac, cas 0xaf3 | `C_HMI_DBusMessage::GetParam` @026efa88 (flux 1) -> `app+0x50df4` = (val ≠ 0) ; puis rafraîchissement de l'écran 0x3e ou 4 ; puis `CreateLoadDrivingState` @026f4118 vers le navigateur |

## 2. Toutes les branches de verrouillage de l'écran 0x3e (flux 2)

| # | Fonction | Condition | Effet en roulant |
|---|---|---|---|
| V1 | `C_HMI_INET_UserGuide_BSC_Z1::SetScreenProperties` @04cd3c48, test @04cd3d84 (`lbz r0,0xdf4(r9)` après `addis r9,r9,5`) / `beq` @04cd3d90 | octet ≠ 0 | `embedUserGuideWebView(false)` (bctrl @04cd3db0, **retour 0x04cd3db4**) puis `HideWidget(0x3e,1000,true)` (retour 0x04cd3ddc). À l'arrêt : `HideWidget(0x3e,1000,false)` seulement. **Seul endroit qui cache la vue à cause du roulage.** |
| V2 | `HandleInternetEventMessage` @04ca863c, événement 0x22 (page chargée), écran 0x3e | `!0x51329 && !0x50df4` | pas d'`embedUserGuideWebView(true)` : la page chargée en roulant n'est pas montrée |
| V3 | `HandleSystemMessage` @04cacbc4, MENU_RESUME (0x12/0x15), écran 0x3e | `0x5132b && !0x50df4 && !0x51329` | pas de réaffichage après un popup ou un appel, puis `RefreshCurrentMenuScreen` (repasse par V1) |
| V4 | `HandleDBusMessage` cas 0xaf3, écran 0x3e | idem V3 | au passage à l'arrêt : `embedUserGuideWebView(true)` ; au passage en roulant : seulement `RefreshCurrentMenuScreen`, qui repasse par V1 |

Masquages **sans rapport avec la vitesse**, qu'il ne faut pas toucher :
- `EndScreenOperations` @04cd3a4c (sortie de l'écran) ;
- MENU_SUSPEND dans `HandleSystemMessage` (popup ou changement d'appli).

Ces deux chemins font `embedUserGuideWebView(false)`. Sans ce `false`, le `QGraphicsProxyWidget` de l'écran
garderait la `QWebView` partagée (`C_GUI_InternetManager`) et pourrait la détruire avec lui. Un patch
« ignorer tous les false » est donc **dangereux**.

Champs de l'appli (`C_HMI_INT_APP_BASE`) :
- `0x50df4` : roulant ;
- `0x51329` : dernier état `show` envoyé ;
- `0x5132b` : 1re page chargée. Remis à 0 par `EndScreenOperations` de la notice et du navigateur, et par
  `destroyZ0BrowserWidget`.

Côté flux 1, `C_GUI_WebView::processMessage` @021321f8 (champ 0x23) ne fait qu'appliquer `show` : hide
plus `setWidget(0)`, ou `getWebView` plus `setGeometry`, `setWidget` et `show`. Il **ne connaît pas** la
vitesse. Si `getWebView` renvoie un pointeur nul, il ne fait rien, sans plantage.

## 3. Verrou du navigateur Internet générique (écran 4) : il existe, on n'y touche pas
- `C_HMI_INET_BrowserMenu_BSC_Z1::SetScreenProperties` @04cb8290 : en roulant,
  `embedWebView(false,…)`, `HideWidget(4,1000,true)` (message), `HideWidget(4,0x2134,true)` et
  `HideWidget(4,0x1d4c,false)`.
- Les boutons Précédent/Suivant sont désactivés (`setBack/ForwardHistoryEnabled`), et l'état 0x510e8
  passe de 2/3 à 4/5 dans `EndScreenOperations`.
- La barre de progression n'est mise à jour qu'à l'arrêt (événement 0x28).
- JavaScript : `CreateLoadDrivingState` -> `C_Addon_BrowserWrapper::loadDrivingState` @04d1bc10 ->
  `Car.setDrivingState`, seulement si le pont JS existe (mode RESTRICTED du navigateur). Le mode notice
  (`createWebPage(2)`, voir `mirror_plan.md` §2) n'a pas de pont JS. **Aucun verrou réseau ni moteur** n'a
  été trouvé côté QtWebKit.
- H1 et H2 testent l'écran 0x3e : l'écran 4 n'est jamais concerné, même si `MIRR` est resté posé.

## 4. Options classées

| # | Option | Effet | Risque |
|---|---|---|---|
| **A (retenue)** | Flux 1 : H1 (+ H2 en option), voir §5 | Vue gardée et réaffichée en roulant, en mirror seulement | Faible : 2 ou 4 entrées, zone morte déjà validée, aucun appel de fonction dans les caves |
| B | Flux 1 : forcer à 0 le booléen de `DBUSSignal_DrivingStateChanged` @02788b94 et de `DBUS_ReadDrivingState` @0278b454 si `MIRR` | Tout marche aussi pour « ouvert en roulant » | **Lève aussi le verrou du navigateur complet** tant que `MIRR` reste posé (jusqu'à « Aide interactive »). Valeur périmée quand le drapeau change. Rejetée (consigne : autres écrans intacts). |
| C | Flux 2 : dans SetScreenProperties (@04cd3d78..04cd3d90) et aux portes V2, V3 et V4, ajouter `&& FLAG != MIRR` | Solution complète, ouverture en roulant comprise | Il faut **étendre repack_smeg.py** au flux 2 : recompression, mot d'en-tête 13 (= 0x3b57a0 = longueur du flux 2 comprimé, octet 0x08 compris), somme du mot 14. C'est la même méthode que pour le flux 1, mais jamais testée. Il faut aussi des caves dans le flux 2, car 7 instructions ne suffisent pas pour le test MIRR. |
| D | Seuil `Speed_Internet_Lock` (up_config / télécodage) | Plus de verrou du tout | Global, touche aussi le navigateur. Sans condition. Rejetée. |

## 5. Patch A (octets vérifiés dans `f_BigQuick.bin.dec` d'origine, base 0x01000000)

Il est à fusionner avec `emu/patches/c4_complet_2026-12-04b.json`, qui contient déjà la croix
(z+1000). La croix est nécessaire pour que la vue passe aussi devant le message si H2 n'est pas pris.

| Adresse | Avant | Après | Rôle |
|---|---|---|---|
| 0x02712e90 | `9421ffc0` (`stwu r1,-0x40(r1)`) | `48176e90` (`b 0x02889d20`) | entrée de `C_HMI_ToVideoMessage::CreateEmbeddedWebView` -> H1. Seuls appelants : `embedUserGuideWebView` @04c8f7f4 et `embedWebView` @04c8f9a8 (flux 2). Aucun appelant dans le flux 1. |
| 0x02889d20 (92 o) | `2f800000419e0050801f0008…3869ac84` (dans `do_test_Rosace_status`) | voir JSON | H1 |
| 0x02714988 | `9421ffc0` | `481753f4` (`b 0x02889d7c`) | **optionnel** : entrée de `CreateUpdateShowData` -> H2. Il y a environ 330 appelants dans le flux 1 et 1 dans le flux 2 (`HideWidget` @04cdc058). |
| 0x02889d7c (72 o) | `3d200103392946c8…3929 7d80` | voir JSON | H2 (optionnel) |

### H1 (désassemblé)
```
02889d20 cmpwi cr7,r4,0x3e ; bne O1          ; écran 0x3e
02889d28 cmpwi cr7,r5,8    ; bne O1          ; appli 8 (embedWebView passe 4 ou 1 : jamais pris)
02889d30 lwz   r11,0x164(r1)                 ; LR sauvé par embedUserGuideWebView (cadre 0x160, r31=r1)
02889d34 lis/ori r12,0x04cd3db4 ; cmpw ; bne O1   ; appel = branche « roulant » de SetScreenProperties
02889d44 lis r11,0x378 ; lwz r11,-0x2900(r11)     ; drapeau 0x0377d700
02889d4c lis/ori r12,'MIRR' ; cmpw ; bne O1
02889d5c lwz r11,0x138(r1) ; addis r11,r11,5 ; lbz r11,0x132b(r11)   ; app->isFirstPageLoaded
02889d68 cmpwi cr7,r11,0 ; beq O1
02889d70 li    r7,1                          ; show = true
02889d74 O1: stwu r1,-0x40(r1) ; b 0x02712e94 ; instruction d'origine déplacée, reprise
```
- `this` (app) est rangé par `embedUserGuideWebView` en `0x138(r31)` (@04c8f7a8). Son LR est en
  `0x164(r1)` (@04c8f798). À l'entrée de CreateEmbeddedWebView, r1 est encore le cadre de l'appelant.
- `embedUserGuideWebView` mémorise ensuite `0x51329 = 1` : les portes V2, V3 et V4 restent cohérentes
  (la vue est considérée comme affichée).
- Si `0x5132b = 0` (1re page pas encore chargée, en pratique à l'ouverture en roulant), on laisse
  `false`. Une vue montrée avant que la page existe risquerait un `getWebView` nul avec `0x51329 = 1`
  bloqué, donc un écran noir même après l'arrêt. C'est le comportement d'origine.

### H2 (désassemblé, optionnel)
```
02889d7c mflr r11 ; lis/ori r12,0x04cdc068 ; cmpw ; bne O2   ; appelant = C_HMI_INT_Screen::HideWidget (flux 2)
02889d90 cmpwi cr7,r4,0x3e ; bne O2
02889d98 cmpwi cr7,r6,0x3e8 ; bne O2                         ; widget 1000 (message)
02889da0 drapeau == 'MIRR' ? sinon O2
02889db8 li r7,0                                             ; valeur de la branche « à l'arrêt »
02889dbc O2: stwu r1,-0x40(r1) ; b 0x0271498c
```
- Le booléen passé à `HideWidget` vaut `true` en roulant (message visible) et `false` à l'arrêt (relu
  @04cd3dc8 et @04cd3df4). H2 impose la valeur d'arrêt, sans dépendre du sens exact du champ.
- La notice d'origine ne passe `HideWidget(0x3e,1000,…)` que dans SetScreenProperties. Aucun autre appel
  `HideWidget` sur l'écran 0x3e n'existe dans le flux 2.

### Règles respectées
- Les caves sont des **feuilles** : aucun appel. Elles n'utilisent que r7, r11, r12, cr7 et LR (lu
  seulement), tous volatils à l'entrée d'une fonction.
- Le cadre est créé par la cave avec l'instruction d'origine, puis l'exécution reprend à +4. Le FDE de la
  fonction d'origine reste valable dès 0x…94/0x…8c.
- Zones utilisées : `do_test_Rosace_status`, 0x02889d20..0x02889dc4. Elles suivent immédiatement la CAVE
  croix (0x02889ca0..0x02889d20, constantes comprises) et restent dans la zone morte
  0x028899e4..0x0288a038, déjà vérifiée sans référence (`mirror_plan.md` §8).

### Zones déjà occupées (`c4_complet_2026-12-04b.json`, 22 entrées) — pas de chevauchement (vérifié par script)
| Zone | Occupant |
|---|---|
| 0x028899e4..0x02889b44 | URL de repli (54 o écrits, 175 caractères maximum réservés) |
| 0x02889b44..0x02889b60 | STUB « Aide interactive » |
| 0x02889b60..0x02889ca0 | **libre** (320 o) |
| 0x02889ca0..0x02889d20 | CAVE croix (+ 1000.0f / 500.0f) |
| **0x02889d20..0x02889dc4** | **H1 + H2 (ce plan)** |
| 0x02889dc4..0x02889e00 | **libre** (60 o) |
| 0x02889e00..0x02889f28 | BUILD (passerelle) |
| 0x02889f28..0x02889f5c | libre (52 o) |
| 0x02889f5c..0x0288a014 | HOOK CreateLoadURL v3 |
| 0x02497a78..0x02497b00, 0x02497b00 (12 o), 0x02497b0c (16 o), 0x02497b50 (68 o) | EGG2, KIM P2, COMODO-LONG |
| 0x01826638, 0x0182664c, 0x02f47b50/5c, 0x02f479b4, 0x0249f2d4, 0x0249c48c, 0x0249d2cc, 0x024f9fe8 (36 o), 0x02521dc8, 0x026f3cf4, 0x021326f8, 0x027fedf4 | crochets ponctuels |

### Émulation unicorn (H1 et H2 seuls) : 15 cas, tous conformes
À chaque fois : arrêt en 0x02712e94 ou 0x0271498c, cadre de 0x40 avec chaînage correct, r3 à r6, r31 et
LR intacts.
| Cas | r7 obtenu |
|---|---|
| H1 roulant, MIRR, page chargée | 1 (vue gardée) |
| H1 roulant, MIRR, page non chargée | 0 (comme l'origine) |
| H1 roulant, drapeau 0 (vraie notice) / autre valeur | 0 |
| H1 appel depuis EndScreenOperations / MENU_SUSPEND (autre LR) | 0 |
| H1 show déjà true | 1 |
| H1 navigateur écran 4 / écran 1 | inchangé |
| H2 widget 1000, écran 0x3e, MIRR, vrai -> | 0 |
| H2 vraie notice / widget 500 / écran 4 / même arguments depuis le flux 1 | inchangé |

Script : `repack/patch_roulage.py` (génère
`roulage.json` et contrôle les octets, le chevauchement et unicorn).

## 5 bis. Résultat QEMU (2026-12-04, paquet `c4_complet_2026-12-04c.json` = 04b + H1, H2 non retenu)
- Roulage simulé : vitesse forcée à 50 km/h dans `CheckInstSpeed` (r9 en 0x04c0b5e0, gdb, RAM émulée seulement),
  script `emu/wsl/roulage2.py`, chaîne `emu/wsl/enchainer_1204c.sh`.
- Mirror ouvert à l'arrêt puis roulage : H1 pris, la vue reste affichée, ni croix ni message ; retour à l'arrêt OK.
- Vraie notice (sans `MIRR`) en roulant : « Notice interdite en roulant » (verrou d'origine conservé).
- Non-régression touches (Internet relâchement, appuis longs Internet / comodo, Réglages) identique au 04b.
- Non testé : voiture réelle, mirror ouvert en roulant (limite connue, reste verrouillé).

## 6. Comportement attendu avec le patch (mirror, `MIRR` posé)

| Situation | Origine | Avec H1 (+H2) |
|---|---|---|
| Mirror affiché, on démarre | 0xaf3(1) -> V1 : vue retirée et message affiché | V1 -> H1 : `show=true` (vue gardée). H2 : message caché. |
| Appel ou popup en roulant, puis retour | SUSPEND cache la vue ; RESUME bloqué par V3 ; refresh -> V1 cache | SUSPEND cache (inchangé, sûr) ; refresh -> V1 -> H1 : vue réaffichée |
| Changement d'appli puis retour à Internet en roulant | idem | idem : réaffichée |
| On s'arrête | V4 réaffiche | V4 : `0x51329` vaut déjà 1, donc rien ; la vue est déjà là |
| Mirror **ouvert en roulant** | vue jamais montrée avant l'arrêt | **inchangé** : noir (et message caché si H2) jusqu'à l'arrêt ou jusqu'au prochain rafraîchissement (popup, ou peut-être un 2e appui long : à vérifier) |
| Vraie notice (« Aide interactive », drapeau 0) | verrou | verrou inchangé |
| Navigateur Internet (écran 4) | verrou | verrou inchangé |

## 7. Certain / hypothèses
**Certain (code lu, octets relus, unicorn) :**
- Chaîne vitesse -> `this+0x328` -> signal 0xaf3 / lecture -> `app+0x50df4`.
- Les branches V1 à V4 ; le seul masquage dû au roulage est V1.
- Adresses de retour 0x04cd3db4 et 0x04cdc068, disposition du cadre d'`embedUserGuideWebView`.
- Les appelants de CreateEmbeddedWebView ; les octets d'origine ; l'absence de chevauchement.
- Le comportement des caves.

**Hypothèses (à valider) :**
- Montrer la vue pendant qu'un popup est encore affiché : un 0xaf3 pendant un appel provoque un refresh,
  donc H1 et la vue sont montrés sous le popup. Probablement sans gravité, car le popup est dans une
  couche au-dessus, mais non vérifié.
- Ouverture en roulant : qu'un rafraîchissement ultérieur (2e appui long, popup) suffise à faire
  apparaître la vue.
- Sens exact du booléen de `CreateUpdateShowData` : sans importance, H2 recopie la valeur « arrêt ».
- La sécurité routière est sous la responsabilité de l'utilisateur. Le verrou d'origine reste actif pour
  la vraie notice et le navigateur.

## 8. Tests proposés (QEMU, sans vitesse réelle)
1. Paquet : `c4_complet_2026-12-04b.json` + les entrées H1 (et H2), puis repack_smeg et slim_c4.
2. Simuler le roulage sans vitesse, avec gdb (stub QEMU) :
   - point d'arrêt 0x04cd3d88 (après `lbz r0,0xdf4(r9)`), mettre r0=1 : on force la branche V1 ;
   - ou écrire 1 dans l'octet `app+0x50df4` (app = r3 à l'entrée de 0x04c8f790), puis provoquer un
     refresh.
3. Contrôles :
   - mirror (appui long) puis branche forcée : points d'arrêt 0x02889d70 (H1 pris) et 0x02712e94 avec
     r7=1 ;
   - H2 : 0x02889db8, puis r7=0 en 0x0271498c ;
   - écran : la vue reste, pas de message.
4. Non-régressions :
   - « Aide interactive » avec branche forcée : r7=0, le message s'affiche (verrou d'origine) ;
   - navigateur écran 4 : rien ne change ;
   - sortie par les touches de façade : `EndScreenOperations` cache toujours la vue (H1 non pris) ;
   - démarrage normal (CreateUpdateShowData est appelée partout dans l'IHM).
5. Voiture : mirror affiché à l'arrêt, puis on roule. La vue Waze doit rester, sans le message
   « Notice interdite en roulant » (photo 17:47:13 du 03/12 = verrou d'origine). Puis appel entrant en
   roulant : la vue doit revenir après l'appel.

## 9. JSON proposé (format addr/orig/new de `emu/patches`)
```json
{"name": "roulage_mirror", "patches": [
 {"addr": "0x02712e90", "orig": "9421ffc0", "new": "48176e90",
  "comment": "CreateEmbeddedWebView : stwu -> b H1 (verrou roulant mirror)"},
 {"addr": "0x02889d20",
  "orig": "2f800000419e0050801f0008393f000c7c0303787d244b783d20026b3929e49c7d2903a64e8004217c601b782f800000419e00403d2003303869ac4c3d200103392946c87d2903a64cc631824e800421480000203d2003303869ac84",
  "new":  "2f84003e409e00502f850008409e0048816101643d8004cd618c3db47f8b6000409e00343d600378816bd7003d804d49618c52527f8b6000409e001c816101383d6b0005896b132b2f8b0000419e000838e000019421ffc04be8911c",
  "comment": "H1 : ecran 0x3e, appli 8, LR appelant 0x04cd3db4, MIRR, app+0x5132b -> show=true"},
 {"addr": "0x02714988", "orig": "9421ffc0", "new": "481753f4",
  "comment": "OPTIONNEL CreateUpdateShowData : stwu -> b H2"},
 {"addr": "0x02889d7c",
  "orig": "3d200103392946c87d2903a64cc631824e800421381f000c7c0303783d20027139297d807d2903a64e8004214800003c907f013883bf0138381f000c7c0303783d20027139297d80",
  "new":  "7d6802a63d8004cd618cc0687f8b6000409e00302f84003e409e00282f8603e8409e00203d600378816bd7003d804d49618c52527f8b6000409e000838e000009421ffc04be8abcc",
  "comment": "OPTIONNEL H2 : LR 0x04cdc068 (HideWidget), ecran 0x3e, widget 1000, MIRR -> booleen 0"}
]}
```
