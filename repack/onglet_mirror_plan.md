# Onglet mirror : le mirror doit se comporter comme l'onglet Internet (2026-12-06)

Firmware SMEG+ 5.43.A.R2, NAV. Flux 1 : `f_BigQuick.bin.dec`, base 0x01000000. Flux 2 : `f_BigQuick_2.bin.dec`, base 0x04c00000.
Point de départ : `emu/patches/c4_complet_2026-12-04c.json` (24 entrées).

- Générateur : `repack/patch_onglet_mirror.py`. Il lit le firmware sans le modifier, assemble le code avec keystone, vérifie les octets d'origine et l'absence de chevauchement, puis lance 23 tests unicorn.
- Sortie : `emu/patches/c4_complet_2026-12-06.json` (26 entrées). C'est le 04c avec 4 entrées modifiées et 2 entrées ajoutées. Toutes les entrées sont dans le flux 1.

| Point | État | Flux |
|---|---|---|
| B1 touche inversée (court = mirror, long = Internet) | prêt | 1 |
| B2a retour au mirror après la marche arrière (carrousel = 4) | prêt, mais une hypothèse reste à vérifier | 1 |
| B2b plus de « Notice interdite » après Température, ouverture en roulant | prêt (H1''), à valider dans QEMU | 1 |
| B4a demande du PAN quand HFP ou A2DP se connecte (P3) | prêt | 1 |
| B4b demande du PAN à l'ouverture du mirror | prêt | 1 |
| B5 tactile en roulant | cause non trouvée : diagnostic QEMU d'abord | 1 ou 2 |
| Option C (porte de roulage côté appli Internet) | documentée, non faite | 2 |

---

## B1 : touche Internet inversée

La table KIM_15 est à 0x02f47ab0. L'index vaut cmd − 0x3d5, et la cible vaut 0x02f47ab0 + mot signé.

- `fe595450` saute vers 0x014dcf00, le code Internet d'origine : FctCondition, touche 'F' / 0x64ca, DarkWakeUP.
- `ff550050` saute vers 0x02497b00, le stub mirror du 04c : `li r4,0x64d1 ; li r5,0x48 ; b 0x014dcd74`, qui mène à EGG2.
- `fe59526c` mène au cas par défaut.

| Adresse | Cas | Origine | 04c | 06 |
|---|---|---|---|---|
| 0x02f47b50 | 0x3fd, état 1 (appui) | fe595450 | fe59526c | fe59526c |
| 0x02f47b54 | 0x3fe, état 2 (relâchement court) | fe59526c | fe595450 (Internet) | **ff550050 (mirror)** |
| 0x02f47b5c | 0x400, état 4 (appui long) | fe59526c | ff550050 (mirror) | **fe595450 (Internet)** |

Dans le JSON, l'entrée `0x2f47b50` (8 o) a pour nouvelle valeur `fe59526cff550050`, et l'entrée `0x02f47b5c` a pour nouvelle valeur `fe595450`. Les octets d'origine sont vérifiés dans le .dec.

L'appui long sur le comodo (KIM_6, 0x2f479b4 → 0x02497b0c) n'est pas modifié et ouvre toujours le mirror.

Risque : si la façade envoyait l'état 2 après l'état 4, un appui long ouvrirait Internet puis le mirror. Le test de l'appui long sur Réglages, fait en voiture, indique que l'état 2 n'est pas envoyé après un appui long.

## B2a : revenir au mirror après la marche arrière

**Cause.** L'AVR (C_HMI_DRIVE_Z9::CommonActivateZ9Panel @02543bec et DeactivateZ9Panel @02543724) passe par C_BCM_DesktopServicesCarrousel :
- à l'entrée, il sauvegarde la position : pos+6 = pos+4 ;
- à la sortie, il restaure la position (pos+4 = pos+6), puis appelle ShowApplication.

Le mirror s'ouvre par INT_OPEN_HELP_MENU, c'est-à-dire openPanel(8014). Ce chemin ne passe pas par le carrousel (ProcessCommand ne trouve aucune ligne), donc la position reste celle de l'appli précédente. Après l'AVR, l'IHM revient donc à cette appli.

