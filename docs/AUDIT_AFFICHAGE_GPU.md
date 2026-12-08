# Audit : afficher le mirror par le GPU du SMEG plutôt que par le processeur

Date : 08/12/2026. Firmware NAV 5.43.A.R2 (f_BigQuick @0x01000000), module navigateur (f_BigQuick_2 @0x04c00000).
Sources : table des symboles, décompilation `decomp/NAV`, balayage des appels (`bl`) dans le binaire, mémoire de l'émulateur.

## 1. Matériel et pilotes

| Élément | Constat | Preuve |
|---|---|---|
| Processeur | PowerPC e300c4, un cœur, environ 400 MHz | machine QEMU, `vxPvrGet` |
| GPU | PowerVR **MBX** (OpenGL ES 1.1) | `sysGetMbxGpxClock`, pilote `pvrQwsDisplay`, textures PVRTC |
| Écran | contrôleur DIU, pilote vxBus | `vxbDiuRegister` (noyau) |
| Décodeur JPEG/vidéo matériel | **aucun** | aucun pilote, JPEG = libjpeg logiciel |

## 2. Comment l'IHM est affichée aujourd'hui

- Qt 4.5.2 « Embedded » avec le pilote d'écran **PvrEglScreen** (`PvrEglScreen`, `PvrEglWindowSurface`, `PvrEglScreenSurfaceFunctions::createNativeWindow`).
- `C_GUI_WindowManager` crée une **QGraphicsView dont le viewport est un QGLWidget** (`QGLWidget::QGLWidget` puis `QAbstractScrollArea::setViewport`, mode `FullViewportUpdate`).
  → Toute l'interface est peinte par **QOpenGLPaintEngine** (GLES 1.1) sur le MBX. **Le GPU fait déjà l'affichage final.**
- Les images du thème sont des textures **PVRTC 4 bpp** (fichiers `.mvr`, `QPixmap::loadMvr`, `QMvrtcPixmapData`). Elles vont dans le GPU sans décodage par le processeur : c'est pour ça que l'IHM d'origine est fluide.
- La carte du GPS : moteur V3D (2 282 fonctions), géométrie envoyée au GPU.

## 3. Pourquoi le mirror est lent

- Le navigateur est un `QWebView` placé dans un **`QGraphicsProxyWidget`** (`C_GUI_WebView::processMessage`).
- Pour chaque image du mirror :
  1. WebKit **décode le JPEG** sur le processeur (libjpeg, 800x480) ;
  2. il repeint la page via le proxy ;
  3. Qt **téléverse une nouvelle texture** 800x480 dans le GPU (conversion + `glTexImage2D`, faits par le processeur) ;
  4. le GPU affiche.
- Mesuré : environ 0,45 s par image 800x480, proportionnel aux pixels et pas aux octets (test de débit du 08/12).
- **Pas de WebGL** ni de composition accélérée dans ce navigateur (aucun symbole `WebGL`, `GraphicsContext3D` ou `GraphicsLayer`). Le canvas 2D est logiciel.
- Mécanisme de plugin (`QWebPluginFactory`) présent mais aucune fabrique installée par le SMEG.

## 4. Ce qui existe déjà et qui passe par le GPU

### 4.1 Les fonctions OpenGL ES du MBX

Elles sont toutes dans le firmware à des adresses fixes (`nav_symbols.sym`) :

- `glTexImage2D`, `glTexSubImage2D` : texture classique, mise en forme par le processeur.
- `glCompressedTexImage2D` / `glCompressedTexSubImage2D` : **PVRTC, aucun travail du processeur**.
- `glDrawTexiOES` / `glDrawTexfOES` : copie directe d'une texture vers un rectangle de l'écran.
- `glTexBindStreamIMG`, `glGetTexStreamDeviceNameIMG` : flux vidéo IMG (tampon vu comme texture sans copie). Aucun appelant dans l'appli ; périphérique de flux non trouvé.
- EGL complet : `eglCreateWindowSurface`, `eglCreatePixmapSurface`, `eglCreatePbufferSurface`, `eglSwapBuffers`…
- Aujourd'hui, seul Qt les appelle : `QEglContext`, `QGLWindowSurface`, `QGLPixmapData`, `QGLContextPrivate::bindCompressedTexturePVR`.

### 4.2 Le chargeur d'images natif de l'IHM (la découverte clé)

