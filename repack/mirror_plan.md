# Faux « mirror screen » : appui long INTERNET -> notice QtWebKit sur une URL fixe

Firmware NAV 5.43.A.R2. Flux 1 = `f_BigQuick.bin.dec` @0x01000000 ; flux 2 (module Internet) =
`f_BigQuick_2.bin.dec` @0x04c00000 (memset/inflate à 0x4c00000 dans ssm_boot load_MetaPostponed).
Statut (2026-12-02 soir) : patch écrit (`repack\patch_mirror.py`, variante AVEC drapeau, URL par défaut
http://www.google.fr), octets d'origine contrôlés et **émulation unicorn OK** (section 8).
**Pas encore testé dans QEMU ni dans la voiture.** Remplace l'easter egg (mêmes adresses : ne pas cumuler).

## Verdict
**Faisable en partie, avec une bonne confiance, en ne patchant QUE le flux 1** (le flux 2 reste tel quel,
repack_smeg.py inchangé). Ce qui reste à prouver : le réseau BT PAN vers le téléphone, la lecture MJPEG
par QtWebKit 4.5 et la taille réelle de la zone d'affichage (pas forcément 800x480).

## 1. Comment l'appli principale ouvre la notice (preuves)
| Étape | Où | Preuve |
|---|---|---|
| Réglages -> « Aide interactive » (widget 2000) | `C_HMI_CONFIG_F1_Z0::HandleTouchEventOnZ0NoTFTMain` @0249bae4 (séquence @0249c460..0249c4d4) et `...WithTFTMain` @0249c6dc (@0249d2a0..0249d314) | `C_HMI_SystemMessage()` (C1 @02709eb8) ; `CreateNotificationCommand(msg, 8, 0x35, 0x16)` (@02707a84) ; `C_HMI_ModuleThread::SendMessage(ConfigApp, msg)` (@026ae49c = SocketTransport::SendData, copie : message sur la pile OK) ; D1 @02709b88 |
| Réception dans le module Internet | `C_HMI_INT_APP_BASE::HandleSystemMessage` @04cacbc4 | appli 8, commande 0x35 (« INT_OPEN_HELP_MENU ») ; si paramètre == 0x16 -> `openPanel(0x1f4e, 8, 0)` -> `C_BCM_HMI_DESKTOP_SERVICE_CLIENT::ProcessCommand` |
| Menu 0x1f4e = 8014 | desktopServices.sqlite `current_menu` (8014, …, appli 8, 'Internet Interactive Help Menu(UserGuide)') ; RegisterMenu @04c961d0 : `C_HMI_INET_UserGuide_BSC_Z1(8, écran 0x3e)` | — |
| Construction de l'URL | `C_HMI_INET_UserGuide_BSC_Z1::SetScreenProperties` @04cd3c48 | base CMMString this+0x130 = "qrc:/UserGuide/" (@058af478) ; si même langue -> dernière page (app+0x51180) ; sinon base+"index_"+langue+".html" ; puis **`C_HMI_InternetConfigMessage::CreateLoadURL(const wstring&)` @026f3cf4 (flux 1 !)** @04cd41b4 et SendMessage |
| Mémorisation de la page | `SetUserGuidePageTobeLoaded` @04c90b68 | ne garde l'URL que si elle commence par "qrc:/UserGuide/" (compare 15 car.) : **simple filtre de mémorisation, pas un blocage** |
| Chargement | `C_Addon_BrowserWrapper::loadUrl` @04d23ff8 | `QWebView::load(QNetworkRequest(QUrl(url)))`, **aucun filtre de schéma**. Seules exceptions : URL == "proxy" (règle le proxy), et page de type 2 (notice) dont le .rcc n'a pas été enregistré -> HTML d'erreur à la place (la notice B78 est gardée par slim_c4 -> OK) |

=> Q1 : une URL http:// passe si on la donne à CreateLoadURL ; aucun préfixe n'est ajouté à ce niveau
(la concaténation qrc+index se fait AVANT, dans SetScreenProperties).

## 2. Mode notice (Q2)
- `createWebPage(2)` @04d24f40 (branche « UNRESTRICTED ») : `QResource::registerResource(...,"/UserGuide")`,
  **`QNetworkProxy(NoProxy)` + `setApplicationProxy`** (connexion directe), JavaScript activé
  (`QWebSettings::setAttribute(1,1)`), pas de pont JS `C_Addon_JavascriptInterface`, cache désactivé,
  requêtes en `CacheLoadControl = AlwaysNetwork`. `C_Addon_NetworkManager` n'a pas de `createRequest` :
  **aucune restriction réseau trouvée**.
- Affichage : `CreateEmbeddedWebView(écran 0x3e, appli 8, widget 0x5dc)` (@04c8f790). Écran de la notice :
  pas de barre d'adresse ni de boutons du navigateur (`HandleScreenEvent` renvoie 0 ; seul l'élément 500
  a un type). La taille exacte du widget 0x5dc vient du thème (HARMONY) : **pas forcément plein écran**
  (barre d'état probable). À vérifier sur une photo de la notice.

## 3. Autres voies (Q3)
`setUrlToBeLoaded`/`getUrlToBeLoaded` (app+0x5119c), favoris, `loadPortal`/`ActivatePortal` existent mais
ouvrent le navigateur complet (écran 4 avec barre d'adresse, proxy du portail, mode « RESTRICTED »
avec pont JS). Rien dans le code n'est appelable depuis l'appli principale pour ouvrir une URL en plein
écran. La notice est la meilleure voie.

## 4. Verrou en roulant (Q4, documentation seulement — ne pas toucher)
- Flux 2 `DBus::C_BCM_BRO_DBusClients::CheckInstSpeed` @04c0b498 : vitesse lue par D-Bus
  `com.MM.Audio GetInstSpeed` ; drapeau this+0x328 (« en roulant ») mis à 1 si vitesse > seuil+2,
  remis à 0 si vitesse <= max(seuil−2, 0).
- Seuil : `GetSpeedInternetLock` @04c0ffec lit `configuration.internet.Speed_Internet_Lock`
  (up_config.sqlite UP_Keys : valeur 1).
- Signal `DBUSSignal_DrivingStateChanged` -> appli Internet app+0x50df4. Dans la notice
  (SetScreenProperties) : drapeau à 1 -> la vue web est retirée et le widget 1000 (message) affiché.
  **Le faux mirror sera donc masqué en roulant, comme la notice. Le patch proposé ne change rien à ça.**

## 5. Conception du patch (flux 1 uniquement)
Garder la chaîne de l'easter egg validée : P1 (table KIM_15 cas 0x400 -> 0x02497b00), P2 (stub KIM
`li r4,0x64d1 ; li r5,0x48 ; b 0x014dcd74`), P3 (`bl EGG` @0x0249f2d4) **inchangés**. Option
`--internet-au-relachement` toujours utile.

