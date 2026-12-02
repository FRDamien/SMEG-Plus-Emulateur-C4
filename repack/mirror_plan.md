# Faux « mirror screen » : appui long INTERNET -> notice QtWebKit sur une URL fixe

Firmware NAV 5.43.A.R2. Flux 1 = `f_BigQuick.bin.dec` @0x01000000 ; flux 2 (module Internet) =
`f_BigQuick_2.bin.dec` @0x04c00000 (memset/inflate à 0x4c00000 dans ssm_boot load_MetaPostponed).
Statut : **analyse seulement**, rien n'a été patché ni testé.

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