`C_GUI_SubWidgetImage::setImage(chemin)` charge l'image dans un **thread à part** : `C_GUI_ImagesLoader::update` @02235338. Il choisit selon le nom du fichier :

| Le chemin contient | Traitement | Travail du processeur |
|---|---|---|
| `.pvr` | `QPixmap::loadFromPvrData` → `QPvrtcPixmapData` → `glCompressedTexImage2D` (en-tête PVR v2 de 52 octets) | **quasi nul** (lecture du fichier) |
| `.raw` + taille | `QImage(données, l, h, Format_RGB16)` = **RGB565 brut** | lecture + téléversement, **pas de décodage** |
| `.mvr` | format du thème (PVRTC) | quasi nul |
| autre (`.jpg`…) | `QImageReader` avec `setScaledSize` (JPEG décodé directement en petit) | décodage |

Pour changer l'image d'un widget à partir d'un chemin, l'IHM a déjà les fonctions et les messages nécessaires :

- `C_GUI_BaseWidget::setBackgroundPathRaw(chemin, taille)` @020a0098, `setPictoPathRaw` @0209d110, `setPictoPath`, `setBackgroundPath`.
- Les messages correspondants : `C_HMI_ToVideoMessage::CreateUpdateBackgroundRawPath`, `CreateUpdatePictoRawPath`, `CreateUpdatePictoPath`.
- Pièges vus dans le code :
  - `setImage` ignore un chemin identique au précédent, donc il faut alterner les noms (`f0.raw`, `f1.raw`…).
  - Le chargement est asynchrone (signal `tileDone`).

### 4.3 Lire des fichiers par le réseau : NFS est dans le noyau

- Noyau VxWorks : client **NFS v2/v3** (`nfsMount` @0047957c, `nfsMountAll`, `nfs2Drv`, `nfs3Drv`, `nfsAuthUnixSet`). Pilotes **installés** : `nfs2DrvNum` = 9, `nfs3DrvNum` = 10 (lu en RAM, émulateur).
- Aussi : disques en RAM (`xbdRamDiskDevCreate`, `ramDevCreate`).
- Conséquence : un dossier du Pi monté sur le SMEG, par exemple `/pi`, devient un chemin de fichier normal pour le chargeur d'images. Pas besoin d'écrire de client réseau.

## 5. Les voies possibles, de la plus simple à la plus lourde

### Voie A : « widget image alimenté par fichiers » (recommandée pour commencer)

1. Le Pi exporte un dossier en NFS (tmpfs). Le téléphone ou le Pi y écrit les images en `.pvr` (PVRTC) ou en `.raw` (RGB565).
2. Le SMEG monte ce dossier : `nfsMount` par telnet pour l'essai (comme primaryns), puis par patch.
3. La fenêtre du mirror 8/62 reçoit un widget image plein cadre, comme le bandeau (thème).
4. Un petit code natif envoie à chaque image `UpdateBackgroundRawPath(8, 62, instance, "/pi/fN.pvr")`. Le chargeur de l'IHM fait le reste, dans son thread, et le GPU affiche.
5. Le tactile : on garde le crochet `SendTouchMessageToEH` (déjà maîtrisé), on lit (x, y) et on renvoie au téléphone.

- **Gain attendu** : plus de JPEG, plus de WebKit, plus de proxy. En PVRTC, le processeur ne fait que lire le fichier.
- **Reste à mesurer** :
  - débit NFS sur l'USB ;
  - latence du thread de chargement ;
  - taille de texture PVRTC acceptée par le MBX : puissance de 2, peut-être carrée, donc 1024x512 ou 1024x1024 pour 800x480 ;
  - coût de l'encodage PVRTC côté Pi ou téléphone.
- **Volumes** pour 800x480, par image et à 15 i/s :

  | Format | Par image | À 15 i/s |
  |---|---|---|
  | PVRTC 4 bpp | 256 Ko | 3,8 Mo/s |
  | PVRTC 2 bpp | 128 Ko | 1,9 Mo/s |
  | RGB565 | 750 Ko | 11 Mo/s |
  | RGB565 en 400x240 agrandi | 190 Ko | 2,8 Mo/s |

  → l'USB par le Pi est obligatoire (le Bluetooth, environ 25 Ko/s, est exclu).

### Voie B : OpenGL direct (performance maximale, plus lourde)