La vraie touche Internet ('F') met la position à 4.

**Correctif (CAVE_E, ouverture du mirror).** Écrire `C_BCM_DesktopServices::m_instance` (@0x036776e4) + 0x7c (carrousel) + 4 = **instance+0x80**, ushort, avec la valeur 4.

L'appel est accroché dans EGG2. Le mot 0x02497b60 `38610008 addi r3,r1,8` vient juste après SendMessage(INT_OPEN_HELP_MENU) et fait partie de l'entrée 0x02497b50 du 04c. Il devient `483f2090 b 0x02889bf0`, et CAVE_E réexécute l'instruction `addi r3,r1,8` avant de revenir en 0x02497b64.

Hypothèses à vérifier dans QEMU :
1. À la sortie de l'AVR, ShowApplication(4) envoie le « show » à l'appli Internet (8). On suppose que celle-ci réaffiche son menu courant, c'est-à-dire la notice (écran 0x3e) et non la page d'accueil Internet.
2. Dans le cas 0 de show (flux 2, 04cad0f4), si app+0x51390 (portail Z0) vaut 1, l'appli appelle createZ0BrowserWidget puis embedWebView(true,true). Cela pourrait prendre la QWebView partagée à la notice.

Repli (a2), non implémenté : à la fin de l'AVR, si MIRR est posé, renvoyer INT_OPEN_HELP_MENU. Il faudrait alors un crochet dans DeactivateZ9Panel @02543724.

## Repli a2 (paquet 06b) : renvoyer l'ouverture du mirror à la fin de l'AVR

**Constat voiture (07/12, paquet 06 avec CAVE_E).** Après une marche arrière, l'appli Internet (8) revient bien au
premier plan (carrousel = 4 : CAVE_E fonctionne), mais sur sa page d'accueil Multicity. **L'hypothèse 1 est fausse** :
au « show », l'appli 8 n'affiche pas son menu courant (notice 0x3e). CAVE_E est gardé : c'est lui qui ramène l'appli 8.

**Chemin de la sortie de l'AVR (flux 1).**
- `CommonActivateZ9Panel` @02543bec / `DeactivateZ9Panel` @02543724 appellent
  `C_BCM_HMI_DESKTOP_SERVICE_CLIENT::SetApplicationVisibility(appli 0x14, mode 6, visible 1/0, 1)` @02605058.
  DeactivateZ9Panel ne fait rien d'autre (log, MakeAvrSpy, drapeaux +0x14/+0x15) : la suite est asynchrone.
- Serveur desktop (BCM) : `C_BCM_DesktopServicesCarrousel::RestoreApplication` @015030a8 → `ShowApplication` @01502c68.
- Côté IHM : `C_HMI_ClientDesktopFsm::ShowApplication(const ulong& appli, const ulong& mode)` @0228a3ec, exécutée
  dans le thread IHM desktop (`this` est un `C_HMI_ModuleThread` : elle-même appelle `SendMessage(this, msg)`).
  Elle envoie la notification de visibilité (cmd 0x11) à l'ancienne et à la nouvelle appli, puis
  `this+0x50e2c` = appli, `this+0x50e8c` = mode. L'ancien mode est copié en `0x18(r31)` @0228aefc, sur tous les
  chemins (aucune branche ne contourne 0x0228aef0). Sortie normale unique : `0x0228b0f8 lwz r3,0x20c(r31)`.

**Correctif RA2** (`repack/patch_repli_a2.py` → `emu/patches/c4_complet_2026-12-06b.json`, 28 entrées, flux 1 seul) :

| Adresse | Origine | Nouveau | Rôle |
|---|---|---|---|
| 0x0228b0f8 | `807f020c` | `485fec90` (b 0x02889d88) | sortie de ShowApplication → RA2 |
| 0x02889d88..0x02889df8 (112 o) | code mort de `do_test_Rosace_status`, juste après H1'' | RA2 | voir ci-dessous |

