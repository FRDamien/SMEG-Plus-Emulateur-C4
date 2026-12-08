# Étude de faisabilité : mettre à jour Qt / QtWebKit dans le SMEG+ (5.43.A.R2)

Date : 08/12/2026. Étude en lecture seule : aucun fichier du firmware n'a été modifié.
Fichiers examinés : `SMEG_PLUS_UPG/NAV/AppBin/f_BigQuick.bin.dec` (flux 1, chargé à 0x01000000),
`f_BigQuick_2.bin.dec` (flux 2, chargé à 0x04c00000), `ghidra_scripts/nav_symbols.sym`,
`ghidra_scripts/nav_internet_symbols.sym`, `NAV/Application/PKG/abs_symbols*.txt.gz`,
`NAV/Application/CCOD/libcheatcode_*.out`. Toutes les adresses ci-dessous sont des adresses en
mémoire (adresse = base du flux + position dans le fichier `.dec`).

## Résumé

Mettre à jour Qt ou QtWebKit n'est **pas réaliste** sur ce firmware, et ne résoudrait de toute
façon pas le problème : **aucune version de QtWebKit, même la dernière, n'affiche le MJPEG
(`multipart/x-mixed-replace`) dans un `<img>`**. Le correctif correspondant (bug WebKit 47059,
2010) n'a jamais été intégré. La meilleure voie reste celle déjà en service : des images JPEG
successives demandées par la page. Il vaut mieux travailler à réduire le volume envoyé, car le
lien Bluetooth (environ 25 Ko/s) est la vraie limite.

## 1. Où se trouve Qt, et quelle version

### 1.1 Qt 4.5.2 est lié statiquement dans le flux 1, l'application principale

« Lié statiquement » veut dire que le code de Qt est copié dans le même gros fichier que
l'application Citroën/Magneti Marelli, à des adresses fixes. Ce n'est pas une bibliothèque séparée
qu'on pourrait remplacer.

Preuves :
- À l'adresse `0x031DF5F4` du flux 1, la chaîne `4.5.2` est suivie de `QT_FATAL_WARNINGS` et de
  `ASSERT failure in %s: "%s", file`. C'est la chaîne de version que renvoie `qVersion()` dans
  QtCore.
