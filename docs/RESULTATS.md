# Résultats en images

Toutes les images sont des **captures de l'émulateur** (QEMU, firmware SMEG+ 5.43.A.R2, profil Citroën C4 Picasso II). Il n'y a aucune photo de voiture. Le firmware n'est pas fourni : chacun utilise son propre paquet de mise à jour.


## Bandeau entièrement dans le SMEG, flèches colorées, liaison Wi-Fi avec le téléphone (paquet du 2026-12-19, émulateur)

![Bandeau sans Pi](captures/bandeau_sans_pi_1219.png)

La capture montre le mirror dans l'émulateur, **après un redémarrage sans le Pi** (aucun serveur NFS). Le bandeau est complet : ◀ rouge, consigne, ▶ bleu, logo radio, station, température extérieure et heure.

- **Le Pi n'apporte plus que l'image du téléphone.** La fenêtre du bandeau (`fen_<signature du thème>.bin`) et deux PNG de flèches sont ajoutés à `system.bin` (`repack/slim_c4.py --smeg`) et installés sous `/SYSTEM/Data_base/smeg/`. La tâche tSmegCp lit la fenêtre là, avant le premier `nfsMount`, et retente tant que l'installation échoue.
- **Les flèches sont des PNG affichés par chemin**, par l'action 0x13, la même que les logos radio. Elles sont posées sous des boutons transparents (évènements 2/3/5). Les deux messages sont préchargés dans le cache du crochet au démarrage, puis rejoués à chaque ouverture du mirror. Sens : ◀ rouge = monter, ▶ bleu = baisser ; ◀ ◀ ▶ donne 22,0 → 22,5.
- **Flocon :** le crochet laisse passer l'action 0x0a (visibilité) pour la seule image du flocon. Le SMEG l'affiche donc ou la cache lui-même (seulement par temps froid) ; elle n'est plus affichée en permanence. Le cache garde aussi les messages « masquer », que l'ancien test « mot nul = vide » jetait.
- **Vérifié :** installation complète avec un partage du Pi vide, puis redémarrage sans Pi. Comodo, Audio, Réglages et Aide interactive fonctionnent comme le 18/12.
- **Côté téléphone (SmegMirror) :**
  - le point d'accès Wi-Fi est allumé et surveillé (TetheringManager, type Wi-Fi, par le shell Shizuku) ;
  - l'appli est fermée avant d'être lancée sur l'écran virtuel : sinon Android ramène sa tâche existante sur l'écran du téléphone ;
  - le clavier s'affiche sur l'écran virtuel (`setDisplayImePolicy` LOCAL, comme scrcpy) ;
  - téléphone verrouillé, l'appli continue de tourner et de répondre au tactile.
- **Côté Pi :** le Wi-Fi n'est plus coupé en voiture. Débit mesuré en Wi-Fi : 7 images RAW 800×360 par seconde (≈ 4 Mo/s), contre 0,53 en partage USB.
- **Pas encore fait :** le tactile sur l'image du téléphone (voie native).

## L'onglet Internet devient le mirror, avec un bandeau d'après la maquette (paquet du 2026-12-18, émulateur)

![Bandeau maquette](captures/bandeau_maquette_1218.png)

**Le bandeau** reprend la maquette de l'utilisateur, de gauche à droite : ◀ sur fond rouge, la consigne de la clim, ▶ sur fond bleu, le logo de la radio, le nom de la station, puis la température extérieure au-dessus de l'heure. C'est toujours une fenêtre native du thème, installée en RAM par la tâche `tSmegCp` à partir d'un fichier du Pi. Changer la disposition ne demande donc pas de reflasher.

- **Pourquoi les flèches étaient invisibles :** le générateur de fenêtre écrivait les nœuds « picto » et « normal » avec le type 0. Le thème utilise 5 et 8, et le moteur ignore silencieusement un nœud mal typé. Une fois le type corrigé, les triangles du thème et le fond du bandeau s'affichent.
- **Le logo :** le moteur graphique ne redimensionne pas les images. Le crochet réécrit donc `…/logo/Large/…` (280 px) en `…/logo/Small/…` (48 px), le temps de l'envoi au bandeau.

![Consigne changée par le bandeau](captures/clim_par_bandeau_1218.png)

