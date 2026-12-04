# Internet pendant la lecture Streaming Bluetooth (A2DP) : analyse et plan

Firmware SMEG+ NAV 5.43.A.R2. Flux 1 = `NAV\AppBin\f_BigQuick.bin.dec` @0x01000000 ; flux 2 (module Internet)
= `NAV\AppBin\f_BigQuick_2.bin.dec` @0x04c00000 (offset fichier = adresse - base).
Analyse **en lecture seule** (2026-12-04) : décompilation existante `decomp\NAV_INTERNET`, `decomp\NAV`,
désassemblage capstone, thèmes HARMONY (`emu\gui\binxml.py`). Rien n'a été construit ni testé (ni QEMU ni voiture).

## Verdict
- **C'est une simple règle de l'IHM du module Internet (flux 2), pas une limite de la pile BT.** Le popup ne
  regarde pas l'état des profils BT. Il regarde seulement si la **source audio active** est « Streaming BT »
  (code source 0x1e600).
- **La fausse notice (mirror Waze) n'est PAS concernée.** L'appui long Internet et l'appui long comodo ouvrent
  l'écran notice 0x3e. Ce chemin ne fait aucun contrôle, et le module ignore exprès l'écran 0x3e
  (`IsZ1BrowserActive`). **Le mirror + la musique en streaming doivent donc marcher sans patch.** À confirmer en
  voiture.
- Le popup de la photo n'apparaît que sur le **vrai navigateur** : bouton « Navigateur » (widget 1000) de la page
  Internet ou du menu secondaire, ou passage de la source sur Streaming BT pendant que le navigateur est affiché.
- **Le popup prouve que PAN et A2DP sont connectés en même temps.** Le code ne l'affiche que si
  `isInternetProfileReady()` est vrai (PAN connecté) **et** si la source Streaming BT est active (§3).
- Patch proposé, seulement si on veut aussi le vrai navigateur pendant le streaming : **1 mot dans le flux 2**
  (`0x04cb46b8 409e013c -> 4800013c`). Attention : `repack_smeg.py` et `patchlab` ne savent patcher que le
  flux 1 (§5).

## 1. Textes et popup (Q1)
| Élément | Valeur | Preuve |
|---|---|---|
| Texte FR « Internet indisponible pendant lecture Streaming Bluetooth. Arrêter la lecture ? » | **ID 0x6ee (1774)**, offset 0x19a90 dans `gui_text_strings_FR.xml.bin` | Table (id, offset, longueur) dès 0x10 du fichier ; `strings_FR.json` |
| « Portail indisponible pendant lecture Streaming Bluetooth… » | ID 0x6de (1758) | **Orphelin** : n'apparaît dans aucune fenêtre des 4 thèmes (ELLIPTIC, CUBIC, GRAPHIC, H4) |
| « Ne plus poser la question. » | ID 0x6df (1759) | Orphelin lui aussi. Aucun `li` sur 0x6de, 0x6df ou 0x6ee ne correspond dans le code (2 faux positifs dans `Map::MapLord`) |
| Fenêtre qui affiche 0x6ee | **appli 8, fenêtre 0x21** (dans les 4 thèmes) | balayage des arbres de fenêtres HARMONY |
| Classe | `C_HMI_INET_POPUP_WebStopPlayingBT_QST_Z3` (flux 2) : InitScreenData @04ccdd44, Close @04ccdf2c, onClick @04ccdffc, vtable 0x058affb0 | symboles `abs_symbols` |
| Création | `C_HMI_INT_POPUP::Initialize` @04cd5f90 : popup **n° 0xc**, fenêtre 0x21, minuteur **30 000 ms**, rangé dans this+0x3c / 0xb4 / 0xb8 | décompilation |

Le texte vient du gabarit de la fenêtre 0x21 (thème). Le code ne le choisit pas : on ne gagne rien à toucher le texte.

