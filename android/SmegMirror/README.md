# SmegMirror : l'écran du téléphone sur l'autoradio SMEG+

SmegMirror est une petite appli Android (APK d'environ 140 Ko). Sa seule dépendance est Shizuku
API, utilisée par le mode Waze. Elle capture l'écran du téléphone, ou en mode « Waze 800x480 » un
écran virtuel où tourne Waze. Elle le sert en HTTP sur le réseau local, en **MJPEG**, avec un
repli en JPEG simple.

Le but est d'afficher l'écran du téléphone sur l'autoradio SMEG+ de la C4 Picasso. Le patch
« faux mirror screen » ouvre déjà le navigateur QtWebKit plein écran (800x480) sur une URL fixe
quand on fait un appui long sur la touche Internet. Il suffit de faire pointer cette URL vers le
téléphone, joint par le partage de connexion Bluetooth.

> **Version du 2026-12-06 (après l'essai en voiture du week-end)** : l'appli ne fait plus que le
> mode **Waze 800x480 (Shizuku)**. Le mode « écran du téléphone » (MediaProjection, `MirrorService`)
> est retiré, tout comme les boutons Retour / Accueil / Récents. Le **port est figé à 8080**
> et la **qualité JPEG à 50**. Nouveautés : la mesure des **images/s réellement affichées par
> le SMEG** (dans l'appli, sur `/stats`, et en option dans un coin de l'écran du SMEG), un
> **chien de garde** qui rouvre le flux après une coupure (partage Bluetooth coupé au
> démarrage du moteur), et un journal logcat des connexions (`adb logcat -s SmegMirror`). Les
> sections plus bas qui parlent de MediaProjection décrivent l'ancienne version.
>
> **Mise à jour du 2026-12-07 (essai « en direct » : autoradio émulé relié au téléphone par réseau USB)** :
> (1) la page JPEG demandait une adresse d'image nouvelle à chaque image ; le navigateur du SMEG les
> gardait toutes en mémoire (~8 Mo/s), déclenchait son alerte mémoire (moins de 30 Mo libres) et
> rechargeait l'écran toutes les ~14 s (écran noir, page d'erreur). Elle tourne maintenant sur 8 adresses :
> mémoire stable pendant 30 min. (2) Le navigateur du SMEG (QtWebKit, User-Agent reconnu) reçoit
> directement la page JPEG. (3) Coordonnées tactiles exactes (`offsetLeft` est faux sous ce QtWebKit).
> (4) Écran virtuel **800x480 sans barre de navigation ni rognage** : l'option de développeur
> « Forcer le mode bureau » ajoutait une barre de 47 px, et en navigation Waze descendait sa barre
> d'heure d'arrivée dans la zone rognée. L'appli coupe cette option pendant le mirror et la rétablit
> à l'arrêt (voir `VdEngine.noDesktopDecors`).

## Origine et licence

L'appli s'inspire de [vitRemote](https://github.com/vitvu/vitRemote) (licence **MIT**). On en
reprend la structure : consentement MediaProjection, puis service au premier plan de type
`mediaProjection`, puis VirtualDisplay, avec un serveur HTTP écrit à la main. Le code est une
réécriture en Java, beaucoup plus légère. Par rapport à vitRemote, il n'y a :

- pas de code PIN, pas de HTTPS, pas d'authentification ;
- pas de H.264 ni de WebSocket : le flux est en MJPEG, avec des JPEG simples en repli ;
- qu'un contrôle à distance réduit : appui, glissé, Retour, Accueil et Récents, par un service d'accessibilité (optionnel, activé par l'utilisateur). Il n'y a ni clavier, ni lecture du contenu des fenêtres, ni administrateur de l'appareil ;
- aucune bibliothèque AndroidX ni Kotlin.

La licence MIT autorise ce dérivé, à condition de conserver la notice de copyright de vitRemote.
Elle est reproduite dans [`LICENSE`](LICENSE). Le clone de référence, non modifié, se trouve
dans `../_ref/vitRemote`.

## Fonctionnement

| Élément | Choix |
|---|---|
| Capture | `MediaProjection` crée un `VirtualDisplay` (AUTO_MIRROR), qui alimente un `ImageReader` RGBA. La capture se fait **directement à la taille finale** : l'écran du téléphone est réduit pour tenir dans 800x480 en gardant ses proportions. Un téléphone 1080x2340 donne 222x480 en portrait et 800x368 en paysage. C'est le compositeur du téléphone qui réduit l'image, le CPU n'y participe pas. |
| Image servie | **Toujours 800x480** (l'écran du SMEG) : la capture est centrée sur fond noir. En paysage (2400x1080), on a des bandes noires de 60 px en haut et en bas ; en portrait, des bandes à gauche et à droite. |
| Rotation | `DisplayListener` appelle `VirtualDisplay.resize()` et `setSurface()` avec un nouvel ImageReader. On ne recrée pas l'écran virtuel, car le jeton de capture ne sert qu'une fois sur Android 14+. |
| Encodage | Un thread dédié compresse en JPEG (qualité 60 par défaut), **10 images/s au plus**. Il ne travaille **que si un client regarde** et que l'écran a changé. Sinon, rien n'est compressé. |
| Service | Service au premier plan avec une notification (et un bouton « Arrêter ») ; `foregroundServiceType="mediaProjection"` (obligatoire sur Android 14+). |
| Contrôle tactile | Service d'accessibilité `TouchService` (`dispatchGesture` / `performGlobalAction`, comme `RemoteService.kt` de vitRemote, en réduit). Les coordonnées reçues sont dans le repère de l'image 800x480 ; `Coords.java` retire les bandes noires et met à l'échelle avec la taille réelle et la rotation **au moment du geste** (`getRealSize`). Un appui dans une bande noire est ignoré. |
| HTTP | `ServerSocket` sur **0.0.0.0:8080** (port réglable), HTTP/1.0, un thread par connexion (32 au plus), plusieurs clients en même temps. |

### Routes

| URL | Contenu |
|---|---|
| `/` | Page HTML : fond noir, l'image remplit l'écran en gardant ses proportions. Flux MJPEG dans une `<img>` ; **si au bout de 6 s l'image n'a pas de taille** (navigateur qui ne lit pas le MJPEG), la page bascule seule sur `/?mode=jpeg`. |
| `/?mode=jpeg` | Page de repli : JavaScript **ES3** (aucune syntaxe ES6), deux `<img>` en alternance qui rechargent `/snapshot.jpg`, pour éviter le clignotement. |
| `/?mode=mjpeg` | Page MJPEG seule, sans bascule automatique. |
| `/stream.mjpg` | `multipart/x-mixed-replace; boundary=smegframe`. La frontière est envoyée après chaque image. Une image figée est renvoyée une fois après 250 ms, car Chromium n'affiche une partie qu'à l'arrivée de la suivante, puis toutes les 10 s pour maintenir la connexion. |
| `/snapshot.jpg` | Une image JPEG. Avec `?wait=1`, le serveur attend jusqu'à 5 s une image différente de la dernière envoyée à la même IP, pour ne pas renvoyer en boucle un écran figé. |
| `/input?t=tap&x=&y=` | Appui court au point (x, y) de l'image 800x480. |
| `/input?t=swipe&x=&y=&x2=&y2=&ms=` | Glissé de (x, y) à (x2, y2) en `ms` millisecondes (bornées à 50-3000 côté serveur). Le départ doit être dans l'image ; l'arrivée est ramenée au bord si elle sort. |
| `/input?t=back`, `home`, `recents` | Touches Retour, Accueil, Récents. |

Réponse de `/input` : un GIF 1x1. Avec `&debug=1`, un texte (par ex. `ok tap 1202,542`, `ignoré : bande noire`, `ignoré : contrôle tactile inactif`). Si le service d'accessibilité est inactif, rien n'est fait ; la commande est journalisée et l'appli l'affiche (« Commandes tactiles reçues »).

La page est écrite en HTML 4.01, CSS 2.1 et JavaScript ES3 (`var`, `function`), sans flexbox, pour le
QtWebKit 4.5/4.6 de l'autoradio.

**Tactile dans la page (les 3 modes).** `mousedown` mémorise le point et l'heure. Au `mouseup`, un déplacement de moins de 12 px donne un appui, sinon un glissé dont la durée réelle est bornée à 100-800 ms. L'envoi se fait par `new Image().src='/input?...&n='+compteur`, sans XHR. Les coordonnées sont relatives à l'image (`offsetLeft`/`offsetTop` remontés) et converties si l'image est affichée à une autre taille que 800x480. Si seul `onclick` arrive, il sert de repli, sans double envoi. Trois boutons **◁ Retour, ○ Accueil, ▭ Récents** (150 px de large) occupent la bande noire du bas (y = 424 à 476). En portrait, ils recouvrent le bas de l'image, car il n'y a pas de bande en bas.

Dans l'appli, la case « Page / en mode JPEG » fait servir directement la page de repli sur `/`.
On garde ainsi la même URL dans le patch de l'autoradio, quel que soit le mode qui marche.

## Compilation

### Méthode utilisée : `build_sdk.sh`, sans Gradle

```bash
cd C:/SMEG/android/SmegMirror     # Git Bash
./build_sdk.sh                    # -> app-debug.apk
```

Le script appelle directement les outils du SDK Android : `aapt2 compile` et `link` (manifeste
et 2 ressources : configuration et description du service d'accessibilité), puis `javac -source 8`, `d8`, `zipalign` et `apksigner`. Il lui faut :

- un JDK dans le PATH (testé avec le JDK 25 de `C:\opt\jdk-25`) ;
- le SDK Android (`%LOCALAPPDATA%\Android\Sdk`, build-tools 35.0.0, plateforme android-35) ou
  `ANDROID_HOME`.

L'APK est signé avec `debug.keystore`, une clé de débogage locale (mot de passe `android`) créée
au premier lancement. **Gardez ce fichier** : sans lui, il faut désinstaller l'appli avant d'en
installer une nouvelle version.

### Variante Gradle (Android Studio)

`settings.gradle` et `build.gradle` décrivent un projet à module unique : AGP 8.7.3, Gradle 8.11.1,
Java 8, aucune dépendance. **Cette variante n'a pas été vérifiée** : sur ce PC, le JDK 25 ne fait
pas tourner Gradle 8.11. Ouvrez le dossier dans Android Studio, qui fournit son propre JDK.

### Build en ligne (GitHub Actions)

`ci/build-apk.yml` est un exemple à copier dans `.github/workflows/` à la racine du dépôt. Il lance
`build_sdk.sh` sur un runner Ubuntu. Il n'a pas été exécuté.

## Installation sur le téléphone

1. Copiez `app-debug.apk` sur le téléphone et ouvrez-le (autorisez l'installation de sources
   inconnues), ou bien `adb install -r app-debug.apk`.
2. Ouvrez **SmegMirror**. Acceptez les notifications (Android 13+), qui servent à afficher le
   service.
3. Réglez au besoin le port (8080 par défaut), la qualité JPEG (60) et la cadence maximale
   (10 images/s).
4. Appuyez sur **Démarrer**. Dans la fenêtre système, choisissez **« Partager tout l'écran » /
   « Entire screen »** : depuis Android 14, le choix par défaut est « Une seule appli ».
5. L'écran affiche **EN MARCHE** et la liste des adresses IP de toutes les interfaces actives, avec
   l'URL de chacune. Le partage Bluetooth est signalé (`bt-pan`).

## Activer le contrôle tactile (à faire par vous, une fois)

Le retour tactile passe par un **service d'accessibilité**. Android exige que ce soit
l'utilisateur qui l'active : l'appli se contente d'ouvrir le bon écran.

1. Dans SmegMirror, appuyez sur **« Activer le contrôle tactile »**. L'écran *Accessibilité* des
   Réglages s'ouvre.
2. Cherchez **« SmegMirror : contrôle tactile »**. Selon le téléphone, il se trouve dans
   *Applis installées* / *Services téléchargés* / *Applications téléchargées*. Activez-le et
   acceptez l'avertissement.
3. **Si l'option est grisée** ou qu'un message parle de *paramètre restreint*, c'est la protection
   d'Android 13+ pour les applis installées hors du Play Store. Elle existe aussi chez Xiaomi /
   HyperOS / MIUI.
   - Revenez dans SmegMirror et appuyez sur **« Infos de l'appli »** (ou passez par *Paramètres >
     Applis > SmegMirror*).
   - Touchez le menu **⋮** en haut à droite, puis **« Autoriser les paramètres restreints »**, et
     confirmez avec le code ou l'empreinte. Ce menu n'apparaît qu'**après** une première tentative
     d'activation refusée : faites donc d'abord l'étape 2.
   - Recommencez l'étape 2.
   - Sur certains Xiaomi, il faut en plus attendre le compte à rebours de l'avertissement avant de
     pouvoir valider.
4. De retour dans SmegMirror, la ligne **« Contrôle tactile : ACTIF »** confirme l'activation.
5. Xiaomi : si le service se désactive tout seul, mettez SmegMirror en *Démarrage automatique* et
   l'économie de batterie sur *Aucune restriction*.

**Sécurité.** Une fois le service actif et SmegMirror démarré, **tout appareil du même réseau peut
piloter le téléphone** : il n'y a ni PIN ni chiffrement. En partage Bluetooth, seul l'autoradio est
connecté. Désactivez le service (même écran Accessibilité) quand vous ne vous en servez pas, et
n'utilisez jamais SmegMirror sur un Wi-Fi public. Le service ne lit pas le contenu de l'écran. Il
rejoue seulement les appuis, glissés et touches reçus. Les gestes exigent Android 7.0 ou plus.

## Test sur PC (à faire d'abord)

1. Branchez le PC et le téléphone sur le même Wi-Fi.
2. Dans l'appli, relevez l'adresse `wlan0`, par exemple `http://192.168.1.23:8080/`, et ouvrez-la
   dans un navigateur du PC. Essayez aussi `/?mode=jpeg`, `/snapshot.jpg` et `/stream.mjpg`.
3. Pour imiter la taille de l'autoradio, réglez la fenêtre du navigateur sur 800x480.

Le serveur HTTP et la page peuvent aussi être testés **sans téléphone**, avec une mire animée :

```bash
./test-pc/run.sh 8080          # puis http://localhost:8080/  (./test-pc/run.sh 8080 jpeg : page JPEG par défaut)
ECRAN=1080x2400 ./test-pc/run.sh 8080   # écran de téléphone simulé pour /input (défaut 2400x1080 paysage)
./test-pc/run.sh test          # tests unitaires de la conversion de coordonnées (Coords)
```

Le banc affiche dans la console chaque commande `/input` reçue, avec le point écran calculé.
On peut aussi tester directement :

```bash
curl "http://localhost:8080/input?t=tap&x=400&y=240&debug=1"     # -> ok tap 1202,542
```

## Dans la voiture

1. Sur le téléphone, activez le **partage de connexion Bluetooth**. Associez et connectez
   l'autoradio comme pour le test réussi avec `http://www.google.fr`.
2. Lancez SmegMirror et appuyez sur **Démarrer**. Vérifiez dans la liste qu'une interface
   `bt-pan` apparaît avec son adresse, en général **192.168.44.1**. Si l'adresse diffère, c'est
   elle qu'il faut mettre dans le patch.
3. Faites un appui long sur Internet : l'autoradio doit afficher l'écran du téléphone.
   Téléphone **en paysage** : l'image occupe la largeur, avec les boutons Retour / Accueil /
   Récents dans la bande du bas. Touchez l'image pour piloter le téléphone (si le contrôle
   tactile est activé).
4. Si l'écran reste noir ou figé sur la première image, le QtWebKit ne gère pas le MJPEG. Cochez
   **« Page / en mode JPEG »**, puis Arrêter et Démarrer (ou utilisez l'URL `/?mode=jpeg`).

### URL à mettre dans le patch de l'autoradio

```
http://192.168.44.1:8080/
```

(`py -I repack\patch_mirror.py SORTIE.dec --url http://192.168.44.1:8080/` ; la zone du patch
accepte 175 caractères au plus.)

Si le MJPEG ne marche pas et que l'on préfère ne pas toucher à l'appli, on peut aussi mettre
`http://192.168.44.1:8080/?mode=jpeg`.

**Débit Bluetooth.** Le partage de connexion Bluetooth (PAN) offre en pratique de l'ordre de
0,5 à 2 Mbit/s. Une image fait environ 10 Ko pour un écran simple et 30 à 60 Ko pour une carte
ou une photo, en 800x368 et qualité 60. Comptez donc **2 à 5 images/s** en Bluetooth, quel que
soit le réglage. Le serveur s'adapte : un client lent reçoit toujours la dernière image et saute
les autres. Pour gagner en fluidité, baissez la qualité (40) plutôt que la cadence.

**Sécurité.** Il n'y a ni PIN ni chiffrement : tout appareil du même réseau qui connaît l'URL voit
l'écran. En partage Bluetooth, seul l'autoradio est connecté. **Arrêtez le service** quand vous
êtes sur un Wi-Fi public.

## Mode « Waze 800x480 » (Shizuku, écran virtuel)

Dans ce mode, l'appli ne capture pas l'écran du téléphone et n'utilise pas MediaProjection. Elle
crée un **écran virtuel** de 800x480 à 160 dpi, y lance Waze en plein écran, puis sert ses
images sur la même URL (port 8080, mêmes routes). (Avant le 2026-12-07 : 800x526 rogné à 480 lignes.) L'écran du téléphone reste libre.

Créer un écran virtuel « de confiance » et y lancer une autre appli demande les droits du shell
(uid 2000). Ces droits viennent de **Shizuku**.

### Architecture

```
Appli SmegMirror (uid de l'appli)                Processus shell (uid 2000, lancé par Shizuku)
  MainActivity : choix du mode, bouton Shizuku     VdStarter (app_process, comme scrcpy)
  WazeService (premier plan, verrou de veille)       -> VdService (Binder fait main)
    HttpServer :8080  <- VdFrameSource  <-binder--      -> VdEngine : DisplayManager caché,
    /input -> TouchService.setDisplayId (a11y)             VirtualDisplay 800x480, ImageReader,
           -> repli : injection shell                      « am start --display N --windowingMode 1 »,
  VdProvider (fr.smeg.mirror.vd) <--- binder remis ---     JPEG, injection                   
```

1. Au Démarrer, WazeService lance le serveur HTTP. Il appelle ensuite `Shizuku.newProcess`
   (méthode privée, appelée par réflexion) avec
   `sh -c "CLASSPATH=<apk> exec app_process / fr.smeg.mirror.VdStarter"`.
2. VdStarter crée VdService et remet son binder à l'appli par le ContentProvider `VdProvider`.
   VdProvider n'accepte que l'uid 2000 ou 0.
3. VdEngine crée l'écran virtuel avec les mêmes options que scrcpy : PUBLIC, PRESENTATION,
   OWN_CONTENT_ONLY, SUPPORTS_TOUCH, ROTATES_WITH_CONTENT, TRUSTED, OWN_DISPLAY_GROUP,
   ALWAYS_UNLOCKED, TOUCH_FEEDBACK_DISABLED, puis OWN_FOCUS et DEVICE_DISPLAY_GROUP. Il ne
   dessine aucune décoration système.
4. VdEngine lance ensuite `am start --display N --windowingMode 1 -n com.waze/.FreeMapAppActivity`.
5. Les images ne sont encodées que si un client HTTP les demande.
6. À l'arrêt, l'écran virtuel est libéré et Waze revient sur l'écran du téléphone. Le processus
   shell se termine par la transaction « destroy ». Il se termine aussi tout seul si l'appli meurt
   (linkToDeath).

**Pourquoi pas `Shizuku.bindUserService`** : avec Shizuku 13.6 sous HyperOS / Android 15 (Redmi
Note 13 5G), le lanceur de UserService plante dans `LoadedApk.makeApplicationInner`
(NullPointerException). C'est pour cela que l'appli lance directement un processus
`app_process`, comme scrcpy.

**Tactile sur l'écran virtuel** :
- **Appui et glissé** passent par le service d'accessibilité avec `GestureDescription.Builder.setDisplayId`
  (Android 11 et plus). Les coordonnées de l'image 800x480 sont directement celles de l'écran
  virtuel. Si l'accessibilité n'est pas active, l'appli se rabat sur l'injection par le shell
  (`InputManager.injectInputEvent` avec `setDisplayId`). Ce repli peut être refusé par certains
  Xiaomi.
- **Retour** passe par l'injection d'une touche dans le shell.
- **Accueil et Récents** sont ignorés : il n'y a pas de lanceur sur l'écran virtuel.

**Écran du téléphone éteint** : le service tient un verrou de veille partiel. Le rendu continue
écran éteint (voir le tableau plus bas).

### Procédure Shizuku (à faire par l'utilisateur)

1. Installer **Shizuku** (Play Store ou GitHub RikkaApps/Shizuku).
2. **Après chaque redémarrage du téléphone**, démarrer Shizuku par le **débogage sans fil** :
   Options pour les développeurs > Débogage sans fil activé, puis dans Shizuku « Démarrer » (le
   premier jumelage se fait par code). Shizuku s'arrête à chaque redémarrage.
3. Dans SmegMirror, appuyer sur **« Autoriser SmegMirror dans Shizuku »** et accepter.
   L'autorisation reste valable après une réinstallation, tant que l'APK est signé avec la même
   clé (`debug.keystore`).
4. Choisir **« Waze 800x480 (Shizuku, écran virtuel) »**, puis appuyer sur **Démarrer**.
   Pas d'adresse à taper : le patch de l'autoradio construit lui-même `http://<adresse du téléphone>:8080/`
   à partir de la connexion Bluetooth (repli `http://192.168.44.1:8080/`).
5. Facultatif : activer le service d'accessibilité de SmegMirror pour le tactile (voir plus haut).

L'état de Shizuku est affiché dans l'appli : non installé, non démarré, non autorisé, ou AUTORISÉ.

### Points d'essai (développement)

- `TestReceiver` est protégé par la permission DUMP, donc seul `adb shell` peut l'appeler :
  - `am broadcast -a fr.smeg.mirror.TEST_WAZE --ez on true|false -n fr.smeg.mirror/.TestReceiver`
    démarre ou arrête le mode Waze, exactement comme les boutons ;
  - `TEST_GESTURE` envoie un geste d'accessibilité.
- `VdMain` est un banc sans Shizuku :
  `adb shell CLASSPATH=<apk> app_process / fr.smeg.mirror.VdMain 8081 com.waze/.FreeMapAppActivity 600`
  lance un écran virtuel et un serveur HTTP sur le port 8081, dans le processus shell.

## Ce qui a été vérifié

| Point | État |
|---|---|
| Compilation de l'APK (`build_sdk.sh`, JDK 25, build-tools 35, android-35) | ✅ compilé, signé, `apksigner verify` OK |
| Serveur HTTP et page sur PC (`test-pc`, mire factice) : `/`, `/?mode=jpeg`, `/stream.mjpg`, `/snapshot.jpg`, 404, 405 | ✅ testé (curl et Edge sans interface, 800x480) |
| Appli dans l'**émulateur Android 15** (API 35, x86_64) : installation, consentement « Entire screen », service au premier plan, capture 222x480 | ✅ testé |
| Dans l'émulateur : `/snapshot.jpg` montre bien l'écran (Réglages) ; rotation paysage, capture 800x368 | ✅ testé |
| Dans l'émulateur : page MJPEG affichée par Edge, y compris sur un écran figé (après correction du « renvoi après 250 ms ») ; page JPEG affichée | ✅ testé |
| 5 flux MJPEG simultanés reçoivent les mêmes images | ✅ testé |
| Bouton Arrêter : service arrêté, port fermé | ✅ testé |
| Bouton « Arrêter » de la notification | ❌ non testé |
| Vrai téléphone (constructeurs, Android 10 à 14, versions < 10) | ❌ non testé |
| Partage Bluetooth : nom de l'interface `bt-pan` et adresse 192.168.44.1 | ❌ non vérifié (adresse habituelle d'Android, à confirmer dans la liste de l'appli) |
| **QtWebKit de l'autoradio** : affichage du MJPEG, bascule automatique vers JPEG, page JPEG | ❌ non testé (l'émulateur QEMU de l'autoradio n'affiche pas les pages web) |
| Variante Gradle et workflow GitHub Actions | ❌ non exécutés |
| Tactile : APK compilé avec `TouchService`, manifeste et ressources d'accessibilité vérifiés (`aapt2 dump`) | ✅ compilé |
| Tactile : conversion image -> écran (`Coords`, 18 tests : paysage 2400x1080 et 2340x1080, portrait 1080x2400 et 1080x2340, petit écran, bandes noires, glissé ramené au bord) | ✅ testé sur PC |
| Tactile : route `/input` (tap, swipe, back/home/recents, bande noire ignorée, commande inconnue, GIF 1x1 de 43 octets) | ✅ testé sur PC (curl) |
| Tactile : page dans Edge sans interface piloté par CDP, en modes auto/MJPEG et JPEG. Vérifié : appui (1 envoi), glissé de 600 ms (durée réelle transmise), bande noire, bouton Retour, aucun double envoi, repli `onclick` seul, conversion quand l'image est affichée à 754x452 | ✅ testé sur PC |
| Tactile sur un **vrai téléphone** : activation, `dispatchGesture`, Retour/Accueil/Récents, rotation | ❌ non testé (consigne : ne pas activer le service soi-même, y compris dans l'émulateur) |
| Tactile depuis le **QtWebKit de l'autoradio** : quels événements (mousedown/mouseup/click) l'écran résistif envoie, affichage des glyphes ◁ ○ ▭ | ❌ non testé |
| **Mode Waze** : compilation avec Shizuku API 13.1.5 (minSdk 24) | ✅ compilé |
| Mode Waze, banc `VdMain` (shell adb, sans Shizuku) sur le **vrai téléphone** (Redmi Note 13 5G, Android 15 HyperOS) : écran virtuel créé, Réglages puis Waze rendus en 800x480 ; glissé et appui par accessibilité sur l'écran virtuel (carte déplacée, menu ouvert) ; Retour par injection shell ; écran principal non touché | ✅ testé |
| Mode Waze par **Shizuku** sur le vrai téléphone (démarré par `TEST_WAZE`) : service shell remis à l'appli, Waze sur l'écran virtuel ; `:8080` sert la page, `/snapshot.jpg` et `/stream.mjpg` (environ 10 images/s) ; `/input` tap (accessibilité), back (injection), home ignoré | ✅ testé |
| Arrêt du mode Waze : plus de processus `app_process`, écran virtuel libéré, Waze revenu en plein écran sur le téléphone, port fermé. Réinstallation de l'appli pendant le mode : nettoyage identique | ✅ testé |
| Écran du téléphone **éteint** (veille) : environ 10 images/s à 5 s et à 28 s, l'appui marche toujours | ✅ testé (courte durée) ; ❌ veille longue non testée |
| Bouton Démarrer en mode Waze touché à la main (le broadcast lance le même service) ; mode écran du téléphone après ces changements | ❌ non testé |
| Mode Waze dans la voiture (QtWebKit) ; autres versions d'Android que 15 | ❌ non testé |

Remarque : dans l'émulateur, pendant la capture, l'écran de SmegMirror apparaissait noir, y compris
sur `adb screencap`. Le défaut vient donc de l'affichage de l'émulateur, pas de l'appli : les
autres applis (Réglages) étaient capturées normalement.

## Arborescence

```
SmegMirror/
  app-debug.apk               APK prêt à installer
  build_sdk.sh                compilation sans Gradle
  build.gradle, settings.gradle   variante Gradle (non vérifiée)
  ci/build-apk.yml            exemple GitHub Actions (non exécuté)
  debug.keystore              clé de débogage locale (à conserver)
  LICENSE                     MIT + notice vitRemote
  src/main/AndroidManifest.xml
  src/main/java/fr/smeg/mirror/
    MainActivity.java         écran unique : réglages, Démarrer/Arrêter, IP, état du tactile
    HttpServer.java           serveur HTTP fait main (sans dépendance Android)
    Page.java                 page HTML (MJPEG / JPEG, ES3)
    FrameSource.java          interface entre le service et le serveur
    TouchService.java         service d'accessibilité : gestes et touches globales
    Coords.java               conversion image 800x480 -> écran réel (sans dépendance Android)
    WazeService.java          mode Waze : service au premier plan, HTTP, tactile vers l'écran virtuel
    VdStarter.java            point d'entrée shell (app_process) lancé par Shizuku
    VdProvider.java           reçoit le binder du service shell (uid 2000/0 seulement)
    VdService.java, VdClient.java   protocole Binder fait main appli <-> shell
    VdEngine.java             écran virtuel, lancement de Waze, rognage, JPEG, injection (shell)
    VdFrameSource.java        FrameSource alimentée par le service shell
    ShellEnv.java             contexte « com.android.shell » (adapté de scrcpy)
    VdMain.java, TestReceiver.java   bancs d'essai par adb
  libs/                       Shizuku API 13.1.5 (AAR, MIT)
  licenses/                   licences scrcpy (Apache 2.0) et Shizuku API (MIT)
  src/main/res/xml/touch_config.xml, res/values/strings.xml   configuration et description du service
  test-pc/                    banc d'essai PC du serveur (mire factice) + CoordsTest
```

## Interface et barre Android (11/12/2026)
- Écran en 3 onglets sans défilement : **Accueil** (Shizuku et contrôle tactile en vert / rouge ; toucher une carte rouge ouvre
  le réglage à corriger ; gros bouton EN MARCHE (vert) / ARRÊTÉ (rouge) qui démarre ou arrête), **Réglages**, **Stats**.
  Thème clair / sombre : celui du téléphone, ou forcé (Réglages > Thème).
- Réglage « Barre Android forcée et coupée de l'image » (DÉSACTIVÉ par défaut depuis le 11/12 : vide la barre d'état du téléphone sous HyperOS, réparé par `adb shell am crash com.android.systemui`) : écran virtuel 800x528 avec sa propre barre
  Retour / Accueil / Récents (drapeau SHOULD_SHOW_SYSTEM_DECORATIONS, sans dépendre de « Forcer le mode bureau »), barre forcée
  visible (`settings secure nav_bar_force_visible=1`, remis à la valeur d'origine à l'arrêt, valeur notée dans
  `/data/local/tmp/smegmirror_nav_old` si le processus shell est tué) ; seules les 480 lignes du haut partent en JPEG.
- Limite vérifiée sur le téléphone (Android 15, Waze 5.29, targetSdk 36) : Waze dessine SOUS la barre (bord à bord imposé,
  `am compat` refusé sur appli non déboguable) ; sur l'accueil de Waze le champ « Où va-t-on ? » est coupé à moitié.
  Barre opaque = sans effet sur la mise en page ; fenêtre redimensionnée = refusée en plein écran, mini-fenêtre flottante en freeform.
  Réglage désactivé = ancien comportement (800x480 sans rognage).
- Banc : `SMEG_FORCE_NAV=0` (ancien mode), `SMEG_CROP=528` (image entière, contrôle).