Nouveaux éléments :
1. **EGG2** (remplace le code popup, même prologue d'origine, FDE inchangé ; CFA = r31+0x30, donc un
   `stwu r1,-0x130(r1)` supplémentaire après le prologue reste sûr pour le déroulement) :
   si touche == 0x48 : `FLAG = MAGIC` ; message système sur la pile (0x124 o en r1+8) :
   C1 @02709eb8 ; `CreateNotificationCommand(msg,8,0x35,0x16)` @02707a84 ;
   `SendMessage(this,msg)` @026ae49c ; D1 @02709b88 ; `addi r1,r1,0x130` ; épilogue + `b 0x0249f490`.
   (C'est exactement ce que fait « Aide interactive ».)
2. **Accroche CreateLoadURL** @026f3cf4 : 1er mot `9421ffe0` (stwu r1,-0x20(r1)) -> `b HOOK`.
   HOOK : si FLAG == MAGIC **et** les 2 premiers caractères UTF-16 de l'URL (`*(*(r4))`) valent
   0x00710072 ("qr") -> sauver r3/r4/LR, `wstring::operator=(r4, L"http://192.168.44.1:8080/")`
   (@0216d9b4, wchar_t = 16 bits BE), restaurer ; puis `stwu r1,-0x20(r1) ; b 0x026f3cf8`.
   L'URL modifiée est la copie locale de SetScreenProperties (COW libstdc++ : operator= « dé-partage »
   correctement) ; elle n'est pas mémorisée (filtre qrc), donc la vraie notice reste intacte.