- À l'adresse `0x031E7AFC` du flux 1 : `Qt for Embedded Linux 4.5.2 does not support tool windows
  with frames`. Le SMEG utilise donc la variante « embarquée » de Qt (QWS, le serveur graphique
  propre à Qt), portée sur VxWorks.
- À l'adresse `0x0307D044` du flux 1 se trouve une table d'horodatages de compilation :
  `QtLight Link Timestamp : Jun 18 2013 17:53:23`, `QtCore Timestamp : juin 17`,
  `QtGui Timestamp : juin 18`, `QtOpenGL`, `QtXml`, `QtSql`, `qgfxpvregl` (pilote graphique
  PowerVR EGL), `qwskimkbddriver` (pilote clavier), et les greffons d'images `qtga`, `qjepg`
  (sic), `qgif` et `qmmr` (format maison). On y trouve aussi `QtNetwork Timestamp : févr. 28`.
  Les dates en français montrent que Magneti Marelli a compilé Qt lui-même.
- Aucune chaîne `qt_version` ni `QT_VERSION` n'est présente. La version est uniquement connue par
  les chaînes ci-dessus.

Modules Qt du flux 1, avec leur zone d'adresses (d'après `nav_symbols.sym`) :

| Module | Exemples de classes | Adresses (environ) |
|---|---|---|
| QtCore | QObject, QString, QThread, QCoreApplication, QIODevice | 0x0197E000 – 0x01A9xxxx (QObject jusqu'à 0x021BC1FC) |
| QtGui + QWS | QApplication 0x01AC622C, QWidget 0x01AE8FCC, QPainter, QImage 0x01B1AAA4, QWSServer 0x01AB1AF8, QScreen 0x01A9A390, QGraphicsScene 0x01DB0ACC | 0x01A9xxxx – 0x0224xxxx |
| QtXml | QXmlStreamReader 0x01A84FE0, QDomDocument 0x01E20454 | dispersé |
| QtSql | QSqlDatabase 0x01E470C8 | 0x01E47xxx |
| QtNetwork (avec SSL) | QHttp 0x01E8E720, QNetworkAccessManager 0x01EAC354, QTcpSocket, QSslSocket 0x01F0F140 | 0x01E8E720 – 0x01FA85B4 (1 404 fonctions) |
| Greffons d'images | QGifHandler 0x01E88CD4, QJpegHandler 0x01E69244, QPngHandler 0x01B41C08 | |

Au total, environ 18 900 fonctions Qt sont nommées dans le flux 1. Plusieurs modules sont
**absents** : QtScript, QtSvg, QtDBus, Phonon, ainsi que les classes QMovie et QMngHandler.

### 1.2 QtWebKit (WebKit 527+ de Qt 4.5) est dans le flux 2, le module Internet

- À l'adresse `0x058B6DA8` du flux 2 : `QtWeb Link Timestamp : %s %s` / `Jun 18 2013` / `17:53:29`
  / `QtWebKit Timestamp : juin 4`.
- À l'adresse `0x058A7E97` : l'agent utilisateur réel,
  `Mozilla/5.0 (QtEmbedded;U;VxWorks;LANG###) AppleWebKit/527+(KHTML, like Windows CE; IEMobile 6.12)Qt/4.5.2`.
  À l'adresse `0x058B5EE4` : le modèle d'origine de Qt, `... AppleWebKit/%WebKitVersion% (KHTML,
  like Gecko, Safari/419.3)`, près de `addon/src/C_Addon_WebPage.cpp`.
- « 527+ » correspond au WebKit livré avec Qt 4.5, un instantané de WebKit du début de 2009. On
  trouve aussi `Copyright (C) 2009 Apple Inc.` à l'adresse `0x059A2A9E`.

Organisation du flux 2 (15,25 Mo ; d'après son en-tête, code de 0xE50DF8 octets et données de
0x2B5E1 octets) :

| Zone | Contenu | Adresses |
|---|---|---|
| Code Magneti Marelli du navigateur | `C_HMI_INT_APP_BASE`, `C_BCM_BROWSER_SERVER`, `C_Addon_BrowserWrapper` (105 symboles), `C_Addon_JavascriptInterface`, `C_Addon_NetworkManager`, `C_Addon_WebPage`, `C_Addon_WebView`, `C_Addon_CookieJar`, `BRO_*` | 0x04C00000 – environ 0x04D65000 (1 156 fonctions nommées) |
| QtWebKit | WTF (803 fonctions, à partir de 0x04D75B2C), JavaScriptCore `JSC::` (1 944 fonctions, de 0x04D77988 à 0x05822C34), API publique `QWebPage`/`QWebFrame`/`QWebView`/`QWebSettings`/`QWebPluginFactory` (372 fonctions, de 0x052DE964 à 0x05601724) | 0x04D65000 – environ 0x05A50000 |

WebCore, le cœur de WebKit, n'a **aucun symbole exporté**. Son code est pourtant bien présent :
on trouve ses noms de types C++ (`N7WebCore11ImageLoaderE`, `N7WebCore15HTMLImageLoaderE`,
`N7WebCore20QNetworkReplyHandlerE`, `N7WebCore20ResourceHandleClientE`,
`N7WebCore26NetscapePlugInStreamLoaderE`) et les métadonnées Qt de `WebCore::QNetworkReplyHandler`
(emplacements `finish()`, `sendResponseIfNeeded()`, `forwardData()`) à l'adresse `0x058D87A0`.

## 2. Comment le code appelle Qt : adresses fixes, et un chargeur dynamique limité

### 2.1 Les appels se font par adresses absolues

Le code est compilé en « appels longs » : au lieu d'un saut relatif `bl`, chaque appel charge
l'adresse complète de la fonction (`lis` + `addi`), puis saute avec `mtctr` + `bctrl`. On le
constate dans le flux 2 : il contient seulement 937 sauts `bl`, mais 221 592 instructions `bctrl`
et 157 709 séquences d'appel long décodées. L'adresse de chaque fonction Qt appelée est donc
**inscrite en dur dans le code** à des centaines de milliers d'endroits.

Comptage des appels d'un flux vers l'autre (script `lc.py`, en lecture seule) :
- **Du flux 2 vers le flux 1** : 18 337 appels vers 1 994 fonctions différentes. Parmi elles,
  929 sont des fonctions Qt de QtCore, QtGui et QtNetwork (QString, QPainter, QList, QWidget,
  QVariant, QXmlStreamReader, QNetworkCookie, QUrl, QFont, QPixmap, QImage, QImageReader,
  QNetworkAccessManager, QSslCertificate…). Les autres sont des fonctions Magneti Marelli
  (`C_SYSTOOL_SSM`, `C_DBUS_INTERFACE`, `CMMString`, `CMMSQLDataBase`…), la bibliothèque C++
  standard (Dinkumware) et sqlite.
  - QtWebKit seul appelle 920 fonctions du flux 1, dont 829 fonctions Qt (4 085 appels).
  - Le code Magneti Marelli du flux 2 fait 14 252 appels vers 1 161 fonctions du flux 1.
- **Du code Magneti Marelli du flux 2 vers QtWebKit** : 1 151 appels vers 157 fonctions (API
  `QWeb*` et fonctions Qt intégrées).
- **Du flux 1 vers le flux 2** : aucun appel direct. Le flux 1 n'accède au module Internet que par
  la table de symboles, comme expliqué ci-dessous.

Conséquence : QtWebKit (flux 2) dépend de la disposition **binaire exacte** de Qt 4.5.2 du flux 1,
c'est-à-dire de la taille des objets, de l'ordre des tables de fonctions virtuelles et des
adresses. De son côté, le flux 1 contient environ 33 700 fonctions Magneti Marelli compilées avec
les en-têtes de Qt 4.5.2.

### 2.2 Un chargeur dynamique existe, mais il ne sert qu'à de petits modules

- Le flux 1 contient une bibliothèque maison `DL_Library` (« version 2.0.0 »), autour de
  l'adresse `0x02F0322C` : `dlopen : running symbol '_init'`, `dlsym : Symbol '%s' not found !`,
  `dlFindSymByModule`, `MMdlopen(%s,%d)`, `Symbols file of CCCOD [%s] is not aligned with
  application`. Elle s'appuie sur le chargeur de VxWorks (`moduleInfoGet`).
- `download_allsymbol` (adresse `0x02E77208`) et `SSM_DownloadAllSymbol` (0x0100E838) chargent dans
  la table de symboles de VxWorks les fichiers `/SYSTEM/Application/PKG/abs_symbols_base.txt.gz`,
  `abs_symbols.txt.gz` (le flux 2, 7 271 symboles), `abs_symbols_light.txt.gz` et
  `abs_symbols_nav.txt.gz`. Fonctions d'initialisation : `InitializeMetaNav`, `InitializePkgQtMw`,
  `InitializePkgCoreHmi`, `InitializePkgWWW` (début du flux 2, 0x04C00224).
- Les seuls modules réellement chargés dynamiquement sont les « codes de triche » :
  `Application/CCOD/libcheatcode_*.out` (28 fichiers). Ce sont des fichiers ELF PowerPC
  relogeables de 1 à 2 Ko (`.inf` : `TYPE:RELOCABLE`). Par exemple, `libcheatcode_AFTT.out` importe
  `SYSTOOL_logError`, `C_OBJ_PTR_Table::GetObjPtr` et `C_MODULE_TUNER::Cmd_cheat_code_AFTT_triggered`,
  qui sont résolus par nom grâce aux fichiers `abs_symbols`.

On pourrait donc en principe charger **un petit module ELF supplémentaire** qui appellerait des
fonctions existantes par leur nom. En revanche, ce chargeur ne permet pas de remplacer QtWebKit :
le code déjà présent appelle QtWebKit et Qt par des adresses écrites en dur, pas par nom. De plus,
ce n'est pas ainsi que le flux 2 est chargé : il est livré déjà placé à 0x04C00000, dans
f_BigQuick.bin.

## 3. Versions de Qt compatibles avec VxWorks, et support du MJPEG

- **Qt 4.6 et 4.7** : port non officiel (`mkspecs/unsupported/vxworks-ppc-g++` et
  `vxworks-simpentium-g++`, plus `-dcc` jamais testé), testé sur **VxWorks 6.7 en mode noyau**,
  sur PowerPC, avec le GCC de Wind River. Le mode RTP (processus séparés de VxWorks) n'est pas
  géré, et les « bibliothèques partagées » ne sont que des objets partiellement liés, chargés par
  le chargeur de VxWorks. La documentation de ce port ne mentionne pas QtWebKit.
- **Qt 4.8.3 et suivants** : support **officiel de VxWorks, mais seulement dans la version
  commerciale** (annonce Qt de septembre 2012). Qt 4.8 est livré avec **QtWebKit 2.2**
  (WebKit 534.34) ; QtWebKit 2.3 est sorti à part en 2013. Aucune source ne confirme que QtWebKit
  ait été pris en charge sur VxWorks. Le SMEG, avec Qt 4.5.2, est antérieur à tout port public :
  Magneti Marelli (ou Nokia pour eux) a porté Qt et QtWebKit eux-mêmes, avec un pilote PowerVR
  (`qgfxpvregl`), un greffon d'image maison (`qmmr`) et des ajouts (`Image size: greater than
  ImageValues::maxBytes, Canceled image`, adresse 0x059AFE10).
- **Qt 5 et 6** : VxWorks 7 seulement, en version commerciale, sans QtWebKit.
- **MJPEG dans `<img>`** : **aucune version de QtWebKit ne le gère.** Le bug WebKit 47059,
  « [Qt] Handle multipart images » (2010), proposait de découper la réponse multipart dans
  `WebCore/platform/network/qt/QNetworkReplyHandler.cpp`. Il n'a **jamais été intégré** : il a été
  fermé en 2014 avec le statut INVALID, lors du transfert des bugs Qt. Le rapport Qt QTBUG-40834
  (2014) signale encore que QtWebKit n'affiche pas un flux MJPEG dans `<img>`. Le bug WebKit 68979
  le confirme : « QtWebKit n'a pas de support multipart ». **Mettre à jour Qt n'apporterait donc
  rien pour le MJPEG.**

Sources : [Notes de plateforme Qt 4.7 pour VxWorks](https://docs.huihoo.com/qt/4.7/platform-notes-vxworks.html),
[Qt Commercial 4.8.3 avec support officiel de VxWorks](https://qt.io/blog/2012/09/13/qt-commercial-4-8-3-released-with-official-support-for-vxworks),
[WebKit bug 47059](https://bugs.webkit.org/show_bug.cgi?id=47059),
[WebKit bug 68979](https://bugs.webkit.org/show_bug.cgi?id=68979),
[QTBUG-40834](https://bugreports.qt-project.org/browse/QTBUG-40834),
[Qt pour VxWorks (Qt 5)](https://doc.qt.io/qt-5.12/vxworks.html).

## 4. Approches possibles

### (a) Remplacer tout le flux 2 par une version recompilée

- Ce qu'il faudrait : recompiler QtWebKit **et** le code Magneti Marelli du navigateur
  (`C_HMI_INT_APP_BASE`, `C_Addon_*`, `C_BCM_BROWSER_SERVER`, `BRO_*`), soit environ 1,4 Mo de code
  dont nous n'avons pas le source. Ce code fait 14 252 appels vers le flux 1, et le flux 1 le pilote
  par DBUS et par sa table de symboles. Il faudrait aussi la chaîne de compilation de Wind River
  pour VxWorks 6.7, avec la même bibliothèque C++ (Dinkumware) et les mêmes options (appels longs,
  petites zones de données `_SDA_BASE_`).
- Si l'on garde Qt 4.5.2 dans le flux 1 : seul un QtWebKit de même génération est compilable, donc
  aucun gain.
- Un QtWebKit 2.2 exige Qt 4.7 ou 4.8, donc un nouveau QtCore et un nouveau QtGui. Cela implique
  de remplacer aussi le flux 1, qui contient environ 33 700 fonctions Magneti Marelli compilées
  contre Qt 4.5.2. Sans leur source, c'est **impossible**.
- Taille et mémoire : QtWebKit 2.2 est nettement plus gros (souvent 20 Mo ou plus de code, plus la
  mémoire vive), alors que le SMEG déclenche déjà son alerte mémoire (`C_BCM_OOM`, seuil de 30 Mo
  pour le plus grand bloc libre).
- **Faisabilité : nulle en pratique.** Effort : plusieurs mois-personne, même avec les sources.
  Risque : élevé (écran Internet inutilisable, plantages, redémarrages en boucle). L'outil de mise
  à jour `upgrade.out` est hors de f_BigQuick, donc une reprise par la clé USB resterait
  probablement possible, mais ce n'est pas garanti.

### (b) Remplacer seulement QtWebKit dans le flux 2, en gardant la même interface binaire

- Le code Magneti Marelli appelle 157 fonctions de QtWebKit par leur **adresse**, et compte sur la
  disposition interne des objets (`QWebPage`, `QWebView`, `QWebFrame`, signaux et emplacements
  Qt). Un QtWebKit recompilé aurait d'autres adresses, d'autres tailles d'objets et d'autres
  tables virtuelles. Il faudrait réécrire les adresses de toutes les séquences d'appel long du
  code Magneti Marelli (faisable avec un script) et garantir des dispositions d'objets
  identiques, ce qui est impossible si la version change.
- Une version plus récente exige un Qt plus récent : on retombe sur le blocage de (a). Seul un
  autre QtWebKit **de génération 4.5** serait compatible, et il ne gère pas le MJPEG non plus.
- **Faisabilité : irréaliste** pour un gain nul. Risque : élevé.

### (c) Modifier le QtWebKit actuel pour qu'il gère `multipart/x-mixed-replace` dans `<img>`

Ce qui existe dans le binaire :
- La chaîne `multipart/x-mixed-replace` (adresse 0x059AFDB0) est utilisée par 3 fonctions :
  0x050E3D78, 0x050E700C et **0x050F15CC**. Cette dernière ressemble à
  `SubresourceLoader::didReceiveResponse` : si le type de la réponse vaut
  `multipart/x-mixed-replace`, elle met un indicateur à 1 dans l'objet (`stb 1, 0x1dc(r31)` à
  0x050F1634), puis prévient le client par sa table virtuelle (`+0x10`). **WebCore sait donc déjà
  traiter une réponse multipart.**
- Ce qui manque se trouve dans la couche réseau propre à Qt, `WebCore::QNetworkReplyHandler`
  (métadonnées à 0x058D87A0, emplacements `forwardData()` et `sendResponseIfNeeded()`). Elle
  transmet le flux brut sans le découper aux frontières. L'image reçoit alors un mélange
  d'en-têtes et de JPEG, qu'elle ne sait pas décoder. Il n'existe pas de `MultipartHandle` (ce
  module, ajouté plus tard, ne concerne que le portage cURL de WebKit).
- Pour corriger, il faudrait écrire en assembleur PowerPC, dans une zone libre du flux 2, un
  découpeur de parties. Il devrait lire la frontière (`boundary`), puis pour chaque partie créer
  une nouvelle `ResourceResponse`, appeler `didReceiveResponse`, transmettre les octets d'une seule
  image et vider le tampon. C'est l'équivalent des correctifs jamais intégrés du bug 47059, mais
  **sans aucun symbole WebCore** : il faudrait retrouver à la main les fonctions et la disposition
  des objets `ResourceResponse`, `ResourceHandleClient` et `SubresourceLoader`. La surveillance
  mémoire de Magneti Marelli (`ImageValues::maxBytes`, `C_BCM_OOM`) s'ajoute aux risques : un flux
  continu fait grossir la mémoire.
- **Faisabilité : possible en théorie.** Effort : plusieurs semaines de rétro-ingénierie et de mise
  au point dans QEMU. Risque de rendre l'autoradio inutilisable : faible, car le flux 2 seul est
  concerné, les outils `repack_smeg.py` et QEMU savent déjà le traiter, et la reprise se fait par
  la clé USB. Risque de plantage de la page Internet : élevé.
- **Gain attendu : faible.** Les mesures en voiture du 08/12 donnent environ 1,5 image/s pour
  11 à 20 Ko par image, soit 20 à 27 Ko/s. C'est la **limite du lien Bluetooth**, et un flux MJPEG
  n'augmente pas ce débit. Le MJPEG économiserait seulement l'aller-retour de la demande d'image
  (environ 600 à 700 ms entre la fin d'un envoi et la demande suivante). La page actuelle, avec
  deux demandes en cours en même temps, en masque déjà une partie.

### (d) Autres voies

- **GIF animé « sans fin »** : QtWebKit décode les GIF via QImageReader et `qgif`, présents dans le
  flux 1. Mais chaque image doit être réduite à 256 couleurs, ce qui donne des fichiers plus gros
  que le JPEG pour une capture de Waze. WebKit garde aussi les images décodées en mémoire : un flux
  infini déclencherait l'alerte mémoire. Le décodage progressif dans QtWebKit 4.5 n'est pas
  garanti. **Déconseillé**, même si un essai dans QEMU ne coûterait presque rien.
- **MNG ou APNG** : `video/x-mng` apparaît dans la table des types (0x059B2784), mais aucun
  greffon `qmng` n'est présent (pas de `QMngHandler` dans le flux 1). L'APNG n'existe pas dans
  WebKit 527. **Impossible.**
- **`<object>` ou `<embed>`** : `QWebPluginFactory` existe dans QtWebKit (0x052FC168), mais le code
  Magneti Marelli n'en fournit aucune implémentation : aucune classe `C_Addon_*` n'en dérive, et
  `setPluginFactory` (0x052E63A4) n'est jamais appelé par lui. Les greffons Netscape ne sont pas
  chargeables sur VxWorks avec Qt Embedded. **Impossible sans écrire une fabrique de greffons en
  assembleur.**
- **`C_Addon_NetworkManager`** (le QNetworkAccessManager de Magneti Marelli) ne remplace pas
  `createRequest`. Il gère seulement le SSL, les codes HTTP et les certificats, donc il n'offre pas
  de point d'accroche simple pour découper un flux.
- **Petit module ELF chargé par `dlopen`**, comme les codes de triche : c'est techniquement possible
  pour ajouter du code C compilé avec un GCC PowerPC à la place de l'assembleur. Cela pourrait
  servir si l'on choisissait quand même (c), mais il faut un compilateur compatible (bibliothèque
  Dinkumware, petites zones de données) et un mécanisme pour déclencher son chargement.
- **Voies utiles pour la fluidité (côté SmegMirror, sans toucher au SMEG)** :
  1. réduire le volume par image (qualité JPEG 25, largeur 560 px), déjà prévu ;
  2. découper l'écran en tuiles (plusieurs `<img>`) et ne renvoyer que celles qui ont changé.
     Avec Waze, seule une partie de l'écran bouge à chaque instant, ce qui réduirait fortement les
     Ko/s, le vrai goulot d'étranglement ;
  3. éventuellement un Raspberry Pi en USB (EEM) pour sortir du Bluetooth (voir agent.md, § 16).

## 5. Recommandation

**Ne pas mettre à jour Qt ni QtWebKit, et ne pas investir dans le MJPEG.**
1. Qt 4.5.2 est lié statiquement dans le flux 1, avec environ 33 700 fonctions Magneti Marelli
   compilées contre lui. QtWebKit (flux 2) l'appelle par adresses fixes : 18 337 appels vers 1 994
   fonctions du flux 1, dont 929 fonctions Qt. Changer de version impose de recompiler du code dont
   nous n'avons pas le source.
2. Même la dernière version de QtWebKit (2.2/2.3, avec Qt 4.8) ne gère pas le MJPEG dans `<img>`
   (bug WebKit 47059 jamais intégré, QTBUG-40834).
3. En voiture, la limite est le débit Bluetooth (20 à 27 Ko/s), pas le mode de transport des
   images. Le MJPEG ne ferait gagner qu'une partie du délai entre les demandes.

Il faut garder le mécanisme actuel (JPEG successifs, URL tournantes, deux demandes en même temps)
et faire porter l'effort sur la réduction du volume : qualité et taille d'image, puis envoi des
seules tuiles modifiées. L'option (c), modifier `QNetworkReplyHandler`, ne vaut la peine que si
l'on supprime un jour la limite Bluetooth (lien USB EEM) et que l'aller-retour devient le facteur
limitant. Même dans ce cas, un nouvel essai de connexion maintenue ouverte (keep-alive) côté téléphone serait plus
simple à tenter d'abord.