**◀ ▶ pilotent la clim sans ouvrir son écran :** dans le test, trois clics depuis le mirror ont fait passer la consigne conducteur de 22,0 à 21,5. Deux obstacles ont été levés :
- Les boutons doivent émettre les mêmes évènements que ceux de l'écran clim : appui, clic et relâché (2, 3 et 5).
- `C_HMI_DisplayScreen::HandleTouchMess` ignore un appui destiné à un écran qui n'est pas affiché. Un crochet laisse passer ce seul cas pour l'écran principal de la clim (`C_HMI_CLIMATE_F1_Z0`).

**L'onglet Internet ouvre le mirror** quel que soit le chemin : comodo, touche Internet, ou fin de marche arrière. Le crochet est placé en sortie de `C_HMI_ClientDesktopFsm::ShowApplication`. Quand le bureau passe à une autre appli, le mirror est fermé par `MenuPopupEnd`, la fermeture « officielle » qu'utilise la touche Audio. Des messages de fermeture fabriqués à la main n'atteignaient que le gestionnaire de menus du bureau. La méthode : `emu/wsl/trace_showapp.py`, `repack/patch_internet_mirror.py`.

**Vérifié dans QEMU après installation complète du paquet :** crochets lus depuis le flash, comodo vers le mirror puis vers l'écran suivant, touches de façade, Aide interactive. **Pas encore vérifié en voiture :** la consigne affichée dans le bandeau (l'émulateur ne la remplit pas) et le logo d'une vraie station RDS.

## ✅ Vidéo native « voie GPU » dans la vraie voiture (paquet du 2026-12-11, essai du 2026-12-15)

**Résultat :** Waze s'affiche dans le mirror du SMEG, avec le bandeau natif (radio, température extérieure, heure) en bas. Les images sont dessinées par le moteur graphique du SMEG lui-même, sans passer par le navigateur web.

**Le chemin d'une image :** le téléphone produit l'image (SmegMirror en mode RAW, RGB565 800x360). Le Pi la récupère par le partage USB du téléphone et la dépose dans un partage NFS. La tâche ajoutée au SMEG (`tSmegCp`) la copie en RAM. Le minuteur ajouté dans l'IHM l'envoie ensuite au widget vidéo.

**Ce qui a été vérifié après le flash :** le crochet est lu depuis la mémoire flash (3 mots conformes), la tâche `tSmegCp` est lancée et le minuteur bat. Le thème actif de la voiture est ELLIPTIC.

**Débit mesuré sur 66 s :**

| Mesure | Valeur |
|---|---|
| Images copiées par le SMEG | 35 |
| Images envoyées à l'écran | 35 |
| Images par seconde | 0,53 |
| Durée d'une copie dans le SMEG | 368 ms (capacité d'environ 2,7 images/s) |

Le facteur limitant est la liaison téléphone → Pi : le partage USB (RNDIS) débite environ 380 Ko/s, soit 1,5 s par image brute de 576 Ko. Le SMEG, lui, suit sans peine.

**Problèmes constatés, à corriger :**
- **Pas de tactile sur la vidéo native.** Les appuis passaient par la page web, qui est désormais recouverte par la fenêtre native.
- **Le flux du Pi demandait une image *nouvelle*** (`?wait=1`). Avec l'écran de Waze immobile, aucune image n'arrivait. Contourné pendant l'essai.
- **Le Pi ne redemande pas d'adresse DHCP** quand le téléphone se reconnecte en USB.
- **En mode RAW, SmegMirror sert de l'image brute à la page web**, qui l'attend en JPEG : le navigateur affiche une icône d'image cassée.
- **La liaison USB entre le Pi et le SMEG tombe régulièrement**, avec le Pi alimenté par le seul SMEG et des sous-tensions. Elle se rétablit en relançant la liaison côté Pi.

## Paquet C4 du 2026-12-06 et essai « en direct » (2026-12-07)

Retours de l'essai en voiture du week-end corrigés dans le paquet `c4_complet_2026-12-06.json` (26 patchs),
validé dans l'émulateur (installation native complète, 14/14 modifications relues en mémoire) :

| Point | Émulateur |
|---|---|
| Internet **court** → Waze (mirror) ; Internet **long** → fenêtre d'origine (Multicity Connect) | ✅ |
| Mirror **ouvert en roulant** (vitesse simulée à 50 km/h), sans « Notice interdite en roulant » | ✅ |
| Retour sur le mirror après une marche arrière | ✅ |
| Connexion Internet Bluetooth demandée automatiquement | ✅ (code) |