3. **Remise à zéro par « Aide interactive »** : aux deux sites `lis r9,0x270 ; addi r9,r9,0x7a84`
   (@0249c48c/90 et @0249d2cc/d0) -> pointer vers un stub S : `FLAG = 0` puis saut vers
   CreateNotificationCommand (LR conservé). Le drapeau reste à MAGIC tant que l'utilisateur ne repasse
   pas par la notice : un rafraîchissement de l'écran 0x3e (retour d'appel, popup) recharge donc le
   mirror et non la notice.
   Variante minimale V1 (sans drapeau) : HOOK substitue toujours les URL "qr..." -> la notice est
   perdue, « Aide interactive » et appui long ouvrent tous les deux le mirror.

**Mémoire :**
- Le texte de f_BigQuick est en lecture seule (ssm_boot : `vmStateSet(...,VM_STATE_WRITABLE_NOT)` sur
  la taille text = en-tête e0[2] = 0x23c9c6c) : le drapeau doit être en RAM inscriptible.
  Choix proposé : **0x0377d700**, dans le trou 0x0377d680..0x0377da7c entre la fin du memset BSS
  (0x01000000+taille+4+bss) et le début du pool (`memAddToPool(taille+bss+0x1000400)`) ; aucune
  référence trouvée (balayage lis/addi + mots). Non remis à zéro au démarrage -> MAGIC sur 32 bits
  (ex. 0x4D495252). **À vérifier dans l'émulateur (GDB) : zone inscriptible et non utilisée.**
- Code : zone d'origine de l'easter egg 0x02497a78..0x02497b00 (34 mots) + 0x02497b0c..0x02497b1c
  (4 mots) + 0x02497b50..0x02497c00 (44 mots) ; le pad d'exception 0x02497b1c..0x02497b50 reste intact.
  Estimation : EGG2 ≈ 50 mots, S = 7, HOOK ≈ 26, URL UTF-16 ≈ 13 mots -> **≈ 96 mots pour 82
  disponibles : il faut une 2e zone**. Candidate : `do_test_Rosace_enable/update/status/init`,
  `do_test_TFT_available` (0x028899e4..0x0288a038, 0x654 o, commandes de debug du shell) : seules
  références = branches internes + FDE `.eh_frame` (0x034d5244…) ; rien dans libcheatcode_*.
  (Le résultat « Rosace » dans sd_dir.bin.dec est un nom de fichier GUI sans rapport.) Y placer HOOK,
  S et l'URL ; garder EGG2 dans la zone de l'easter egg.