```
RA2: si *(0x0377d700) == 'MIRR'            ; mirror ouvert depuis la dernière vraie notice
     et 0x18(r31) == 6                      ; on sort d'un écran Z9 (AVR, CityPark)
     et *(0x1fc(r31)) == 8                  ; l'appli montrée est Internet
       stwu r1,-0x130(r1)
       C_HMI_SystemMessage msg (C1 @02709eb8)
       CreateNotificationCommand(msg, 8, 0x35, 0x16) @02707a84   ; même message qu'EGG2 (INT_OPEN_HELP_MENU)
       SendMessage(this FSM, msg) @026ae49c ; D1 @02709b88 ; addi r1,r1,0x130
     lwz r3,0x20c(r31) ; b 0x0228b0fc
```

Appels en `bl` relatifs (LR est rechargé par l'épilogue d'origine). Le message part après la notification « show »
envoyée plus haut par la même fonction, sur le même transport : l'appli 8 affiche son accueil puis ouvre la notice.
Pas de boucle : la réouverture de la notice ne repasse pas par un mode 6.

**Vérifications faites.** Octets d'origine (28 entrées), aucun chevauchement, mode 6 de l'AVR relu dans
CommonActivate/DeactivateZ9Panel. Unicorn, 7 cas : fin d'AVR → Internet + MIRR = envoi ; sans MIRR, vers Audio,
hors AVR (ancien mode 0/1), à l'entrée de l'AVR (appli 0x14), drapeau voisin = aucun envoi ; r1/r31/r3 rendus intacts.
Paquet `repack/out/SMEG_PLUS_UPG_C4_2026-12-06b.zip` (155,3 Mo, `--voix FrenchFr --logos logos_fr` comme le 06) :
`--verifier` OK (74 / 64 / en-tête). Par rapport au 06, le code décompressé ne change qu'en 0x0228b0f8 et 0x02889d88..df8.

**Limites.**
- Si MIRR est resté posé (mirror ouvert puis Multicity par appui long), une marche arrière depuis Multicity rouvrira le
  mirror. L'appui long Internet ne remet pas MIRR à 0 (seule la vraie notice, via le STUB, le fait).
- Le numéro d'appli 8 de la FSM est supposé identique à celui des notifications IHM (EGG2, H1'' l'utilisent déjà).
- Pas de FDE pour RA2 (comme EGG2/H1) : une exception C++ dans SendMessage serait fatale (aucune connue sur ce chemin).