### Ce qui déclenche le popup 0xc (flux 2, tout est dans le module Internet)
Indicateur **app+0x50e99** (`C_HMI_INT_APP_BASE`), qui veut dire « la source Streaming BT est active ». Il n'est écrit
qu'à un seul endroit :

`C_HMI_INT_APP_BASE::HandleDBusMessage`, message D-Bus **0xca** (le saut est en 0x04cae024 ; la branche, en
0x04cb4644, est hors du bloc principal vu par Ghidra) :
```
04cb4698..a4  bctrl C_BCM_HMI_AUDIO_CLIENT::Get_source(&src,&b1,&b2)   (flux 1 @025cc038)
04cb46ac  3d200001  lis  r9,1
04cb46b0  6129e600  ori  r9,r9,0xe600
04cb46b4  7f804800  cmpw cr7,r0,r9            ; src == 0x1e600 (Streaming BT) ?
04cb46b8  409e013c  bne  cr7,0x04cb47f4       ; <- PATCH proposé (non : effacer l'indicateur)
04cb46bc..d0         si app[0x50e99] != 0 -> fin
...                  spy « BT_AUDIO_SOURCE_MEDIA_ENABLE »
04cb47ac  38000001  li r0,1
04cb47b0  98090e99  stb r0,0xe99(r9)         ; app[0x50e99] = 1
04cb47b4..c4         IsZ1BrowserActive()
04cb47d4..ec         si vrai : openPopup(0xc,0)   (@04c95384)
04cb47f4..           branche « autre source » : si app[0x50e99] != 0 -> spy « …MEDIA_DISABLE », app[0x50e99] = 0
```
`GetActiveDeviceType` @04c8edec confirme la correspondance : 0x1e600 donne le type 3 (BT audio).

Lecteurs de l'indicateur (il n'y en a que 2, plus le gestionnaire ci-dessus) :
| Endroit | Condition | Effet |
|---|---|---|
| `C_HMI_INT_F1_Z0::HandleTouchEventOnNoPortalZ0` @04ca774c, widget 1000 | `isInternetProfileReady()` ; puis appel en cours (0x50e98) -> popup 0xd ; sinon si 0x50e99 -> **popup 0xc** ; sinon `openPanel(0x1f41)` (navigateur) | page d'accueil Internet |
| `C_HMI_INET_Secondary_Menu_Z1::GetNonStandardMenuItemFromWidget` @04cce818, widget 1000 | même logique | menu secondaire |
| `HandleDBusMessage` 0xca (ci-dessus) | la source passe sur Streaming BT pendant que `IsZ1BrowserActive()` est vrai | popup 0xc pendant la navigation |

`IsZ1BrowserActive` @04c95800 : `this[0x51328]==0 (pas en mode restreint/portail) && GetCurrentScreenID() != 0x3e`.
**L'écran notice 0x3e est exclu explicitement.**

## 2. Politique IHM ou limite réelle ? « Oui » et « Non » (Q2)
**Faits firmware :**
- **« Oui » (widget 1000)** : `DeactivatePopup`, puis `this[0x50]=1`, puis **`changeSourceAudioToTuner()`** @04c8ef70,
  qui envoie `CreateNotificationCommand(msg, appli 10 (audio), 0x16, 1, 0, 0)` : la source audio passe sur la radio.
  Ensuite, si `IsZ1BrowserActive()==0`, `openPanel(0x1f41)` (navigateur), sinon `RefreshCurrentMenuScreen`.
  **Aucune commande BT n'est envoyée** : ni déconnexion A2DP, ni AVRCP explicite dans ce code. A2DP reste connecté.
  Seule la source audio du SMEG change.
- **« Non »** (widget 0x5dc ou 0) : `DeactivatePopup` puis méthode virtuelle +4, qui mène à `Close()`.
  **Expiration au bout de 30 s** : passe aussi par `Close()`. `Close()` @04ccdf2c fait ceci quand on n'a pas répondu
  « Oui » (`this[0x50]==0`) et que `IsZ1BrowserActive()` est vrai : `closeBrowserMenu()` @04c8f32c, soit
  `C_HMI_MENU_MGR::CloseMenuTree(0)` + `C_HMI_POPUP::DeactivateAllPopup()`. **Internet est refusé : on sort de
  l'appli Internet** et la musique continue.