- Octets : non figés ici (l'URL doit d'abord être choisie). À produire avec un `patch_mirror.py` calqué
  sur `patch_easter_egg.py` (mêmes encodeurs, contrôle des octets d'origine ci-dessus), puis vérifiés
  par unicorn : touche 0x48 -> appels C1/Create(8,0x35,0x16)/SendMessage/D1 et r1/r29/r31 restaurés ;
  CreateLoadURL avec L"qrc:/UserGuide/index_FR.html" + drapeau -> operator=(URL) puis code d'origine ;
  sans drapeau ou URL http -> inchangé.

## 6. Risques
1. Réseau : la pile BT contient bien des événements PAN (`BCM_BT_EVT_PAN_*`), mais l'accès Internet
   d'origine passe par DUN/PPP ; la route IP vers 192.168.44.1 via PAN n'est **pas prouvée**.
2. QtWebKit 4.5 (WebKit 527) : `multipart/x-mixed-replace` (MJPEG) peut ne pas s'animer ; prévoir une
   page HTML + JS qui recharge une image JPEG (ex. toutes les 150 ms).
3. Zone d'affichage = widget 0x5dc de la notice, pas forcément tout l'écran.
4. Appui long : Internet s'ouvre d'abord à l'appui (sauf avec `--internet-au-relachement`).
5. Drapeau dans une RAM non zéro-initialisée (voir ci-dessus) ; code ajouté sans FDE propre dans HOOK
   (une exception `bad_alloc` dans operator= ne serait pas déroulée -> terminate ; très peu probable).
6. Masqué en roulant (verrou d'origine, voulu).

## 7. Tests à faire (émulateur)
- La vue web QtWebKit est **noire dans l'émulateur** (RAPPORT, limite connue) : on ne verra pas l'image,
  mais on peut vérifier la chaîne : points d'arrêt 0x02497a78 (touche 0x48), 0x026f3cf4 (URL
  substituée), journal spy « INET_EVENT_URL_CHANGED » avec l'URL http, et requête HTTP reçue par
  `~/smeg/repo/scripts/simulate_browser_network.py` (signalé, non lancé ici).
- Non-régression : « Aide interactive » ouvre toujours la notice ; Internet court ; Réglages long ;
  Audio long.
- Voiture (à l'arrêt) : appairage PAN, page servie par le téléphone, rendu, dimension de la zone.

## 8. Patch (`repack\patch_mirror.py`)
```
py -I repack\patch_mirror.py --emuler                                  # contrôle + unicorn, rien n'est écrit
py -I repack\patch_mirror.py SORTIE.dec --json SORTIE.json [--url http://192.168.44.1:8080/] [--internet-au-relachement]
py repack\repack_smeg.py SORTIE.json ...  puis  slim_c4.py              (comme pour l'easter egg)
```
Il part du `f_BigQuick.bin.dec` d'ORIGINE, refuse une image déjà patchée easter egg (octets d'origine
contrôlés) et refuse d'écraser la source. Pas de chevauchement avec le patch BT (0x01826638,
0x0182664c) ni avec le comodo (0x024f9fe8 sur 36 o, 0x02521dc8) : c'est vérifié par le script.
Le JSON peut donc être fusionné avec ceux du BT et du comodo.

| Adresse | Avant | Après | Rôle |
|---|---|---|---|
| 0x02f47b5c | fe59526c | ff550050 | KIM_15 cas 0x400 -> 0x02497b00 (= easter egg P1) |
| 0x02497b00 | 39291534 7d2903a6 4e800421 | 388064d1 38a00048 4b04526c | SendKeyEventNoAutoRepeat(0x64d1,0x48) (= P2) |
| 0x0249f2d4 | 480001bc | 4bff87a5 | HandleKeyboardMessage -> `bl 0x02497a78` (= P3) |
| 0x02497a78 (136 o) | do_test_engg_cheat_code | EGG2 partie 1 | prologue d'origine ; touche 0x48 ? ; r29=this ; FLAG=0x4d495252 ; `stwu r1,-0x130` ; C1(msg=r1+8) ; Create(msg,8,0x35,0x16) ; `b 0x02497b50` |
| 0x02497b50 (68 o) | fin de do_test_engg_cheat_code | EGG2 partie 2 | SendMessage(this,msg) ; D1(msg) ; `addi r1,r1,0x130` ; épilogue d'origine ; `b 0x0249f490` |
| 0x026f3cf4 | 9421ffe0 | 48196268 | CreateLoadURL : `b 0x02889f5c` |
| 0x02889f5c (176 o) | do_test_TFT_available | HOOK | prologue = celui du FDE de la zone ; si FLAG==MAGIC et url commence par "qrc:" (mots 0x00710072 0x0063003a ; texte lu en +4 de la wstring Dinkumware, pointeur si capacité >= 8, voir §9) -> `wstring::operator=(url, L"<URL>")` @0216d9b4 ; restaure r3/r4/LR/r31 ; `stwu r1,-0x20(r1)` ; `b 0x026f3cf8` |
| 0x02889b44 (28 o) | do_test_Rosace_update | STUB | `FLAG=0` ; `b CreateNotificationCommand` (bctr, LR conservé) |
| 0x028899e4 (44 o pour google) | do_test_Rosace_enable | URL UTF-16BE + NUL | max 175 caractères |
| 0x0249c48c / 0x0249d2cc | 3d200270 39297a84 | 3d200289 39299b44 | les 2 envois d'« Aide interactive » passent par le STUB |

