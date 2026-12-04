# Reconnexion automatique d'Internet (BT DUN/PAN) au démarrage : analyse et plan

Firmware SMEG+ 5.43.A.R2, flux 1 `NAV\AppBin\f_BigQuick.bin.dec` @0x01000000 (offset fichier = adresse - 0x01000000).
Analyse **en lecture seule** (2026-12-04) : aucun paquet construit, rien testé en QEMU ni en voiture.

## Verdict
- **Ce n'est pas une préférence qui se perd : c'est voulu par le firmware.** La reconnexion automatique du SMEG ne
  prévoit que le téléphone (HFP) et l'audio (A2DP). Internet ne figure ni dans les adresses mémorisées en flash, ni
  dans les profils que l'HMI redemande au démarrage, ni même dans le clic sur l'appareil du menu Connexions.
  Internet ne se connecte que lorsqu'on coche « Internet » dans la popup de choix des profils.
- **Aucun réglage existant trouvé** (menu, cheat code, clé de flash, sqlite, configuration véhicule).
- **Patch minimal possible : 1 mot (4 octets) dans `C_HMI_BT_MGR::AutoConnect`**, qui ajoute le bit Internet à la
  demande de connexion A2DP faite au démarrage. Il passe par le même code que l'activation manuelle (choix PAN/DUN
  identique). Limite : il n'agit que si c'est le SMEG qui lance la connexion A2DP (voir §4).
- **Côté téléphone, le partage de connexion Bluetooth d'Android doit être ACTIF** : sans lui, aucun patch du SMEG ne
  donnera Internet. Avec un Android 15 (Xiaomi), le SMEG utilisera PAN : Android ne fournit pas DUN.

## 1. Mécanisme (preuves)

### 1.1 Couche BCM : `C_BCM_BT_CONNECTION` (flux 1)
| Fonction | Adresse | Rôle |
|---|---|---|
| `Connect(bdaddr, timeout, dial, profile_to_connect, apn)` | 0x0183fe84 | Masque de profils : **1 = HFP, 2 = A2DP, 4 = Internet**. Ordre d'ajout dans la liste de connexion (this+0xe4) : `if (mask&4) AddInternetToConnectList` **puis** `if (mask&1) AddHFP…` puis `if (mask&2) AddA2DP…`, puis `AutoConnect()`. |
| `AddInternetToConnectList` | 0x018399f0 | `GetInternetProfileToUse()` puis `AddDUNToConnectList` (4) ou `AddPANToConnectList` (8). En cas d'erreur, le choix par défaut est DUN (4). |
| `GetInternetProfileToUse` | 0x01832648 | Lit les services SDP mémorisés de l'appareil appairé (`CmdGetPairedDevicesInfo`) : bit 20 = DUN, bit 23 = PAN-NAP. |
| `ChooseInternetProfileToUse(dun, pan, &p)` | 0x01832460 | **PAN prioritaire** : `pan ? 8 : (dun ? 4 : erreur)`. |
| `AutoConnect` | 0x01835c48 | Dépile **une seule fois** chaque entrée (4 = DUN avec APN et numéro, 8 = PAN, 1 = HFP, 2 = A2DP). Il n'y a pas de nouvelle tentative pour Internet. |
| `WriteDataToFlash` / `ReadDataFromFlash` | 0x0183a4bc / 0x0183aa30 | Section `BT_data` : `m_activation`, `m_visibility`, `m_connected`, **`m_last_HFP_bdaddress` (this+0x9c), `m_last_A2DP_bdaddress` (this+0xa2), `m_last_AVRCP_bdaddress` (this+0xa8, utilisé comme « HFP précédent »)**. **Aucune clé DUN/PAN/Internet.** |
| `GetLastConnectedDevices` | 0x0183475c | Ne renvoie que ces 3 adresses (0x9c, 0xa8, 0xa2). |

Les reconnexions automatiques de la pile (« ManageHFPFullReconnection », « BCM_BT_PRIVATE_MESSAGE_RECONNECT_HFP »,
« ReconnectA2DP ») ne concernent que **HFP et A2DP** (chaînes du binaire).