**Essai en direct** : l'émulateur a reçu une carte réseau USB CDC-EEM (`emu/wsl/dev-eem.c`, `qemu_usb_eem.patch`) ;
l'application de l'autoradio la configure elle-même (`cdc0`, 192.168.0.1) comme le partage de connexion d'un téléphone.
L'autoradio émulé affiche alors la page de SmegMirror, d'abord avec un faux téléphone (`test-pc/TestServer`), puis avec
le vrai téléphone (relais par `adb forward`) : **Waze réel affiché et piloté au tactile, à l'arrêt et en roulant**.
Détails : [emu/RESEAU_EEM.md](../emu/RESEAU_EEM.md).

Problèmes trouvés grâce à cet essai, corrigés dans SmegMirror :

| Problème (vu aussi en voiture) | Cause | Correction |
|---|---|---|
| Logo + message d'erreur, écran noir, appuis perdus | Le navigateur du SMEG gardait chaque image d'adresse unique (~8 Mo/s). Sous 30 Mo libres, `C_BCM_OOM::CheckFreeMemory` envoie l'alerte mémoire et l'écran est rechargé toutes les ~14 s | 8 adresses d'image qui tournent : mémoire stable 30 min |
| Appuis sans effet | Sous ce QtWebKit, `offsetLeft` est faux : clics décalés de ~400 px | Position de l'image calculée par centrage |
| Barre d'heure d'arrivée de Waze absente en navigation | « Forcer le mode bureau » ajoutait une barre de navigation à l'écran virtuel, rognée ; en navigation Waze y descendait sa barre | Écran 800x480 sans barre ni rognage |

Reste à confirmer en voiture : tactile côté passager en roulant, absence de plantage, marche arrière.

## ✅ Test en voiture réelle (C4 Picasso II, 2026-12-04)

Les paquets `SMEG_PLUS_UPG_C4_final` (2026-12-02) puis `SMEG_PLUS_UPG_C4_mirror` (2026-12-03) ont été installés
sur l'autoradio de la voiture par son propriétaire. Résultats rapportés :