Les octets complets sont affichés par `--verifier`. Un exemple est produit dans le scratchpad (mirror.json).

### Contrôle des zones
- **do_test_Rosace_enable/update/status/init + do_test_TFT_available (0x028899e4..0x0288a038)** :
  - aucune branche ni paire lis/addi (ou ld/st) n'y mène, aucun mot pointant dans la zone. Le balayage
    couvre le flux 1 (hors branches internes), le flux 2, vxWorks.bin (BSP 512), ssm_boot.out, tous les
    libcheatcode_*.out, db_dwnl_gl.out et les .out racine.
  - Seuls renvois : les 5 FDE de `.eh_frame` (0x034d5244…).
  - Les noms n'existent que dans `abs_symbols_base.txt.gz` (table de symboles du shell). Aucune chaîne
    "do_test" ailleurs, donc pas d'appel par dlsym au démarrage. Ce ne sont pas des `_GLOBAL__I_`
    (constructeurs).
  - HOOK est dans do_test_TFT_available, dont le FDE n'a **pas de LSDA** et dont le CFA vaut r31+0x30.
    Le prologue est recopié à l'identique : une exception levée dans operator= se déroulerait
    correctement vers l'appelant de CreateLoadURL.
  - URL et STUB ne contiennent aucun appel (STUB fait un saut terminal).