### 1.2 Couche HMI : `C_HMI_BT_MGR::AutoConnect(state)` @0x027fe838 (déclenchée au démarrage du BT)
Elle est appelée par `HandleConnectionState` (état BT 5 = activé, hors mode éco ou dégradé) @0x027ff05c, puis
relancée à chaque profil connecté (`HandleMessageForProfileConnection` @0x027e8bb4, si l'auto-connexion est en cours) ou en erreur
(`HandleDBUSMessage`, xrefs 0x027f2ee4/0x027f2f0c). Extrait décompilé :
```c
GetLastConnectedDevices(lastHFP /*0x9c*/, prevHFP /*0xa8*/, lastA2DP /*0xa2*/);
// étape 1 : si état HFP (this+8)==1 et lastHFP non vide
local_9c = 1;  ConnectToProfile(lastHFP,  &local_9c /*HFP*/,  0x1e, "");   // @0x027feb14 : li r0,1
// étape 2 : si état HFP==1 et prevHFP non vide
local_c0 = 1;  ConnectToProfile(prevHFP,  &local_c0 /*HFP*/,  0x1e, "");   // @0x027fec84 : li r0,1
// étape 3 : si état A2DP (this+0xc)==1 et lastA2DP non vide
local_e4 = 2;  ConnectToProfile(lastA2DP, &local_e4 /*A2DP*/, 0x1e, "");   // @0x027fedf4 : li r0,2
```
**Le masque 4 (Internet) n'apparaît jamais.** L'état Internet de l'HMI (this+0x10) n'est pas consulté.

### 1.3 Seuls chemins qui demandent Internet
- `C_HMI_BT_POPUP_PROFILE_SELECT` (cases cochées, this+0x44 peut contenir 4) -> `C_HMI_BT_MGR::ConnectToProfile` @0x027ff510 :
  avec le bit 4, il mémorise l'appareil **en RAM seulement** (this+0x30), lit l'APN en base (`GetDunProviderNameFromDB`)
  et passe l'état Internet à « connexion en cours ».
- `C_HMI_BT_MENU_CONNECTION` (clic sur un appareil déconnecté) : le masque n'est construit qu'avec 1 et 2,
  **jamais 4**, même si `IsInternetSupported()` est vrai.
- `C_HMI_BT_MGR::ReconnectToInternetProfile` @0x027ffca8 (`ConnectToProfile(this+0x30, 4)`) : son unique xref est
  @0x027f6d74, dans `C_HMI_BT_APP_BASE::HandleSystemMessage` (table de sauts 0x032eed68, notification **0x40** avec param 1).
  Cette notification n'est émise que par le module Internet (flux 2) `C_HMI_INT_APP_BASE` après **« DOI_SAVEDUNPROFILE »**,
  c'est-à-dire l'enregistrement des réglages APN. Elle sert à appliquer un nouvel APN, pas à reconnecter au démarrage,
  et l'appareil (this+0x30) est perdu à chaque coupure d'alimentation.

### 1.4 Module Internet (flux 2, `Manager::C_BCM_CON_Manager`)
`EnableInternetConnection` @04c51ae0 -> `getPreferredDevice` @04c4c638 (priorité + « usability » par TYPE
d'interface : BT, USB, WiFi) -> `Connect`. Il exige que le lien BT DUN/PAN soit **déjà attaché** (`IsDeviceAttached`) :
le module Internet ne lance jamais lui-même la connexion du profil BT. Comme l'utilisateur obtient Internet après la
seule activation manuelle, la suite (PAN connecté -> IP) se fait déjà automatiquement. Il ne manque que la connexion du profil BT.

## 2. Cause (Q1)
- **Certain** : rien ne mémorise une « dernière connexion Internet » (pas de clé flash, appareil gardé en RAM
  seulement) et aucune étape de l'auto-connexion ne demande le masque 4. Ce n'est donc pas une préférence qui ne
  s'enregistre pas : la fonction n'existe pas.
- **Hypothèse sur la raison** : choix de conception PSA. Avec DUN, chaque connexion est un appel data facturable
  (numéro `*99#` / `*99***1#` et APN), il faut en plus gérer l'itinérance (roaming) et ne pas monopoliser le
  téléphone. L'utilisateur doit donc le demander explicitement. Rien dans le code ne le documente.

## 3. Réglage existant (Q2) : aucun trouvé
- Chaînes des 2 flux : aucune clé ou chaîne du type autoconnect, reconnect ou auto_connect liée à DUN, PAN ou Internet
  (seulement HFP et A2DP). Aucune table sqlite de réglage BT Internet dans le flux 2 : il ne contient que les tables
  WebKit et le profil DUN (APN, DNS).
- Le module Internet propose seulement « priorité » et « utilisabilité » par type d'interface
  (`SetDevicePriority`/`SetDeviceUsability`, `COMMAND_SET_DEVICE_USABILTITY`). Cela sert à choisir l'interface
  une fois attachée, pas à connecter le profil BT.
- Cheat codes du module Internet : `NetinfoCheatCode` et `PingCheatCode` uniquement (diagnostic).
- Limite : la configuration véhicule (télécodage) et les cheat codes BT (`libcheatcode_BT*.out`) n'ont pas été
  désassemblés en entier. Comme aucun chemin de code ne lit un tel drapeau pour le masque 4, un réglage caché est très improbable.

## 4. Options classées

### Option 0 : sans patch (téléphone)
Laisser le partage de connexion Bluetooth du téléphone actif en permanence. Cela ne suffit pas : le SMEG ne demande
pas PAN de lui-même (§1). Le passage dans le menu reste nécessaire, mais il est **indispensable** pour toutes les options ci-dessous.

### Option P2 (recommandée) : Internet ajouté à l'étape A2DP de l'auto-connexion, 1 mot
| Adresse | Offset fichier | Orig | New | Asm |
|---|---|---|---|---|
| 0x027fedf4 | 0x017fedf4 | `38000002` | `38000006` | `li r0,2` -> `li r0,6` (A2DP + Internet) |

Contexte vérifié dans le `.dec` (motif `38000002 901f002c 3800001e b01f0028` présent **1 seule fois**) :
```
027fedf4  38000002  li r0, 2          <- patch
027fedf8  901f002c  stw r0, 0x2c(r31) ; local_e4 = masque
027fedfc  3800001e  li r0, 0x1e       ; timeout 30
...
027fee20  4e800421  bctrl             ; C_BCM_HMI_BT_CLIENT::ConnectToProfile (masque transmis tel quel jusqu'à C_BCM_BT_CONNECTION::Connect)
```
Format patchlab :
```json
{ "addr": "0x027fedf4", "orig": "38000002", "new": "38000006",
  "comment": "C_HMI_BT_MGR::AutoConnect étape 3 : A2DP -> A2DP + Internet (PAN si annoncé par SDP, sinon DUN)" }
```
Pourquoi cette étape : elle ne s'exécute qu'après la connexion HFP (l'événement « HFP connecté » fait passer l'état
1 -> 3). La liste BCM devient [Internet, A2DP]. Le résultat d'Internet (succès ou échec) arrive pendant
l'auto-connexion et la termine (état 3 -> 4), **sans popup** : les popups d'échec ne s'affichent que si
`IsAutoConnectionInProgress()==0`. A2DP reste dans la liste BCM et se connecte ensuite.
Pas de conflit avec les patchs existants : aucune adresse du paquet actuel dans 0x027fe838..0x027fef34.

### Option P1 (variante) : Internet ajouté à l'étape 1 (HFP), 1 mot
| 0x027feb14 | 0x017feb14 | `38000001` | `38000005` | `li r0,1` -> `li r0,5` (HFP + Internet) |
|---|---|---|---|---|

Moins bonne : la liste BCM devient [Internet, HFP], donc **le téléphone (HFP) passe après PAN** (jusqu'au timeout si le
téléphone ne répond pas). De plus, un échec d'Internet déclenche `AutoConnect(2)`, c'est-à-dire l'étape « HFP précédent »
(this+0xa8). Avec deux téléphones déjà appairés, `AddHFPToConnectList` appelle `DeleteProfileInConnectList(1)` : le HFP du
téléphone principal en attente serait remplacé par celui de l'autre téléphone. **Ne pas cumuler P1 et P2.**

### Option P3 (robuste, à développer si P2 ne suffit pas)
Limite commune à P1 et P2 : chaque étape n'est faite que si le profil est encore « déconnecté » (état HMI == 1).
Si **le téléphone Android se reconnecte de lui-même en A2DP avant le SMEG** (cas fréquent), l'étape 3 est sautée et
Internet n'est pas demandé. Solution robuste : dans `C_HMI_BT_APP_BASE::HandleMessageForProfileConnection` @0x027e8bb4,
quand le profil connecté est HFP (`t_bt_prof`==0) ou A2DP (1) et que `GetInternetProfileState()==1`, appeler
`C_HMI_BT_MGR::ConnectToProfile(mgr, adresse, 4)`. C'est le même chemin que l'activation manuelle (APN lu en base,
état HMI cohérent). Il faut une zone de code libre d'environ 20 instructions et un garde « une fois par démarrage ».
Ce patch n'est pas écrit et n'a pas d'octets vérifiés. Le tester d'abord dans QEMU (`emu/wsl`), puis en voiture.

## 5. Risques (P2)
| Risque | Évaluation |
|---|---|
| Boucle de connexion si le partage est inactif | **Non** : une seule tentative par activation BT (BCM `AutoConnect` dépile, aucune nouvelle tentative pour Internet ; l'HMI passe à l'état 4). Une tentative à chaque démarrage, c'est tout. |
| Popup « échec connexion Internet » (0x17c3) à chaque démarrage | Peu probable : supprimée pendant l'auto-connexion (voir §4). **À vérifier en voiture.** Popup 0x17cf « A2DP/DUN connecté » : seulement si ni HFP ni A2DP ne sont connectés, donc non (HFP déjà connecté). |
| Retard de la musique au démarrage | A2DP passe après la tentative PAN. Si le téléphone refuse (partage inactif), le refus BNEP est en principe immédiat ; si le téléphone ne répond pas, jusqu'au timeout 0x1e. |
| Choix DUN au lieu de PAN | Même logique que l'activation manuelle (SDP mémorisé, bit 23 = PAN). L'activation manuelle marche déjà, donc le même profil sera choisi. Si c'était DUN, l'APN serait vide en auto-connexion (chaîne "" au lieu de l'APN en base), mais DUN est sans objet sur Android. |
| Consommation de données | Une fois PAN monté, le module Internet est actif (ping et statistiques du `C_BCM_CON_Manager`, navigateur si ouvert). Faible, mais décompté du forfait du téléphone. |
| Perte et retour du téléphone en cours de route | Internet n'est pas redemandé : les reconnexions de la pile ne concernent que HFP et A2DP. Il faut relancer à la main ou attendre le démarrage suivant. |

## 6. Côté téléphone Android (Q4)
| | Relève de | Certitude |
|---|---|---|
| Le SMEG utilise **PAN** si le téléphone annonce le service NAP, sinon DUN. **Android (AOSP) ne fournit pas de passerelle DUN** : avec Android 15 Xiaomi, ce sera PAN, ou un échec DUN si NAP n'était pas annoncé lors de l'appairage. | SMEG (code §1.1) / téléphone | Certain pour le code SMEG ; quasi certain pour l'absence de DUN dans Android |
| PAN NAP n'accepte une connexion entrante que si **« Partage de connexion Bluetooth » est activé** sur le téléphone. Sinon Android refuse le PANU entrant. | Téléphone | Très probable (comportement de PanService dans AOSP) |
| Ce partage reste-t-il activé après un redémarrage du téléphone ou une coupure du Bluetooth ? Selon la version et la surcouche (HyperOS), il peut se désactiver. | Téléphone | **Hypothèse, à vérifier** sur le Xiaomi : l'activer, couper et rallumer le BT, redémarrer, puis regarder l'état. |
| Si le partage ne reste pas activé : automatisation côté téléphone (MacroDroid/Tasker, applis du type « Bluetooth Auto Tethering » qui l'activent à la connexion à l'autoradio). Selon la version, cela peut demander une autorisation ADB (`WRITE_SECURE_SETTINGS`). | Téléphone | Non vérifié |
| Les services SDP du téléphone sont **mémorisés à l'appairage**. Si le SMEG choisit DUN par erreur, un réappairage avec le partage BT activé peut aider. | SMEG + téléphone | Hypothèse |

## 7. Certain / hypothèse (résumé)
- **Certain (code et octets)** : aucune mémorisation ni auto-connexion d'Internet ; priorité PAN > DUN ; masques 1/2/4 ;
  octets d'origine à 0x027feb14 (`38000001`) et 0x027fedf4 (`38000002`) ; `ReconnectToInternetProfile` réservé au
  réenregistrement de l'APN.
- **Déduit de la lecture du code, non exécuté** : absence de popup et de boucle avec P2, déroulement des étapes de `AutoConnect`.
- **Hypothèses** : raison du choix PSA ; état du partage BT d'Android après redémarrage ; ordre réel de reconnexion
  (téléphone ou SMEG en premier) dans la voiture. C'est ce dernier point qui décide entre P2 et P3.

## 8. Prochaines étapes proposées
1. Téléphone : vérifier que le partage de connexion BT reste activé (§6).
2. Ajouter P2 dans un JSON `emu/patches/` (format ci-dessus), le tester dans QEMU si la pile BT y est simulée, sinon directement en voiture.
3. Si Internet ne se connecte pas parce que le téléphone a déjà connecté l'A2DP lui-même, développer P3.
