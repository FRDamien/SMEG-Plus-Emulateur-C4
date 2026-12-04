# SmegMirror : l'écran du téléphone sur l'autoradio SMEG+

SmegMirror est une petite appli Android (APK de 54 Ko, sans dépendance). Elle capture l'écran du
téléphone et le sert en HTTP sur le réseau local, en **MJPEG**, avec un repli en JPEG simple.

Le but est d'afficher l'écran du téléphone sur l'autoradio SMEG+ de la C4 Picasso. Le patch
« faux mirror screen » ouvre déjà le navigateur QtWebKit plein écran (800x480) sur une URL fixe
quand on fait un appui long sur la touche Internet. Il suffit de faire pointer cette URL vers le
téléphone, joint par le partage de connexion Bluetooth.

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
    MirrorService.java        service au premier plan, MediaProjection, ImageReader, JPEG
    HttpServer.java           serveur HTTP fait main (sans dépendance Android)
    Page.java                 page HTML (MJPEG / JPEG, ES3)
    FrameSource.java          interface entre le service et le serveur
    TouchService.java         service d'accessibilité : gestes et touches globales
    Coords.java               conversion image 800x480 -> écran réel (sans dépendance Android)
  src/main/res/xml/touch_config.xml, res/values/strings.xml   configuration et description du service
  test-pc/                    banc d'essai PC du serveur (mire factice) + CoordsTest
```