- **FLAG 0x0377d700** :
  - ssm_boot fait `memset(0x01000000, 0, taille 0x2604450 + 4 + bss 0x17922c)`, ce qui met à zéro
    jusqu'à 0x0377d680.
  - Le pool commence à `taille+bss+0x1000400` = 0x0377da7c. Le mot est donc **hors .bss, jamais remis
    à zéro** (contenu au démarrage indéterminé, d'où la valeur repère sur 32 bits `MIRR`).
  - Il est **inscriptible** : `vmStateSet(WRITABLE_NOT)` ne vise que le texte (0x01000000..0x033c9000),
    et la page 0x0377d000 contient aussi du .bss et le début du pool.
  - Aucune référence dans aucun binaire. Le seul accès voisin est 0x0377d67c, champ de `pvrQwsDisplay`
    dans le .bss.
  - Effet d'une valeur résiduelle égale à MAGIC (redémarrage à chaud après usage) : la notice ouverte
    par un autre chemin qu'« Aide interactive » afficherait l'URL. Aucun autre chemin n'est connu, donc
    sans effet pratique.

### Émulation unicorn (`--emuler`) : tout OK
1. KIM cmd 0x400 -> SendKeyEventNoAutoRepeat(this,0x64d1,0x48,0) ; 0x3fd inchangé ('F' -> 0x64ca) ;
   0x401 rien ; pile restaurée.
2. Config touche 0x48 -> C1(msg), CreateNotificationCommand(msg,**8,0x35,0x16**), SendMessage(this,msg),
   D1(msg), avec msg sur la pile et FLAG=MAGIC avant l'envoi. Retour en 0x0249f490 avec r1, r13..r31
   intacts. Touche 0x41 -> aucun appel, FLAG inchangé.
3. CreateLoadURL avec FLAG=MAGIC et L"qrc:/UserGuide/index_FR.html" -> L"http://www.google.fr"
   (operator= simulé). Avec FLAG=0, ou avec une URL http, l'URL est inchangée. Dans tous les cas, reprise
   en 0x026f3cf8 avec un cadre de 0x20, r3/r4/LR/r13..r31 intacts.
4. Aide interactive (2 sites) -> FLAG=0 puis CreateNotificationCommand(msg,8,0x35,0x16), registres
   intacts.
(Les fonctions appelées sont simulées : non testés en vrai = SendMessage, operator= de libstdc++,
module Internet.)

### Tests QEMU à faire
- Paquet : JSON mirror (+ BT + comodo) -> repack_smeg -> slim_c4 ; installation ; démarrage.
- Points d'arrêt GDB :
  - 0x02497b00 : KIM reçoit 0x400 ?
  - 0x02497a78 : Config reçoit la touche 0x48 ?
  - 0x02707a84 : r4=8, r5=0x35, r6=0x16 ?
  - 0x04cacbc4 : HandleSystemMessage côté Internet.
  - 0x026f3cf4 / 0x02889fbc : URL remplacée ?
  - Lecture RAM 0x0377d700 : 0x4d495252 après un appui long, 0 après « Aide interactive ».
- Journal attendu (spy Internet) : « INT_OPEN_HELP_MENU », puis `INET_EVENT_URL_CHANGED` avec
  `http://www.google.fr`. La vue web est noire dans l'émulateur : on contrôle donc la requête, par exemple
  avec `~/smeg/repo/scripts/simulate_browser_network.py` et `--url` pointant vers ce serveur.
- Non-régressions :
  - Réglages -> Aide interactive -> vraie notice, y compris APRÈS un appui long ;
  - appui long puis retour à l'écran notice (rafraîchissement) -> toujours l'URL ;
  - Internet court ;
  - Réglages long (page version) ;
  - Audio long (cheat-code) ;
  - comodo ;
  - plus de popup « Coucou ».
- Incertitudes restantes :
  - le Bluetooth PAN et la route IP ;
  - le MJPEG dans QtWebKit 4.5 ;
  - la taille de la zone 0x5dc ;
  - la réception de l'état 4 de la touche 0x1b par la façade réelle (déjà validée dans l'émulateur
    pour l'easter egg) ;
  - masquage en roulant (voulu).

## 9. Test QEMU du 2026-12-02 et correction de l'accroche

**1er paquet (v1) installé :** l'appui long ouvre bien la vue notice (écran noir, seulement la croix) et le drapeau passe à « MIRR ». Mais l'URL n'était **pas** remplacée : la RAM ne contenait que `qrc:/UserGuide/index_FR.html`.

**Trace gdb** (`emu/wsl/trace_mirror.py`, stub gdb de QEMU, mémoire physique) :
- `CreateLoadURL` est appelé depuis le module Internet (lr = 0x04cd41c4), r4 = adresse de la wstring.
- La wstring du firmware n'a **pas** la structure GNU (pointeur sur le texte en +0) que supposaient l'accroche et la simulation unicorn. C'est une wstring **Dinkumware** : +0 proxy, +4 tampon de 8 wchar_t **ou** pointeur sur le texte (si capacité >= 8), +0x14 taille, +0x18 capacité. Mesure : taille 0x1c (28 caractères), capacité 0x1f, texte en *(+4).
- L'accroche lisait donc le mauvais mot, le test « qr » échouait et l'adresse restait inchangée. La simulation unicorn passait, car elle reposait sur la même hypothèse fausse.

**Correction (`patch_mirror.py`) :** `lwz r0,0x18(r4) ; cmplwi cr7,r0,8 ; addi r9,r4,4 ; blt cr7,court ; lwz r9,4(r4)`, puis les mêmes tests « qr » « c: ». La simulation unicorn utilise maintenant la vraie structure : texte long sur le tas et texte court dans le tampon, avec et sans drapeau. Les 5 cas passent.

**Vérification dans QEMU** (accroche injectée en RAM de l'émulateur, puis paquet complet réinstallé) : au retour de `CreateLoadURL` (0x04cd41c4), la wstring vaut `http://www.google.fr` (taille 0x14). C'est elle qui part vers le module Internet. `BrowserWrapper_loadUrl` et `QWebView_load` ne sont pas appelés sur ce chemin : la notice charge sa page par une autre voie, non tracée. La vue web reste noire dans l'émulateur (rendu QtWebKit et réseau absents), donc l'affichage de Google lui-même n'est pas vérifiable ici.

**Leçon :** une simulation unicorn ne valide que les hypothèses qu'on lui donne. Les structures C++ (wstring, QString) doivent être mesurées en RAM réelle dans QEMU.