- Code natif (C compilé PowerPC, lié aux adresses fixes) qui garde une texture et la met à jour (`glCompressedTexSubImage2D` ou `glTexSubImage2D`), puis la dessine (`glDrawTexiOES`) dans la peinture de la fenêtre du mirror, avec le contexte GL de l'IHM.
- Pas de fichiers ni de thread de chargement. Il faut maîtriser l'état GL de QOpenGLPaintEngine et écrire un client réseau.

### Voie C : rester dans le navigateur

- Moins de pixels (400x240 agrandi, tuiles) : plafond estimé de 4 à 6 i/s.
- Le test du Pi du 08/12 va le chiffrer.

## 6. Possibilité de tester à la maison

L'émulateur QEMU fait passer les appels GLES du SMEG vers l'OpenGL du PC (`smeg_soft_gles.c`, décodeur PVRTC intégré). Il a aussi un réseau USB EEM vers WSL (`direct_eem.sh`). Les voies A et B sont donc testables fonctionnellement à la maison.

En revanche, la vitesse ne l'est pas : le processeur est émulé et le GPU est celui du PC.

## 7. Prochaines expériences (émulateur, sans toucher la voiture)

1. Serveur NFS dans WSL (unfs3) + `nfsMount` depuis le shell du SMEG émulé, puis lecture d'un fichier.
2. Widget image dans 8/62 + envoi d'un message `UpdateBackgroundRawPath` avec un `.raw`, puis un `.pvr` : l'image s'affiche-t-elle ?
3. Boucle d'images (f0/f1 alternés) déclenchée par code natif : fluidité fonctionnelle.
4. Puis mesure réelle en voiture (débit NFS, i/s), et choix entre la voie A et la voie B.

## 8. Résultats en émulateur (08/12, soir) : la voie A fonctionne

Fenêtre du mirror 8/62 + un **widget image 800x360** (type 3, gabarit = photo de contact du téléphone 6/8).
Le **type d'un « field » est le numéro de l'action** qu'il accepte : 0x13 (fond = chemin de fichier) et 0x27 (fond = chemin + taille, `.raw`).

Message envoyé au widget (mots gros-boutistes) :

| Action | Contenu |
|---|---|
| 0x27 (`.raw`) | [fenêtre][appli][0x27][instance][2n][chemin UTF-16][largeur][hauteur] |
| 0x13 (`.pvr`) | [fenêtre][appli][0x13][instance][2n][chemin UTF-16][1 octet][1 octet] |

Constats :

- **`.raw` (RGB565 gros-boutiste, 800x360, 576 000 octets) lu par NFS : affiché plein cadre.**
- **`.pvr` (PVRTC 4 bpp, en-tête PVR v2) : affiché par le GPU.** Il passe par `glCompressedTexImage2D` standard, que l'émulateur ne savait pas faire (seulement la variante du thème `…MM`) : ajouté au pont GL de l'émulateur.
- Le widget **garde les proportions** de l'image : 1024x512 donne 720x360, et 512x512 donne 360x360. Pour remplir 800x360, il faudra un widget aux proportions de la texture (par exemple 800x400) ou une image `.raw`.
- Encodeur PVRTC 4 bpp écrit (`emu/gui/pvrtc.py`, ordre Morton du décodeur de référence) : écart RMS 6,8/255 sur une mire.
- L'image est appliquée quand un message arrive pour la fenêtre du mirror (ouverture). Mirror ouvert, **rien n'arrive régulièrement**. Pour une vidéo, il faudra un **minuteur natif** qui relance le message (fichiers f0/f1 alternés).
- Montage NFS depuis le shell VxWorks avec une adresse numérique : OK (`nfsMount`).

Installation sans débogueur, comme en voiture (telnet) :

- le thème en RAM se trouve par `*(*C_GUI_Globals::g_guiManager + 0x10)` ;
- le code est rendu écrivable par `vmStateSet(…, 0x3f, 0x3f)`, puis synchronisé par `__clear_cache` ;
- les données sont lues par le SMEG lui-même sur le partage (`read`), puis vérifiées (`memcmp`) avant d'activer les branchements.

Envoyer des milliers de lignes de shell en rafale **perd des caractères** : écritures à de mauvaises adresses, constaté en émulateur. Il faut envoyer peu de lignes, à une par seconde.