- **Pile BT (flux 1) :** le seul garde-fou lié au streaming est `C_BCM_BT_CONNECTION::IsDeviceSearchAvailable`
  @01836b48. Il refuse la **recherche d'appareils** (inquiry) quand `C_BCM_T2BF::IsStreamStarted()`, ce qui est une
  vraie contrainte radio. `IsStreamStarted` n'a pas d'autre appelant. `C_T2BF_PANMANAGER` (0x01710278..) et
  `C_BT_PROFILE_PAN` (0x0184c184..) ne citent ni A2DP ni l'audio. `C_BCM_BT_CONNECTION::Connect` accepte un masque
  combiné (4|2, cf. internet_auto_plan.md §1.1).
- Côté module Internet (`C_BCM_CON_Manager`), aucune règle liée à la source audio : `Get_source` n'est appelé que
  dans `GetActiveDeviceType` (requête JS du portail) et dans le gestionnaire 0xca.

**Conclusion :** c'est une **politique IHM**, que l'on peut patcher. Ce n'est pas une exclusion de profils. Raison
probable (hypothèse, rien ne la documente) : DUN/PPP sur les téléphones de 2012-2013, et débit radio partagé avec
A2DP (voir les risques, §6).

## 3. Interaction avec P2 et indices de cohabitation PAN + A2DP (Q3)
- **P2 (0x027fedf4 `li r0,2 -> li r0,6`) n'entre pas en conflit.** P2 agit sur la **connexion des profils**
  (liste BCM [Internet, A2DP]). Le popup dépend de la **source audio active**, pas des profils. Aucun code
  n'empêche de connecter PAN quand A2DP est connecté ou joue, ni l'inverse.
- Effet combiné prévisible : au démarrage, PAN et A2DP se connectent (P2). Si la dernière source était Streaming BT,
  le signal 0xca met app[0x50e99]=1. Le mirror par la notice n'en est pas gêné. Le vrai navigateur, lui, demandera
  la question (sans patch F2).
- **Indices que PAN + A2DP simultanés marchent :**
  1. **La photo elle-même** (fort) : le popup 0xc n'est atteint que si `isInternetProfileReady()` est vrai. Sinon,
     c'est le popup 4 « pas de connexion » qui s'affiche. Cette fonction (@04c8c2f8) vaut `fullWeb &&
     (PAN connecté [0x51398] || (DUN [0x51397] && état 2))`. Avec un Android, c'est donc PAN. Le PAN était bien
     connecté alors que la source Streaming BT était active.
     Réserve : l'indicateur 0x51398 vient des signaux BT_PROFILE_CONNECTED/DISCONNECTED. S'il était périmé, ce
     serait un bug, et rien ne le laisse penser.
  2. Le firmware prévoit les deux ensemble. Texte 0x75 « Profils Streaming et Internet déconnectés » ; la popup de
     choix des profils permet de cocher Streaming + Internet ; masque BCM 6 accepté.
  3. Le mirror a déjà été affiché en voiture (Google, puis la page MJPEG). L'état de la musique à ce moment-là est
     inconnu.
- **Non prouvé** : que le son reste propre quand le débit MJPEG est fort (§6).

## 4. Chemin « appui long Internet / comodo long -> notice mirror » (Q4)
**Il ne passe PAS par ce contrôle.**
- EGG2 envoie `CreateNotificationCommand(8, 0x35, 0x16)`. Ensuite, `C_HMI_INT_APP_BASE::HandleSystemMessage`
  (« INT_OPEN_HELP_MENU ») appelle `openPanel(0x1f4e, 8, 0)` **sans condition** sur 0x50e99, 0x50e98 ni
  `isInternetProfileReady`. Seule exception : le portail (0x51390 / 0x5132a), avec `destroyZ0BrowserWidget`.