| Point | Résultat voiture |
|---|---|
| Installation des deux paquets réduits (155 Mo) | ✅ OK, pas de boucle de mise à jour |
| Latence audio Bluetooth (file 3000→1500 ms, cible 1000→500 ms) | ✅ retard réduit, aucune coupure |
| Faux mirror : appui long Internet → `http://www.google.fr` (partage de connexion BT, à l'arrêt) | ✅ Google s'affiche |
| Comodo → page suivante | ✅ OK |
| Appui court Internet, appui long Réglages (non-régression) | ✅ OK |
| Logos radio FR ajoutés (Océane, Hit West, Oüi FM…) sur la FM réelle | ✅ OK |
| Réglages → « Aide interactive », guidage vocal FR | à confirmer |

Suite : profil Bluetooth plus agressif (800/250 ms) en validation dans l'émulateur ; appli Android légère
(flux MJPEG de l'écran du téléphone) pour remplacer Google par un vrai « mirror ».

## Mise à jour native : l'écran bleu (2026-12-02)

![Écran de mise à jour](captures/maj_ecran_bleu.png)

C'est l'écran que la voiture affiche pendant une mise à jour par clé USB. Il est dessiné par `upgrade.out` lui-même, avec le pilote GLES/PowerVR qu'il embarque.

- **Avant le correctif :** l'émulateur restait sur un écran noir. La tâche d'affichage attendait sans fin un signal « image terminée », qui n'est donné que par l'interruption du GPU, et l'émulateur ne la produit pas. La mise à jour se figeait.
- **Le correctif :** `emu/wsl/patch_pvr_frame_done.py` (`SMEG_UPGRADE_GL_AUTO=1`) détecte l'adresse de chargement de `upgrade.out` et redirige son rendu vers l'OpenGL du PC. Ce mécanisme existait déjà pour l'application principale.
- **Résultat :** l'écran s'affiche et il n'y a plus de gel. Voir `RAPPORT_EMULATEUR_SMEG.md` §11.
- **Réserve :** la couleur du texte (magenta) reste à comparer avec la voiture.

## Après la mise à jour : l'application démarre (paquet réduit « C4 seulement »)

![Radio après mise à jour](captures/apres_maj_radio_c4.png)

Le paquet réduit fait 233 Mo, contre 1,1 Go pour l'original : seulement Citroën et les voix française et anglaise. Fabriqué par `repack/slim_c4.py`, il a été installé de bout en bout dans l'émulateur par le chemin natif :
1. la fenêtre « Continuer ? » ;
2. les redémarrages successifs ;
3. le retrait de la clé au démarrage de l'application.

## Touches de façade du profil C4 (thème GRAPHIC) : état au 2026-12-01, avec défauts

![Pages C4](captures/pages_c4.png)

Chaque vignette porte en jaune le nom de la touche de façade appuyée, et non le nom de la page obtenue. Voici ce qu'affiche réellement chaque vignette :

| Touche appuyée | Page affichée | Constat |
|---|---|---|
| Ventilation | clim | conforme |
| Voiture | clim | **pas la bonne page** |
| Réglages | réglages | **libellés superposés** (illisibles) |
| Téléphone | téléphone (clavier) | conforme |
| Média | téléphone (clavier) | **pas la bonne page** |
| Navigation | radio | **pas la bonne page** (pas de carte) |

La cause de ces défauts n'est pas encore établie. Ils figurent dans la liste des écrans à corriger (étape 3).

## Bouton d'ordinateur de bord du comodo → page suivante (patch, 2026-12-02)

![Comodo](captures/comodo_page_suivante.png)

Dans l'ordre de lecture : on part de la page Ventilation, puis on appuie quatre fois sur le bouton du comodo (touche façade 0x30), et enfin on fait un appui long. Les pages obtenues sont, dans l'ordre :
1. Ventilation (départ) ;
2. Réglages ;
3. Téléphone ;
4. Radio (Audio) ;
5. Navigation ;
6. Navigation (l'appui long ne fait rien).

C'est l'ordre du carrousel du bureau (`RequestNextApplication`, une fonction présente dans le firmware mais jamais appelée). La navigation affiche une carte vide parce que l'émulateur n'a ni GPS ni cartes. Analyse et outil : `repack/comodo_plan.md`, `repack/patch_comodo.py`.

## Easter egg : appui long sur la touche Internet (patch, 2026-12-02)

![Easter egg](captures/easter_egg_internet_long.png)

Un appui long sur la touche Internet de la façade ouvre une fenêtre d'information existante du firmware, avec un texte libre. Un appui court ouvre toujours Internet, et l'appui long sur Réglages ouvre toujours la page version. Voir `repack/easter_egg_plan.md`.

## Faux « mirror screen » : appui long Internet → navigateur plein écran (patch, 2026-12-03)

![Faux mirror](captures/mirror_appui_long_internet.png)

Ce patch remplace l'easter egg. Un appui long sur la touche Internet ouvre l'écran de la **notice** de l'autoradio, un navigateur QtWebKit en plein écran sans barre d'adresse. Le patch y substitue une adresse choisie, pour l'instant `http://www.google.fr`. Le but est d'afficher plus tard, à l'arrêt, une page servie par le téléphone.

- **La capture :** c'est l'écran obtenu dans l'émulateur environ 30 s après l'appui long. On voit une vue noire avec seulement le bouton de fermeture (croix). L'émulateur n'a ni rendu web ni réseau, donc la page elle-même n'apparaît pas.
- **La preuve que l'adresse est bien transmise** vient d'une trace gdb dans QEMU (`emu/wsl/trace_mirror.py`), sur le paquet installé par le chemin natif. Au retour de `CreateLoadURL`, la chaîne envoyée au module Internet vaut `http://www.google.fr` au lieu de `qrc:/UserGuide/index_FR.html`.
- **Ce qui marche toujours :** l'appui court sur Internet ouvre Internet, l'appui long sur Réglages ouvre la page version, et le patch Bluetooth et le comodo sont en mémoire.
- **Ce qui n'a pas été vérifié :** l'affichage réel de la page, le partage de connexion du téléphone, et « Aide interactive » après le patch. Comme la notice d'origine, l'écran reste bloqué en roulant.
- **Erreur corrigée en route :** la première version ne remplaçait pas l'adresse. Le `std::wstring` du firmware est de type Dinkumware (texte en +4, taille en +0x14, capacité en +0x18), et non GNU comme le supposait le patch. La simulation unicorn reposait sur la même hypothèse fausse, si bien qu'elle passait quand même. Les détails sont dans `repack/mirror_plan.md` §9.