**À valider dans QEMU** (la marche arrière n'est pas simulable directement) :
1. Mirror ouvert (Internet court : MIRR posé), puis Internet long → Multicity.
2. gdb : point d'arrêt matériel en 0x0228b0f8 ; quand `*(*(r31+0x1fc)) == 8`, écrire `6` en `r31+0x18`
   (simule « on sort de l'AVR »), continuer ; points d'arrêt en 0x02889dd4 (CreateNotificationCommand) et
   0x02889de0 (SendMessage) pour confirmer l'envoi.
3. Attendu : la notice 0x3e (mirror) remplace Multicity. Pour provoquer un ShowApplication(8) : touche Audio puis
   Internet long, ou appel de `DeactivateZ9Panel(*(0x036d4128), 0)` par gdb (risqué hors du thread drive).
4. En voiture : mirror ouvert, marche arrière, marche avant → Waze doit revenir.

## B2b : « Notice interdite » après Température, et ouverture en roulant

**Cause (flux 2).**
- En quittant l'écran 0x3e (par exemple vers Température), C_HMI_INET_UserGuide_BSC_Z1::EndScreenOperations @04cd3a4c appelle embed(false) puis DestroyWebKit, met 0x5132b (1re page chargée) à 0 et met 0x510e8 à 0.
- Au retour, SetScreenProperties @04cd3c48 :
  - recrée la webkit (CreateWebKit(2)) et met 0x510e8 à 2 ;
  - en roulant, appelle embed(false) (LR 0x04cd3db4), puis HideWidget(0x3e,1000,true), ce qui affiche « Notice interdite ».
- Le H1 du 04c ne force show=true que si 0x5132b vaut 1. Après Température, ou à la première ouverture en roulant, ce n'est pas le cas.

**Correctif H1''.** Il remplace le H1 du 04c à 0x02889d20. Le nouveau code fait 104 o (au lieu de 92) et se termine à 0x02889d88, dans la zone libre 0x02889d7c..0x02889e00.

La condition `app+0x5132b != 0` devient `(app+0x5132b != 0) || (*(int*)(app+0x510e8) == 2)`. Les autres tests ne changent pas : écran 0x3e, appli 8, LR sauvé = 0x04cd3db4, MIRR. Le saut 0x02712e90 → `48176e90` (b H1) est le même que dans le 04c.

```
02889d5c 81610138 lwz r11,0x138(r1)      ; app
02889d60 3d6b0005 addis r11,r11,5
02889d64 898b132b lbz r12,0x132b(r11)
02889d68 2f8c0000 cmpwi cr7,r12,0
02889d6c 409e0010 bne SHOW
02889d70 818b10e8 lwz r12,0x10e8(r11)    ; état webkit
02889d74 2f8c0002 cmpwi cr7,r12,2
02889d78 409e0008 bne O1
02889d7c 38e00001 SHOW: li r7,1
02889d80 9421ffc0 O1: stwu r1,-0x40(r1)
02889d84 4be89110 b 0x02712e94
```

Pour 0x02889d20 (104 o), les nouveaux octets sont `2f84003e409e005c2f850008409e0054816101643d8004cd618c3db47f8b6000409e00403d600378816bd7003d804d49618c52527f8b6000409e0028816101383d6b0005898b132b2f8c0000409e0010818b10e82f8c0002409e000838e000019421ffc04be89110`.

Le même mécanisme couvre l'ouverture du mirror en roulant : la webkit vient d'être créée, donc 0x510e8 vaut 2.

Risques :
- CreateWebKit est mis en file avant l'embed (même client FSM). Si ce message est traité après l'embed, getWebView renvoie NULL et processMessage(0x23) ne fait rien, ce qui donne une vue vide. Comme V2 ne réembarque pas la vue tant que 0x51329 vaut 1, la vue resterait vide : à vérifier dans QEMU.
- La page se charge alors avec la vue déjà affichée (affichage progressif).

### Option C (flux 2, gardée en documentation)

Elle consiste à neutraliser la porte de roulage directement dans l'appli Internet quand MIRR est posé :
- V1 : tests à 04cd3d84..04cd3d90 dans SetScreenProperties ;
- V2 : HandleInternetEventMessage, vers 04ca8xxx, embed si !0x51329 && !0x50df4 ;
- V3 : 04cacbc4 (MENU_RESUME) ;
- V4 : cas 0xaf3 de HandleDBusMessage.

Pour chaque porte, il faut une cave dans le flux 2 et un test du drapeau 0x0377d700 (le flux 2 voit la même RAM). Il faut aussi que `repack_smeg.py` sache recompresser le flux 2 et recalculer le mot d'en-tête 13 et la somme 14 (commit 466ab01, encore à valider).

H1'' évite tout cela en restant dans le flux 1 : il agit au point commun CreateEmbeddedWebView.

## B4 : Internet Bluetooth automatique

### B4a : P3, fin de HandleMessageForProfileConnection

C_HMI_BT_APP_BASE::HandleMessageForProfileConnection(t_handle_type const&, t_bt_prof const&) @027e8bb4 :
- cadre 0x40, r31 = r1 ;
- this est en 0x18(r31) et &prof en 0x20(r31) ;
- mgr = *(this+0x50f4c) ;
- tous les chemins finissent dans l'épilogue 0x027e9040 (`81610000 lwz r11,0(r1)`) ; la fonction ne renvoie rien.

Le saut 0x027e9040 `81610000` devient `480a0b20 b 0x02889b60`. P3 se trouve à 0x02889b60..0x02889bec, dans la zone libre 0x02889b60..0x02889ca0, qui ne chevauche pas le 04c.

```
mgr = this+0x50f4c ; si mgr == 0 -> OUT
si prof > 1 (pas HFP ni A2DP) -> OUT
si mgr+0x1b (autoconnexion en cours) != 0 -> OUT    ; ConnectToProfile l'abandonnerait
si Internet (mgr+0x10) != 1 (déconnecté) -> OUT
si A2DP (mgr+0xc) != 3 (connecté) -> OUT
si GetAddressConnectedToProfile(mgr, 1 /*A2DP*/, &mgr+0x30) != 0 -> OUT   ; @027fba44
ReconnectToInternetProfile(mgr)                                            ; @027ffca8 -> ConnectToProfile(mgr+0x30, 4)
OUT: lwz r11,0(r1) ; b 0x027e9044
```

Le type de handle 1 correspond à A2DP, comme dans C_HMI_BT_POPUP_DEVICE_ALREADY_USED, qui utilise 0, 1 et 2 pour HFP, A2DP et Internet. On ne passe pas l'octet mgr+0x7d.

Remarques :
- GetAddressConnectedToProfile commence par vider mgr+0x30. Si elle échoue (cas improbable quand A2DP est à l'état 3), l'appareil Internet mémorisé en RAM est perdu jusqu'au prochain essai.
- Il n'y a pas de boucle : si le PAN échoue, l'état passe à 6 (et non 1), et rien ne se relance tant qu'aucun autre événement HFP ou A2DP n'arrive.
- Si l'état A2DP n'est pas encore à 3 quand son propre message arrive, P3 se déclenchera au message suivant (HFP).

### B4b : demande du PAN à l'ouverture du mirror

- Le chemin « cocher Internet » est C_HMI_BT_POPUP_PROFILE_SELECT → C_HMI_BT_MGR::ConnectToProfile(mask avec le bit 4) (internet_auto_plan §1.3).
- L'état du PAN se lit avec GetInternetProfileState @027f902c (mgr+0x10 ; 3 = connecté).
- La voie la plus simple passe par un message. C_HMI_BT_APP_BASE::HandleSystemMessage @027f652c, cas 0x40 (table 0x032eed68, index 0x3d → 0x027f6d40), appelle ReconnectToInternetProfile si param vaut 1. L'appli Internet d'origine (flux 2) l'envoie déjà par CreateNotificationCommand(msg,6,0x40,1).
- ConnectToProfile ignore les profils déjà connectés, donc il n'y a pas de test d'état à faire.

CAVE_E se trouve à 0x02889bf0..0x02889c48. On y arrive depuis EGG2 : le mot 0x02497b60 passe de `38610008` à `483f2090`.

```
02889bf0 3d200367 lis r9,0x367
02889bf4 812976e4 lwz r9,0x76e4(r9)       ; DesktopServices::m_instance
02889bf8 2f890000 cmpwi cr7,r9,0
02889bfc 419e000c beq 1f
02889c00 38000004 li r0,4
02889c04 b0090080 sth r0,0x80(r9)         ; B2a : position carrousel = 4
02889c08 38610008 1: addi r3,r1,8          ; même message (CreateNotificationCommand appelle ClearData)
02889c0c 38800006 li r4,6 ; li r5,0x40 ; li r6,1
...       bctrl 0x02707a84                ; CreateNotificationCommand
02889c28 7fa3eb78 mr r3,r29 ; addi r4,r1,8 ; bctrl 0x026ae49c   ; SendMessage
02889c40 38610008 addi r3,r1,8            ; instruction déplacée
02889c44 4bc0df20 b 0x02497b64            ; D1 (destructeur du message) puis épilogue EGG2
```

Les octets exacts de l'entrée 0x02889b60 (P3 + 4 o de bourrage + CAVE_E, 232 o) se trouvent dans le JSON.

### Tests unicorn (dans `patch_onglet_mirror.py`)

- H1'' (10 cas) : page chargée ; webkit créée sans page ; cas « après Température » ; ni page ni webkit ; vraie notice ; drapeau faux ; autre appelant ; show déjà à true ; écran 4 ; appli 6. Dans tous les cas, le cadre et les registres r3..r6, r31 et LR sont conservés.
- P3 (11 cas) : A2DP ; HFP ; profil Internet 2 et 4 ; autoconnexion en cours ; Internet à 3, 2 ou 6 ; A2DP à 1 ; adresse introuvable ; mgr nul. On vérifie aussi les arguments (mgr, 1, mgr+0x30) puis (mgr), et que r1, r31 et r11 sont rétablis pour l'épilogue.
- CAVE_E (2 cas) :
  - avec une instance : la position passe à 4 et la valeur précédente est conservée ; Notif reçoit (r1+8, 6, 0x40, 1) ; SendMessage reçoit (r29, r1+8) ; au retour, r3 = r1+8 ;
  - avec une instance nulle : rien n'est écrit.

## B5 : tactile en roulant, seulement pour le mirror

Aucune cause n'est trouvée avec certitude. Ce qui a été vérifié :
- C_Addon_WebView::mousePressEvent (flux 2, @04d5a764) n'a aucun test de vitesse.
- loadDrivingState ne passe que par JavaScript, et seulement en mode restreint.
- C_GUI_WindowManager::eventFilter ne filtre pas la souris.
- C_GUI_BaseWidget::eventFilter @0209baa0 bloque la souris si `this[0xb4]` (mustAcceptEvents) vaut 0. setAcceptEvents @0209ba3c n'est appelé que par l'empilement des fenêtres et des popups.
- En roulant, le navigateur fait EnableWidget(4,0x5dc,false), mais l'écran 0x3e n'a aucun EnableWidget.
- QGraphicsProxyWidget recopie l'état enabled du widget (setWidget_helper). Hypothèse : la QWebView partagée reste désactivée si elle l'a été ailleurs.
- Seule différence connue entre l'arrêt et le roulage pour 0x3e : le label message 1000 (« Notice interdite »), placé au-dessus de la vue.

Plan de diagnostic QEMU, avant tout patch :
1. Charger le 06, puis ouvrir la notice (vraie page qrc, rendue dans QEMU) avec MIRR posé.
2. Forcer le roulage : r9 = 50 en 0x04c0b5e0.
3. Cliquer, avec des points d'arrêt sur 0x04d5a764 (mousePressEvent), sur la sortie de 0x0209baa0 (en notant la valeur de `this[0xb4]`) et sur QGraphicsProxyWidget::sceneEvent.

Candidats selon ce que montre le diagnostic :
- (i) Le label 1000 capte le clic : utiliser H2 de roulage_plan §9 (0x02714988 → b H2, qui cache le message 1000 si MIRR). Il faut placer H2 ailleurs, car H1'' occupe maintenant 0x02889d20..0x02889d88. La zone 0x02889d88..0x02889e00 (120 o) suffit pour H2 (environ 72 o).
- (ii) La vue est désactivée : forcer setEnabled(true) ou setAcceptEvents(true) dans la cave croix (processMessage 0x23 si MIRR).
- (iii) Pistes restantes : CreateUpdateEnableData @02714ae8, et C_GUI_BaseWidget::processMessage champ 8 (vtable+0x204 setStatus 2/10).

## Plan de test QEMU (06)

1. **Contrôle statique.** `py repack/patch_onglet_mirror.py` doit afficher « octets d'origine OK, aucun chevauchement (26 entrées) » et « unicorn : 10 + 11 + 2 cas OK ».
2. **B1.** Injecter la touche Internet :
   - appui court (états 1 et 2) : on doit arriver dans EGG2 (point d'arrêt sur 0x02497a78), MIRR doit être posé, et la notice doit s'ouvrir sur l'URL mirror ;
   - appui long (états 1 et 4) : point d'arrêt sur 0x014dcf00, la page Internet d'origine s'ouvre, et EGG2 ne doit pas être atteint ensuite.
3. **B2a.**
   - Ouvrir le mirror et lire le ushort en `*(0x036776e4)+0x80` : il doit valoir 4.
   - Simuler la marche arrière (AVR), puis la quitter : l'écran 0x3e doit revenir.
   - Vérifier que `openPanel`/`show` de l'appli 8 ne crée pas le widget Z0 (point d'arrêt sur createZ0BrowserWidget).
4. **B2b.** En roulant forcé :
   - ouvrir le mirror : la vue doit s'afficher (blanche puis chargée), sans le message 1000 ;
   - aller dans Température puis revenir : idem ;
   - point d'arrêt sur H1'' 0x02889d7c (SHOW) ;
   - vérifier que C_GUI_WebView::processMessage(0x23) reçoit une QWebView non nulle (getWebView @021ee080).
5. **B4b.** À l'ouverture du mirror, point d'arrêt sur 0x027f6d40 (cas 0x40 de l'appli BT) puis sur 0x027ffca8 (ReconnectToInternetProfile).
6. **B4a.** Si le BT est simulé : un message de connexion A2DP avec l'état Internet à 1 doit faire passer par 0x02889b60, avec GetAddressConnectedToProfile qui renvoie 0, puis par 0x027ffca8. Sinon, le test se fera en voiture : se connecter au téléphone sans toucher à rien, et le PAN doit monter tout seul.

## ST : écran noir du mirror aux stops (paquet 06c, 07/12)

**Constat voiture (07/12 midi, paquet 06).** Écran noir en arrivant à un stop et en repartant.

**Reproduit dans QEMU** (`emu/wsl/roule_stop.py`, vitesse forcée 50 → 0 → 50 → 0 km/h, journal SmegMirror) : à chaque
transition, la page du mirror est demandée DEUX fois (rechargement complet, noir jusqu'à la 1re image ; en voiture à
0,7 i/s, cela dure plusieurs secondes).

**Chaîne** (`emu/wsl/stop_pile.py`, points d'arrêt + pile) : `C_HMI_INT_APP_BASE::HandleDBusMessage` cas 0xaf3 (état de
conduite), branche écran 0x3e → `C_HMI_INT_APP_BASE::RefreshCurrentMenuScreen` @04c95a3c (appel en 0x04cb17e0, retour
0x04cb17e4) → `C_HMI_MENU_MGR::RefreshCurrentMenuScreen` @026d4a38 → `C_MENU_STATE::RefreshCurrentScreen` →
`C_HMI_INET_UserGuide_BSC_Z1::SetScreenProperties` → `embedUserGuideWebView` → `CreateEmbeddedWebView` (H1'') et
message de configuration → `C_GUI_InetAddonConnector::load_URL` → `C_Addon_BrowserWrapper::loadUrl`.

**Correctif ST (flux 1, `repack/patch_stop_reload.py`, `emu/patches/st_stop_reload.json`).**
- 0x026d4a38 `9421ffd0` → `481b5210` (b ST).
- ST en 0x02889c48..0x02889c94 (`do_test_Rosace_update`, mort ; zone libre après P3/CAVE_E) : cave feuille (r11, r12,
  cr7). Si LR == 0x04c95ad4 (appel depuis INT_APP_BASE::RefreshCurrentMenuScreen) ET `*(r1+0x34)` == 0x04cb17e4 (cas
  0xaf3, écran 0x3e) ET `*(0x0377d700)` == 'MIRR' → `blr` (rien n'est rafraîchi) ; sinon `stwu r1,-0x30(r1)` et
  retour en 0x026d4a3c.
- Les autres rafraîchissements (autres messages, autres écrans, vraie notice sans MIRR) ne changent pas.

**Validé dans QEMU** (écrit en RAM par `emu/wsl/ecrit_ram.py`) : 4 transitions, 0 rechargement (contre 8 sans ST),
mirror affiché à l'arrêt comme en roulant.

**Paquet 06c** = 06b (RA2) + ST : `emu/patches/c4_complet_2026-12-06c.json` (30 entrées),
`repack/out/SMEG_PLUS_UPG_C4_2026-12-06c.zip` (`--voix FrenchFr --logos logos_fr`), `--verifier` OK (74 / 64 /
en-tête). Livré dans `Patch 2026-12-07/` et sur la clé.