- Une fois la notice affichée (écran 0x3e), `IsZ1BrowserActive()` renvoie 0. Changer la source vers Streaming BT
  **n'ouvre donc pas** le popup 0xc. Un appel entrant n'ouvre pas non plus le popup 0xd (même test), et `Close()`
  ne ferme rien.
- La seule règle qui reste sur la notice est le verrou de vitesse (vue retirée en roulant, voulu, cf. mirror_plan §4).
- **À vérifier en voiture** : streaming en cours, appui long Internet, puis Waze affiché et son continu ; ensuite,
  changer de source pendant que la notice est affichée.

## 5. Patch minimal proposé (optionnel : seulement pour le VRAI navigateur)
Pour Waze + musique, **aucun patch n'est nécessaire** (§4). Si l'on veut aussi le navigateur Internet normal pendant
le streaming, un seul mot suffit dans le **flux 2** :

| Adresse | Offset dans `f_BigQuick_2.bin.dec` | Orig | New | Asm |
|---|---|---|---|---|
| **0x04cb46b8** | 0x000b46b8 | `409e013c` | `4800013c` | `bne cr7,0x04cb47f4` -> `b 0x04cb47f4` |

- Octets d'origine **vérifiés** dans le `.dec`. Le motif `6129e600 7f804800 409e013c` est **unique** dans le flux 2.
  Le flux 2 extrait est identique au flux zlib de `f_BigQuick.bin`.
- Effet : sur le signal 0xca, on prend toujours la branche « autre source ». app[0x50e99] reste donc à 0 (ou est remis
  à 0), et ni le spy ENABLE ni le popup ne sont produits. Les deux boutons « Navigateur » vont tout droit à
  `openPanel(0x1f41)`. Le popup 0xd (appel en cours) et le popup 4 (pas de connexion) ne changent pas. La source
  audio n'est plus changée vers la radio.
- **Aucun chevauchement** avec `emu/patches/c4_complet_2026-12-04b.json` : ses 22 patchs sont tous dans le flux 1
  (adresse max 0x02f47b50 < 0x04c00000).
- Écarté : modifier `C_BCM_HMI_AUDIO_CLIENT::Get_source` (flux 1 @025cc038), parce que toutes les applis
  l'utilisent. Écarté aussi : accrocher `C_HMI_POPUP::ActivatePopup` @02732a80 dans le flux 1 pour le popup 0xc.
  Il faudrait refaire `openPanel(0x1f41)` à la main depuis le flux 1, ce qui est fragile.

**Pré-requis outils (non fait, à développer et valider) :**
1. `repack_smeg.py` garde aujourd'hui le flux 2 **octet pour octet** et s'arrête si le flux 2 a changé. Pour ce patch,
   il faut aussi :
   - recompresser le flux 2 ;
   - écrire `w[13]` (= taille du bloc du flux 2 ; d'origine 0x3b57a0 = 0x08 + zlib + 2 octets) et recalculer
     `w[14] = somme(w[9..13])` ;
   - mettre à jour la cascade de CRC (déjà gérée).
2. Les 2 octets qui suivent chaque flux zlib (flux 1 d'origine : `be9f` ; flux 2 : `6794`) pourraient être une somme
   de contrôle. Pour le flux 1, repack les remplace déjà par des zéros, et le paquet démarre en voiture : ils ne sont
   donc pas contrôlés pour le flux 1. **Pour le flux 2 (chargé par `load_MetaPostponed` de ssm_boot), c'est à
   vérifier avant de flasher.**
3. `patchlab.Firmware` ne charge que le flux 1. Le JSON ci-dessous a donc besoin d'un champ `stream: 2` que les
   outils ne connaissent pas encore.
4. Test QEMU : la vue web est noire, mais on peut contrôler par gdb que 0x04cb46b8 est bien patché en RAM. On peut
   aussi provoquer le signal 0xca si le banc simule la source BT ; sinon, il faut tester en voiture.

```json
{
  "name": "internet_pendant_streaming_bt",
  "description": "Navigateur Internet autorisé pendant la source Streaming BT (supprime le popup 0xc / texte 0x6ee). FLUX 2.",
  "firmware": "NAV 5.43.A.R2",
  "stream": 2,
  "base": "0x04c00000",
  "file": "SMEG_PLUS_UPG/NAV/AppBin/f_BigQuick_2.bin.dec",
  "patches": [
    { "addr": "0x04cb46b8", "file_offset": "0x000b46b8", "orig": "409e013c", "new": "4800013c",
      "asm": "b 0x04cb47f4",
      "comment": "HandleDBusMessage 0xca : ne jamais marquer la source Streaming BT (app+0x50e99) -> pas de popup WebStopPlayingBT" }
  ]
}
```

## 6. Risques (streaming + PAN, profil BT agressif 800/250)
| Risque | Évaluation |
|---|---|
| Débit radio partagé | **Hypothèse** (ordres de grandeur, non mesurés). A2DP SBC « haute qualité » demande environ 330 kbit/s. Une liaison BR/EDR utile en PAN donne en pratique 1 à 2 Mbit/s. Une image JPEG 800x480 de Waze pèse environ 30 à 60 Ko, donc 10 i/s ≈ 2,4 à 4,8 Mbit/s. Le flux sera limité par TCP (moins d'images par seconde) et prendra du temps d'antenne à l'A2DP. |
| Coupures audio | Avec la file PCM réduite à **800/250 ms**, un trou de plus de 250 ms dans l'arrivée des paquets A2DP vide la file : coupure. Le profil 1500/500 est validé sans coupure en voiture, mais sans PAN chargé. Si on entend des coupures pendant le mirror, revenir à 1500/500 (patch `bt_latence_moderee`) ou baisser la cadence et la qualité JPEG de SmegMirror. |
| Ordonnancement côté téléphone | Android gère A2DP + PAN NAP en même temps (cas courant). Le comportement de HyperOS sous charge n'est pas vérifié. |
| Patch F2 (navigateur) | Le code est sûr (un saut). Le risque est dans l'outil : premier repack avec un flux 2 modifié (§5). |
| « Oui » d'origine | Ne coupe pas A2DP : il passe la source sur la radio. Le téléphone met probablement la lecture en pause (AVRCP), mais ce n'est **pas vérifié**. |
| Appel pendant la navigation | Le popup 0xd est inchangé et voulu. Sur la notice, il n'apparaît pas. |

## 7. Certain / hypothèse
- **Certain (code, octets)** :
  - ID texte 0x6ee, fenêtre (8, 0x21), popup 0xc ;
  - les 3 déclencheurs basés sur app[0x50e99] ;
  - l'écran 0x3e est exclu par `IsZ1BrowserActive` ;
  - le chemin notice (0x35 -> `openPanel(0x1f4e)`) n'a pas de contrôle ;
  - Oui = `changeSourceAudioToTuner` + navigateur, Non/30 s = `closeBrowserMenu` ;
  - la pile BT ne bloque que la recherche d'appareils pendant le streaming ;
  - octets `409e013c` à 0x04cb46b8 (motif unique).
- **Déduit** : le PAN était connecté en même temps que la source BT lors de la photo (condition du popup).
- **Hypothèses** : la raison du choix PSA ; le comportement du téléphone sur « Oui » ; les débits et coupures audio
  sous charge MJPEG ; la tolérance de ssm_boot aux 2 octets qui suivent le flux 2.

## 8. Prochaines étapes
1. Voiture (à l'arrêt) : musique en streaming BT, appui long Internet (ou comodo), puis Waze. Vérifier que le son
   continue et noter les coupures. Recommencer avec un changement de source pendant le mirror.
2. En cas de coupures : profil 1500/500, ou cadence et qualité JPEG plus basses dans SmegMirror.
3. Seulement si l'on veut le vrai navigateur pendant le streaming : étendre `repack_smeg.py` au flux 2 (§5), vérifier
   ssm_boot `load_MetaPostponed`, puis appliquer F2.
