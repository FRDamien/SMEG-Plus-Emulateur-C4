# Rapport — Émulateur virtuel SMEG+ IV1, firmware 5.43.A.R2

Date : 2026-12-01 · Poste : Windows 11 Pro (16 threads, 31 Go RAM), WSL2 Ubuntu présent (arrêté).
Règle : **aucune action sur le véhicule**. Tout se fait sur des copies.

---

## 1. Empreintes des fichiers originaux (référence, ne pas modifier)

| Fichier | SHA256 |
|---|---|
| `SMEG_PLUS_UPG.zip` | `71bdedd332c2fb85bff69482132c43b3dba3e2c1ecae566d8607914ac9d9f4f4` |
| `BSP/SMEG_PLUS_512/vxWorks.bin` | `e07a4e61e3c80b31e0d9bd795d3b099cfcb9cab32520086a9a8d9bc2fa1135d6` |
| `NAV/AppBin/f_BigQuick.bin` | `f4478659729877b543aff9e8d9135dcb7d47859b7650e22731b342d62345bf76` |
| `NAV/system.bin` | `c4354e3224abbeb18eb8a3db8a78b0a96c31710f2f4919e3c14b985a14868f2c` |
| `NAV/Application/PKG/abs_symbols_base.txt.gz` | `582a19bfa13554e8a953eae8f969005ce99a6563403eabbc6bfdf442bb125755` |

---

## 2. Dépôts examinés (clonés en lecture seule dans `C:\SMEG\audit\repos\`)

### 2.1 jlfernandes22/SMEG5.43.A.R2 — **le seul vrai émulateur système**

- Existe, public. 2 commits (2026-10-29), un seul auteur, 307 fichiers, 6,4 Mo. Le README reconnaît une large part de code généré par agents IA.
- Contenu réel (code lu, pas seulement le README) :
  - `emulation/mpc5121e_smeg.c` (1 944 lignes) : **machine QEMU `smeg-mpc5121e`** ajoutée à QEMU **v9.2.0** (commit `ae35f033…` épinglé). CPU `e300c4` (PVR forcé à `0x80860010`), RAM 512 Mo, IMMR à `0x80000000`, NFC NAND à `0x40000000`, MBX à `0x20000000`, flash linéaire optionnelle à `0xF0000000`.
  - Démarrage direct du **vrai `vxWorks.bin`** à `0x00200000`, entrée `_sysInit` `0x00200038` (U-Boot et boot ROM **non exécutés**, état initial fabriqué).
  - Périphériques modélisés : IPIC (partiel), PSC/UART console, eDMA, contrôleur NAND (2048+64 o/page, 64 pages/bloc, ECC idéal), DIU (scanout 800×480), MCU secondaire virtuel (touches + tactile via la souris), SDHC, USB EHCI (patché big-endian), transport HCI UART, entrées « banc » simulées (température, CAN, alertes…).
  - `smeg_soft_gles.c` : **pont graphique** — intercepte ~100 points d'entrée GLES/EGL de l'appli à des **adresses fixes** et les exécute sur l'OpenGL/Mesa du PC (libffi + décodeur PVRTC). Le GPU PowerVR MBX **n'est pas émulé**.
  - Scripts : extraction du paquet, création d'une NAND synthétique, formatage natif par VxWorks, peuplement FlashFX, lanceurs (`launch.sh`, `launch_ui.sh`), contrôle QMP (`ui_control.py` : capture, tactile), ~60 tests.
- **Vérification croisée décisive (faite ici)** : le SHA256 du `vxWorks.bin` 512 référencé dans `emulation/boot_layout.json` et celui de `abs_symbols_base.txt.gz` dans `gles_symbols.json` sont **identiques à ceux de notre firmware NAV**. Les adresses GLES codées en dur (`eglSwapBuffers 0x01fc83d4`, `glTexImage2DMM 0x01fc8810`, `glClear 0x01fcce98`, `glScissor 0x01fcd1e0`, `glBindBuffer 0x01fc959c`) correspondent exactement à notre table de symboles `ghidra_scripts/nav_symbols.sym`. → L'émulateur a été construit **pour exactement notre build NAV 512**.
- Limites déclarées par l'auteur : hôte **Linux uniquement** (Windows/macOS non validés) ; test `test_gpio_board.py` en échec (profil 256 Mo) ; audio, GPS, navigation, ECU, timings **non établis** ; pas d'images NAND fournies (à générer soi-même).
- Captures fournies (`artifacts/screenshots/`) : écran Radio FM dans 6 thèmes (GRAPHIC, ELLIPTIC, CUBIC, REFLEX, ESSENTIEL, REDLINE). Cohérentes avec un rendu natif réel, **mais pas reproduites par nous**.
- ⚠ L'auteur a flashé un véhicule réel (installateur de thèmes) : écran logo Peugeot bloqué ~1h30 avant un redémarrage normal. Confirme le risque de brick ; **hors périmètre** ici.
- Catégorie revendiquée : **6 (interface native affichée)**, via pont GLES. Catégorie **vérifiée par nous : aucune pour l'instant** (rien compilé ni exécuté).

### 2.2 KRoperUK/smeg-plus-patches — émulation de fonctions isolées

- Existe, actif (180 commits, dernier 2026-11-19), CI, doc en ligne.
- `tools/ppcemu.py` : Unicorn, appelle **une fonction à la fois** avec des stubs. La doc dit explicitement : « no VxWorks, no display, no DBUS ».
- Utile pour : patchs, cascade CRC, carte du firmware (`docs/FIRMWARE_MAP.md`, `CARTOGRAPHY.md`).
- Catégorie : **1**. Équivalent à notre `emu/smegemu.py` existant.

### 2.3 bousqi/SMEG_PLUS — documentation, aucun émulateur

- Existe, inactif depuis 2020-09 (42 commits). 376 Mo surtout dus aux archives Ghidra (`.gar`, LFS) et PDF.
- Contenu : notes upgrade/VxWorks, carte mémoire (vxWorks @0x00200000, BigQuick @0x01000000), **journaux Telnet obtenus sur une vraie voiture** (`logs/c4_telnet_session*.log` : `devs`, `ls`, `help`…), arborescences des volumes.
- Catégorie : **aucune** (pas de code d'émulation). Utile comme référence du shell VxWorks réel (commandes attendues).

---

## 3. Architecture identifiée

| Élément | Valeur | Source |
|---|---|---|
| SoC | Freescale/NXP MPC5121E, cœur e300c4, PowerPC 32 bits big-endian | bousqi, jlfernandes, notre analyse |
| OS | VxWorks 6.7 (WIND 2.12), BSP « MPC5121E ADS » | bousqi (console réelle) |
| Noyau | `vxWorks.bin` brut chargé à 0x00200000 | les 3 sources |
| Application | `f_BigQuick` inflaté à 0x01000000 (flux 1) + module Internet à 0x04C00000 (flux 2) | notre analyse (validée par symboles) |
| GPU | PowerVR MBX (GLES 1.x), textures PVRTC | jlfernandes, notre décodeur MVR |
| Écran | 800×480 (DIU) | `gui_config.xml`, jlfernandes |
| Stockage | NAND + FlashFX/TrueFFS → `/SYSTEM`, `/SYSTEM_DATA`, `/USER_DATA` ; SD `/sdhc:0` ; USB `/bd0` | bousqi, jlfernandes |
| Cartographie | **absente du paquet UPG** (seuls TTS/voix ~850 Mo et ressources). Base cartes probablement sur la carte SD interne. | `find` dans `SMEG_PLUS_UPG/NAV` |

---

## 4. Outils et versions

| Outil | Version | État |
|---|---|---|
| Ghidra | 12.2 (Java 25) | installé, projets NAV/AUDIO_BT/NAV_INTERNET analysés |
| Python | `py` (Windows) | installé |
| Unicorn / capstone / keystone | 2.1.4 / — / — | installés (harnais `emu/`) |
| QEMU (fork jlfernandes) | v9.2.0 + patchs | **non compilé** |
| WSL2 | Ubuntu (défaut) + AlmaLinux 10 | présent, non utilisé |

---

## 5. Installation et exécution (2026-12-01) — WSL2 Ubuntu 26.04

Tout se trouve dans WSL : `~/smeg/repo` (clone du dépôt jlfernandes22 @b3b2bd2 + `sources/qemu` v9.2.0 `ae35f033…`). Mes scripts d'aide sont dans `C:\SMEG\emu\wsl\` ; lancement avec `wsl -d Ubuntu -- bash /mnt/c/SMEG/emu/wsl/<script>`.

| # | Étape | Commande | Résultat |
|---|---|---|---|
| 1 | Dépendances | `wsl -u root` → `dpkg --configure -a` (dpkg déjà interrompu) puis `apt-get install build-essential ninja-build meson pkg-config python3-venv flex bison libglib2.0-dev libpixman-1-dev zlib1g-dev libfdt-dev libgtk-3-dev libegl-dev libgl-dev libffi-dev libgl1-mesa-dri libegl-mesa0 mesa-utils mtools dosfstools python3-gi gir1.2-gtk-3.0` | OK (GCC 15.2, Meson 1.10, Ninja 1.13) |
| 2 | Compilation | `SMEG_BUILD_JOBS=14 bash emulation/build.sh` | OK, 1621/1621 ; `qemu-system-ppc 9.2.0 (v9.2.0-dirty)` ; `-machine help` → `smeg-mpc5121e` |
| 3 | Tests sans firmware | `emu/wsl/run_tests.sh` | **4/4 OK** (GLES 186 exports/177 signatures ; DIU 1522 images ; EHCI ; Mesa PPC ABI). `test_gpio_board.py` **échoue**, comme annoncé par l'auteur (profil 256 Mo uniquement). Journal : `logs/emu_tests_firmware_free.log` |
| 4 | Copie firmware | `cp SMEG_PLUS_UPG.zip ~/smeg/firmware/` (lecture seule) | SHA256 identique `71bdedd3…` |
| 5 | Extraction | `scripts/extract_package.py`, `scripts/extract_payloads.py` | 137 fichiers, CRC des fichiers du ZIP vérifiés ; vxWorks.bin 512 `e07a4e61…` ; appli NAV 39 863 376 o |
| 6 | NAND vierge | `emulation/make_flash.py --variant 512 --size-mib 512 --application NAV` | 553 648 128 o, 4096 blocs (copie intacte `nand-format.pristine.raw`) |
| 7 | 1er boot (formatage natif) | `emu/wsl/boot_format.sh` | VxWorks démarre, FlashFX Pro 3.3.4 formate 6 disques. **`/SYSTEM_DATA` OK, mais le formatage DOSFS de /SYSTEM, /SYSTEM_TMP_DATA, /USER_DATA, /USER_DATA_BACKUP et /EXTENDED_PARTITION échoue** (`dosFs format failed 0xFFFFFFFF`). Reproductible au 2e boot. Journal : `logs/emu_boot1_format.serial.log` |
| 8 | Contournement | shell VxWorks (`emu/wsl/vxsh.py`) : `dosFsVolFormat "/SYSTEM", 0x20, 0` etc. | 5/5 « OK », `devs` → les 6 volumes en dosFs (pilote 3). Code natif VxWorks, déclenché à la main. Cause probable : concurrence `fsmHandler` (le périphérique est recréé pendant le formatage) dans la séquence automatique. **Non documenté par l'auteur.** |
| 9 | Peuplement | `emulation/populate_flash.py` | SYSTEM_DATA 4 fichiers, SYSTEM 845 fichiers/32 dossiers, USER_DATA 29 fichiers vérifiés ; f_BigQuick à 0x14a0000 (SHA256 `f4478659…` = original). Copie intacte `nand-complete.pristine.raw` |
| 10 | Interface | `bash emulation/launch_ui.sh` | Fenêtre GTK « SMEG+ 5.43.A.R2 » sur le bureau Windows (WSLg) ; page Radio FM native |
| 11 | Véhicule simulé + SD vide | `make_sd_fixture.py` puis `emu/wsl/launch_vehicle.sh` (SMEG_BENCH_KEY_PROFILE/VEHICLE/ECU/BODY_CONFIG/ECO_OFF, SD FAT32 vide, `front_panel.py`) | « SD mounted ok » ; 20 °C et horloge affichés |
| 12 | Navigation | `ui_control.py --vehicle-network healthy --functions-available --stationary` puis `--panel nav`, puis appui tactile sur retour | **Menu NAVIGATION natif, puis vue carte native** |

Captures (LOCALES, contenu propriétaire, ne pas publier) : `C:\SMEG\logs\screens\` — `shot1.png` (Radio FM), `v_home.png` (20 °C/horloge), `v_nav2.png` (menu Navigation), `v_map.png` (vue carte).

Constat : les touches de façade sont **ignorées tant que le réseau véhicule simulé n'est pas déclaré sain** (`--vehicle-network healthy`).

### Shell VxWorks obtenu (console série)
```
-> version
VxWorks (for Freescale MPC5121E ADS (Rev 0.1)) version 6.7.
Kernel: WIND version 2.12.
Made on May 26 2017, 13:23:36.
Boot line: usb(0,0)host:vxWorks h=192.168.10.2 e=192.168.10.1 u=5121 pw=5121 f=0x0 tn=DB600
-> devs   → /SYSTEM_DATA /SYSTEM /SYSTEM_TMP_DATA /USER_DATA /USER_DATA_BACKUP /EXTENDED_PARTITION /ram /romfs
            /tyCo/0-3 /spi/0-1 /i2c1 /i2s0-5 /sound/{dsp_a2dp,tts,tuner,...} /DevFp /DevNet /DevDiag /DevKbd /DevUpg ...
```
Symboles noyau chargés (13 854), puis `abs_symbols_light/base/nav.txt.gz` chargés par l'appli → `lkup`/appels de fonctions possibles depuis le shell. Aucun réseau : `usrNetDevNameGet: no network device` → **pas de Telnet** dans l'émulateur actuel (et aucun besoin du Raspberry Pi : la console série suffit).

---

## 6. Tableau de validation

| Fonction | État | Preuve |
|---|---|---|
| Compilation émulateur | Validé | `qemu-system-ppc 9.2.0`, machine `smeg-mpc5121e` ; tests sans firmware 4/4 OK |
| Émulation processeur | Validé | e300c4, PVR 0x80860010 ; `info registers` : NIP 0x00624c90 dans le noyau |
| Mémoire et périphériques | Validé (partiel) | NAND/FlashFX, SDHC, DIU, tactile, MCU simulé OK ; audio/GPS/CAN réel absents ; formatage auto DOSFS en échec (contourné) |
| Chargement firmware 5.43.A.R2 | Validé | vxWorks.bin et f_BigQuick.bin SHA256 identiques aux originaux |
| Démarrage VxWorks | Validé | `version` → VxWorks 6.7 / WIND 2.12 / 26 mai 2017 ; `logs/emu_boot1_format.serial.log` |
| Lancement logiciel SMEG | Validé | Journal : tâches H_BT, MetaBase, SSM_BOOT, `DownloadAllSymbol(abs_symbols_nav)` ; « Software Version : SMEG5.43.A.R2 » |
| Interface native affichée | Validé | `shot1.png`, `v_home.png` (via pont GLES→Mesa, GPU MBX non émulé) |
| Navigation native | En cours | Menu et vue carte affichés (`v_nav2.png`, `v_map.png`) ; aucune donnée cartographique, 0 satellite |
| Accès console / diagnostic | Validé | Shell VxWorks via série (`vxsh.py`), moniteur QEMU (`qmon.sh`), QMP (`ui_control.py`) ; GDB : prise `interactive.gdb` présente, non testée |

---

## 7. Bilan

1. **Émulateur exploitable :** oui. Le fork QEMU de jlfernandes22 fait tourner notre firmware NAV 512 sans le modifier.
2. **Démarre 5.43.A.R2 :** oui, VxWorks et l'application SMEG complète, avec un contournement manuel du formatage au premier boot.
3. **Interface native :** oui. Le rendu passe par Mesa sur le PC, mais c'est le code SMEG qui décide de tout ce qui est dessiné.
4. **Ce qui manque :** les cartes (absentes du paquet), le GPS, l'audio et les vrais messages du réseau CAN. Les touches de façade ne répondent que si le réseau véhicule simulé est déclaré sain.
5. **Windows natif écarté :** le projet dépend de scripts bash, de prises Unix, d'EGL, de libffi et de `dl`, et l'auteur ne le supporte que sous Linux. WSL2 + WSLg fonctionne.

---

## 8. Limitations connues

- U-Boot/boot ROM non exécutés (état initial fabriqué).
- GPU MBX non émulé : tout appel graphique non intercepté retombe sur le chemin natif incomplet.
- NAND idéale (pas d'erreurs ECC ni d'usure).
- Audio, GPS, CAN réel, Bluetooth radio : absents ou simulés.
- Un seul CPU émulé (TCG mono-thread) → lent, timings non représentatifs.
- Aucune donnée cartographique.

- Formatage DOSFS automatique en échec au premier boot (contourné à la main, cause exacte non prouvée).
- Lent : un seul CPU émulé ; il faut 10 à 25 s pour qu'une transition d'écran apparaisse.

## 9. Prochaines étapes proposées

1. **Inventaire du shell** : `i` (tâches), `memShow`, `moduleShow`, `lkup "NAV"`. But : lister les tâches et modules de navigation en cours d'exécution.
2. **Tracer le rendu de la vue carte** : avec le pont GLES (`SMEG software GL` dans `interactive.window.log`) et nos projets Ghidra, identifier quelle fonction dessine la zone carte (C_HMI_NAV_*, moteur carto) et dans quelle texture ou rectangle.
3. **Preuve de concept « substitution »** (émulateur seulement) : remplacer, côté pont GLES, le contenu de la zone carte par une image fournie par le PC, sans toucher au firmware. C'est la première étape vers un flux Waze.
4. Déterminer ce que le moteur attend sur la carte SD : format des cartes et chemins lus (`SMEG_TRACE_SD=1`).
5. Rendre le premier boot reproductible : scripter le contournement du formatage.

### Relancer l'émulateur
```
wsl -d Ubuntu -- bash /mnt/c/SMEG/emu/wsl/launch_vehicle.sh
wsl -d Ubuntu -- bash -lc "cd ~/smeg/repo && python3 emulation/ui_control.py --socket artifacts/phase3/interactive.qmp --vehicle-network healthy --functions-available --stationary"
```
Repartir d'un état propre : `cp nand-complete.pristine.raw nand-interactive.raw` (dans `~/smeg/repo/artifacts/phase3`).

---

## 10. Variante Citroën C4 Picasso (2026-12-01)

Image NAND distincte : `~/smeg/repo/artifacts/c4/nand-c4.raw` (copie intacte `nand-c4.pristine.raw`). Script `emu/wsl/populate_c4.sh` (SKIN=102), lancement `emu/wsl/launch_c4.sh`. L'image 208 n'est pas modifiée.

| Élément | 208 (auteur) | C4 Picasso (ici) | Justification |
|---|---|---|---|
| Disposition des thèmes | `A9.bigharmony.ini` (A9 = 208) : zones BigHarmony 2 puis 3 | `G7.bigharmony.ini` (« Vehicles B7/B78/T9/E3/W2 », B78 = C4 Picasso II) : BigHarmony 1, 2, 3 | Fichiers du paquet d'origine |
| Skin `Harmony.ini` | 101 | **102 = ELLIPTIC** | Numérotation lue dans le journal du firmware : centaine = zone, unité = position dans le BigHarmony (G7 : 101 GRAPHIC, 102 ELLIPTIC, 103 CUBIC, 104 GRAPHIC LCD). Le code 202 de l'auteur n'existe pas en disposition G7 : le firmware se replie alors sur 101 (constaté). |
| `diag/Vehicle_Brand` (up_config) | 1 | **2** | `C_DiagImp::IsLogoCorrespondsToVehicleBrand` @015c7b78 : 1 → « peugeot », 2 → « citroen », 3 → troisième marque |

Résultats :
- `PreLoadGzHarmony(0) : 102` chargé sans erreur ; page Radio rendue en **ELLIPTIC** (`logs/screens/c4_radio.png`).
- Au premier démarrage, le firmware lance un « Chargement de la langue en cours… » (en français). Fermer la fenêtre annule le passage au français et l'interface revient en anglais.
- Zone du logo de démarrage vide (`Crc32Logo 0xffffffff`) : aucun logo Citroën n'a été fourni.
- **Touche NAV en ELLIPTIC → « Impossible configuration, DOTE error. »** (`c4_nav3.png`). Le thème ELLIPTIC contient des fenêtres « DOTE error » pour les configurations véhicule (dotations) qu'il ne prévoit pas. L'application choisit la fenêtre selon la configuration véhicule ; or le véhicule simulé (`SMEG_BENCH_*`, `vehicle_configuration/Vehicle_Type=48` d'usine) correspond à la 208 de l'auteur. **Bloqué** tant que la configuration (télécodage/CAN) d'une C4 Picasso n'est pas connue.
- L'état véhicule simulé (`--vehicle-network healthy …`) doit être renvoyé à chaque démarrage, sinon les touches sont ignorées.

Défaut connu de l'émulateur, signalé par l'auteur : en ELLIPTIC, l'horloge et la barre A/C chevauchent l'en-tête.

### 10.1 Photos de la voiture (2026-11-24) : le thème réel est GRAPHIC
Source : 10 photos personnelles de la voiture (non publiées). Écrans : clim bizone, Radio FM, sources, Gestion Média, liste FM, caméra de recul, alertes (clé, frein de parking, START).
- La disposition Radio de la voiture (onglets « Mémoire » + « FM Radio », curseur « •••• », cadre hexagonal) = **GRAPHIC**, pas ELLIPTIC. L'hypothèse ELLIPTIC des notes précédentes était fausse.
- Image C4 reconstruite avec `HARMONY=101` (GRAPHIC, zone 1). Comparaison : `logs/screens/compare_radio_voiture_vs_emu.png`, mise en page identique.
- Différences restantes, toutes liées à la configuration du véhicule : la voiture n'a **pas de DAB** (elle affiche « TA » à la place de « DAB⇄FM »), elle affiche température et heure en haut, alors que l'émulateur montre le bandeau clim du véhicule simulé.
- **« Chargement de la langue en cours… » bloquant** à chaque premier démarrage de l'image G7 (le texte est déjà en français). Expériences : ce n'est **pas** la marque (identique avec Vehicle_Brand=1), ni le véhicule simulé (identique sans SMEG_BENCH_*). Hypothèse non vérifiée : il manque les ressources de langue et de voix que l'updater installe sur la carte SD interne (`SD_DIR`, `SD_DIR_TTS` → `/Data_Base/TTS/`), alors que la SD virtuelle est vide. Fermer la fenêtre fait revenir l'interface en anglais.

### 10.2 Langue française, carte SD, page Ventilation (2026-12-01, suite)
- **Carte SD virtuelle complète** (`emu/wsl/make_sd_full.sh`, 2 Gio FAT32, 826 fichiers) : `sd_dir/*` à la racine de `/sdhc:0`, `SD_DIR_TTS/*` dans `/Data_Base/TTS/`. Disposition confirmée par le relevé d'une vraie C4 Picasso B78 (dépôt bousqi, `tree_dump/sdhc_0.txt`, `UserGuide_NAV_B78.rcc`). Ne suffit pas à elle seule à débloquer la langue.
- **Débogage GDB** de l'émulateur (`gdb-multiarch`, prise `interactive.gdb`) : il faut `set endian big` et `maintenance packet Qqemu.PhyMemMode:1` (le cœur e300 a un TLB logiciel, donc GDB ne peut pas traduire les adresses virtuelles), et poser les points d'arrêt une fois l'appli chargée (`emu/wsl/gdb_trace.py` les arme sur `taskSpawn` 0x5887bc). Outils : `gdb_run.sh`, `trace_boot.sh`, `ghidra_scripts/RefsTo.java` + `refs.bat` (références croisées).
- **Cause de la fenêtre « Chargement de la langue »** : la langue vient de la BSI, message `BSI_INF_PROFILS` (CAN 0x260, identifiant local MCU 0x0f) ; octet 0 : bit 7 = langue disponible, bits 6-2 = code (`C_BCM_CAN_MSG_BSI_INF_PROFILS::GetVehiculeLanguage` @0129ee1c). Le véhicule simulé envoyait 0x00 (indisponible) → message `0x21` (délai dépassé) → langue par défaut 1 (anglais) → changement de langue en cours. Selon le timing, ce changement reste bloqué.
- **Correction** : `SMEG_VEH_LANG=0` (défaut de `launch_c4.sh`) injecte `0f:80040000000000` par QMP dès le démarrage. Code 0 = **français** (vérifié : IHM en français, trace sans changement de langue, pas de fenêtre).
- **Figeage de l'IHM** au démarrage (seulement 3 à 5 images rendues) : 2 fois sur 2 sans GDB, 0 fois sur 1 avec GDB attaché. Contournement empirique `STABLE=1` dans `launch_c4.sh` ; cause non établie.
- **Touches de façade C4** (diffèrent de la 208 de l'auteur, que suit `front_panel.py`) : `0x10` = **Ventilation**, `0x1b` = Téléphone (clavier, « Bluetooth inactif »), `0x16`/`0x17` = Radio, `0x18` = Ventilation, 0x00-0x03 et 0x15 = page vide (non identifiée). Commande : `ui_control.py --key 0x10 1` puis `--key 0x10 2`.
- **Page Ventilation** : `logs/screens/compare_clim_voiture_vs_emu.png`, même disposition que la photo (flèches, répartition, ventilateur −/+, A/C, AUTO, témoins). Manquent les températures (22.0) et le bouton recyclage, qui dépendent des données CAN du calculateur de clim (non simulées).

### 10.3 Corrections, décompilation intégrale, Ventilation conforme (2026-12-01, après-midi)

**Corrections de la section 10.2 (erreurs de ma part) :**
- « Touche 0x10 = Ventilation » est **faux** : la page venait d'un appui antérieur sur 0x18 traité en retard. Correspondance réelle relevée par trace GDB (`C_BCM_KIM::HandleKbdEvent_NotDiag_NotEC`, décompilé) : **0x14 Téléphone ('J'), 0x15 Audio ('A'), 0x16 Navigation ('B'), 0x17 Réglages ('C'), 0x18 Clim ('X'), 0x1a Voiture ('K'), 0x1b Internet ('F'), 0x3e Source ('O')**. C'est la même que celle de `ui_control.py` et de la fenêtre `front_panel.py` de l'auteur, qui conviennent donc à la C4.
- Le « figeage de l'IHM » et le « stabilisateur GDB » étaient de fausses pistes. Le compteur « swap » du pont GL ne journalise que les 16 premières images. Certains appuis « ignorés » venaient d'une **VM restée en pause** (« VM not running ») après une session GDB interrompue. Correctif : `emu/wsl/gdb_release.sh`, appelé à la fin de chaque script de trace. Option `STABLE` supprimée.

**Décompilation intégrale** (`ghidra_scripts/DecompileAll.java` + `decompile_all.bat`, ParallelDecompiler, 12 threads) : NAV 95 105 fonctions (2 échecs) en 285 s ; module Internet 36 366 ; AUDIO_BT. Sortie `C:\SMEG\decomp\<projet>\` : un fichier `.c` par classe, plus `index.tsv` (adresse, taille, nom, fichier, statut). Exclu de git (contenu dérivé du firmware).

**Variante C4, réglages appliqués** (`populate_c4.sh`, `launch_c4.sh`), chacun justifié par le code :
| Réglage | Valeur | Preuve |
|---|---|---|
| Skin | 101 = GRAPHIC (zone 1, position 1) | photos de la voiture |
| `diag/Vehicle_Brand` | 2 (citroen) | `IsLogoCorrespondsToVehicleBrand` |
| `display/LCD_Display` | 1 | `C_HMI_CLIMATE_APP_BASE::GetDiagOptionLCDDisplay` : rappel clim retiré de la barre d'état (affiché sur l'écran panoramique, constat utilisateur) |
| `Air_conditioning/air_recycling_present` | 0 | `C_BCM_CLIM_CONFIG::IsAirRecyclingAllowed` = vrai si la clé vaut 0 → bouton recyclage |
| Langue BSI | `0f:80…` (code 0 = français) | `BSI_INF_PROFILS::GetVehiculeLanguage` |
| ETAT_CLIM_AV (NET 0x28) | `03 00 00 0d 0d 00 00`, envoyé après l'IHM | décodage ci-dessous |

**ETAT_CLIM_AV** (CAN 0x350, identifiant local 0x28, 7 octets ; ajouté à la machine QEMU par `emu/wsl/patch_bench_clim.py` + `rebuild_qemu.sh`) :
- D0 bits 1-0 : typage. Une valeur valide (0-2) fait passer la page en réglage du typage (cadre vide) ; 3 est ignoré.
- D0 bits 3-2 : A/C.
- D3/D4 bits 4-0 : consignes gauche/droite, index i → 15,5 + 0,5·i °C (0x0d = 22.0).
- D5 : pulseur (bits 3-0), recyclage (bits 6-4), AQS (bit 7).
- D6 bits 7-4 : répartition.
- Les données de clim (type, bizone, recyclage…) viennent de `up_config/Air_conditioning` (`C_BCM_CLIM_CONFIG::Initialize`).

**Barre d'état** : décrite par `desktopServices.sqlite/current_carrousel` (zones, mode réduit ; `C_BCM_DesktopServicesCarrousel::RedrawStatusBar`). Cette base est chargée en mémoire et non persistante (`db_manager` : Memory=1, Persistent=0), donc relue à chaque démarrage depuis `/SYSTEM/Data_base/sqlite`.

**Résultats** (captures locales `logs/screens/`) :
- `compare_clim_voiture_vs_emu_v2.png` : **Ventilation conforme à la photo** (22.0/22.0, AUTO, A/C, recyclage, témoins, 11 °C, bandeau sans rappel clim).
- `compare_radio_voiture_vs_emu.png` : **Radio conforme**, avec « ▼ Source » en haut. Écart restant : DAB affiché (absent de la voiture).
- Vue carte native en GRAPHIC/français (`after_resume.png`) : plus de « DOTE error ».
- Pages Voiture (« Paramétrage véhicule ») et Téléphone affichées.
- Écart : l'onglet de sortie gauche de la page clim n'apparaît pas.

**Logo de démarrage** (observation utilisateur : image Peugeot puis logo Citroën) : hypothèse, image Peugeot = écran du chargeur de démarrage, non exécuté dans l'émulateur ; logo Citroën = `Data_base/graphics/logo/citroen.pkg` écrit par l'updater dans une zone NAND brute (lue par le firmware, vide ici : `Crc32Logo 0xffffffff`). Non implémenté.

### 10.4 Façade C4, antivol, page Voiture, correctif SD (2026-12-01, 12 h 15 – 12 h 40)

| Élément | Statut | Détail |
|---|---|---|
| Façade virtuelle C4 (`emu/wsl/c4_panel.py`) | **Validé** | 7 touches + Source envoyées par QMP ; `PANEL=c4` par défaut dans `launch_vehicle.sh`, `PANEL=orig` = façade d'origine. Test sans clic : `emu/wsl/test_c4_panel.sh`. |
| Antivol (panique `WAITING_VIN_TIMEOUT => Jammed mode`) | **Validé** | VIN mémorisé d'usine = « VF3 » + VIS 0xFE ; le banc n'envoie pas de VIN → mode bloqué (`C_BCM_ANTITHEFT::SetState`). Image C4 : VIS = 0xFF (`IsManufacturedVIS` @015aa6c4 → état 6, pas de contrôle). Émulateur uniquement. |
| Page Voiture = conso + Check | **Validé** | `C_HMI_DRIVE_CONFIGURATION_MANAGEMENT::CheckZ0` @02509624 : Trip=1 + Push=1 → écran « WithPushAndOdb ». `trip_computer/Trip_page_activation` 0 → 1 ; `drive/*_push_present` : seul `check` à 1 (`PUSH=` dans `populate_c4.sh`). Capture `c4s_Voiture.png`. |
| Ventilation avec températures | **Validé** | `c4s_Voiture.png` / `c4s_Ventilation.png` après 16 appuis rapides. La capture vide précédente venait du gel ci-dessous. |
| **Gel de l'IHM** | **Validé (cause trouvée)** | Course dans le contrôleur SD émulé (`smeg_sdhc.h`) : la requête DMA n'était remise à jour que par un minuteur différé ; sous charge elle restait haute, le DMA de la lecture suivante partait avant CMD17 et lisait des zéros ; la carte restait en « sendingdata » (`CMD16/17/18 in a wrong state`), toutes les lectures SD échouaient ensuite. Correctif `emu/wsl/patch_sdhc_dma.py` (baisse synchrone, montée toujours différée), appliqué par `rebuild_qemu.sh`. Avant : 46 erreurs dès le démarrage ; après : 0 au démarrage et 0 après 16 appuis rapides. |

Outils ajoutés : `run_c4_bg.sh`, `wait_c4_ready.sh`, `stop_emu.sh`, `press_shot.sh` (appui puis capture quand l'écran est stable), `shot_stable.sh`, `ppm2png.py` (sans dépendance), `vmstate.sh`, `serial_tail.sh`. Trace SD : `SMEG_TRACE_SD=1`.

### 10.5 Boutons de la page Ventilation : calculateur de clim simulé (2026-12-01, 13 h)

| Élément | Statut | Détail |
|---|---|---|
| Touches clim (consignes, pulseur, A/C, AUTO, recyclage, répartition) | **Validé** | Le SMEG n'applique pas une commande clim : il émet **ETAT_PUSH_TACT** (CAN 0x364, NET local TX 0x13, `C_BCM_CAN_MSG_ETAT_PUSH_TACT::SetClimCommand` @012a26ac) et attend l'**ETAT_CLIM_AV** renvoyé par le calculateur de clim. `emu/wsl/patch_bench_clim_ecu.py` (via `rebuild_qemu.sh`) fait jouer ce rôle à la machine QEMU, sur fronts montants. Capture `clim1.png` : 23.0 / 21.5, pulseur manuel, A/C éteint, recyclage et répartition haut allumés. |

Codage relevé dans le firmware :
- ETAT_PUSH_TACT octet 0 : b7/b6 consigne G +/−, b5/b4 consigne D +/−, b3/b2 pulseur +/−, b1 pieds, b0 aérateurs ; octet 1 : b7 haut/pare-brise, b6 recyclage, b5 AQS, b4 mono, b3 A/C, b2 AUTO.
- ETAT_CLIM_AV : D0 b3-2 A/C (< 2 allumé, 2 éteint) ; D5 b3-0 pulseur (table @02f4ac80 : 0 AUTO, 1 arrêt, 2..9 vitesses 1..8), b6-4 recyclage (table @02f4ac78 : 3 = allumé) ; D6 b7-4 répartition (tables @02f4aca8/b4/c0, vérifiées à l'écran : 0 auto, 2 pieds, 3 aérateurs, 4 haut, 5..8 combinaisons). AUTO affiché si pulseur = 0 et répartition < 2 (`C_BCM_CLIM_STATUS::AutoProcessing`).
- Choix propres au banc (non issus du firmware) : « + »/« − » depuis AUTO → vitesse 4 ; AUTO remet pulseur/répartition automatiques et A/C allumé.

Tests du dépôt : 4/5 OK ; `test_gpio_board.py` échoue aussi sur le `mpc5121e_smeg.c` d'origine (indépendant de nos patchs).

### 10.6 Onglet gauche de la Ventilation (menu CLIMATISATION) et mono (2026-12-01, 13 h)

| Élément | Statut | Détail |
|---|---|---|
| Onglet gauche + menu CLIMATISATION | **Validé** | `C_HMI_CLIMATE_F1_Z0::InvokeSecondaryMenu` @024e1248 : en bizone (`type_clim`=3, `bizone_mix`=1 → config 5), seules 6 combinaisons typage/AQS/mono/arrière ont un menu (0x5209 1/1/1/1, 0x520a 1/1/1/0, 0x520b 1/0/1/0, 0x520c 1/0/0/0, 0x520d 0/0/1/0, 0x520e 1/0/1/1). Celle d'usine (1/1/0/1) n'en a pas, donc pas d'onglet. Image C4 : `CLIM_OPTS="1 0 1 0"` (0x520b), **hypothèse à confirmer** sur la voiture. Menu affiché : AUTO Soft/Normal/Fast + Mono (`climm1.png`). |
| Mono | **Validé** | ETAT_CLIM_AV D3 b6 = 1 → mono actif (`C_BCM_CLIM_STATUS::MonoZoneProcessing`). Calculateur simulé : la touche mono bascule ; en mono, la consigne D suit G ; toucher D quitte le mono (choix de banc). |
| Soft/Normal/Fast | **Non testé** | Commandes typage (octet 1 b1/b0, octet 2 b7) non encore simulées. |

### 10.7 Soft/Normal/Fast, logo Citroën, Paramétrage véhicule, Internet (2026-12-01, 13 h 30)

| Élément | Statut | Détail |
|---|---|---|
| AUTO Soft/Normal/Fast | **Validé** | Émission ETAT_PUSH_TACT octet 1 b1/b0, octet 2 b7 ; retour ETAT_CLIM_AV D0 b1-0 = 0 Soft, 1 Normal, 2 Fast (`TypingProcessing` @01655edc, vérifié à l'écran). |
| Logo de démarrage Citroën | **Validé** | Zone logo NAND vide (`filename []`) → image Peugeot par défaut. Écriture par la fonction native du diagnostic `C_DiagImp::ReplaceAndVerifyBootScreen` @015c7f4c (lit `/SYSTEM/Data_Base/graphics/logo/citroen.pkg` selon `Vehicle_Brand`, appelle `WriteNANDLogoAndAlerts`), déclenchée depuis le shell VxWorks (`emu/wsl/logo_citroen.sh` : `symAdd` des adresses puis appel). Automatique dans `launch_c4.sh` si la zone est vide. Capture `boot_8.png`. |
| Paramétrage véhicule | **Validé (partiel)** | Grisé car `C_BCM_DRIVE_PERSO::ManageMenu` @01630c90 attend `RLvvSpeedParamDispo` quand la fonction xvv (`vehicle_configuration/Speed_limiter_conf`) est présente sans son bouton. `SPEED_LIM=0` (hypothèse C4). Le menu s'ouvre (photo C4 Picasso) mais ne liste qu'« Éclairage d'accueil » : les autres fonctions (feux, essuie-glace arrière en marche arrière, clé) dépendent de la liste « fonctions configurables affichées » envoyée par le BSI, non simulée. |
| Marque du portail Internet | **Corrigé (non visible)** | `internet_default/portal/index.html` : `getTrademark()` → Citroën si le VIN commence par VF7, sinon Peugeot. VIN mémorisé « VF3… » → « VF7… » (préfixe constructeur seulement). |
| Page web Internet (Multicity Connect) | **Bloqué** | Menu natif INTERNET OK (`ti_3.png`), mais la vue web QtWebKit reste noire (`BCM_Browser` 35 s à s'ouvrir) ; limite déjà décrite par l'auteur de l'émulateur. |

### 10.8 Comparaison avec les photos du 2026-12-01 13 h 36 (14 photos)

| Élément | Statut | Détail |
|---|---|---|
| Menu CLIMATISATION | **Validé** | Conforme (Soft/Normal/Fast + Mono) : `CLIM_OPTS="1 0 1 0"` confirmé. |
| Page Voiture | **Validé** | CHECK + Aide au stationnement (P OFF) + conso (`p3_Voiture.png`). `drive/*_push_present` : check, aas, perso, dsg, rlvv ; `*_push_family`=3 (menu de gauche) pour perso, dsg, xvv ; `*_push_priority` check 1 / aas 2, perso 1 / dsg 2 / xvv 3 (usine tous à 1 → boutons superposés). |
| Menu de gauche VEHICULE | **Validé (partiel)** | Paramétrage véhicule, Initialisation sous-gonflage, Réglages vitesses (`p3_Vehicule.png`). Réglages vitesses grisé : donnée réseau RLvvSpeedParamDispo non simulée. Disposition sur une ligne (photo : 2 + 1). `Speed_limiter_conf` remis à l'usine (1). |
| Logo de démarrage | **Validé** | Citroën dès le démarrage (`boot_8.png`) : `stop_emu.sh` reporte une fois la NAND avec logo dans l'image de référence C4 (`nand-c4.pristine.raw`, témoin `.pristine_logo`). |
| DAB | **Validé (partiel)** | `config/tuner_DAB/DAB`=0 (`CheckDABEnableStatus`) : plus de DAB⇄FM. « TA » absent (photo : RDS / TA / TXT), à traiter. |
| Paramétrage véhicule (liste) | **En cours** | Voiture : Essuie-vitre AR auto en marche arrière, Éclairage d'accompagnement, Éclairage d'accueil ; onglets Aide à la conduite / Éclairage. Émulateur : Éclairage d'accueil seul (liste BSI des fonctions configurables non simulée). |

## 11. Paquet de mise à jour « C4 seulement » et mise à jour native dans l'émulateur (2026-12-02)

### 11.1 Règles lues dans upgrade.out / UpgPlugin.out (décompilés avec symboles)
- `ghidra_scripts/decompile_elf.bat` + `DecompileAllTo.java` : décompilation complète d'un ELF.
- UpgradeTask contrôle `ctrl.bin`, `BSP_SMEG_PLUS_256_ctrl.bin` (**sans condition**), BSP_512, USERGUIDE, HARMONY, puis AUDIO_BT* **ou** NAV_ctrl selon le produit.
- Thèmes : `UpgradeHarmoniesIfNeeded` efface **toutes** les zones puis écrit celles de `<groupe>.bigharmony.ini` ; un dossier `BigHarmony_N` absent est ignoré. Groupe : cartes 0x14/0x15 (table @0xf09fc, 28 lignes MB1/MB2/DB1) → A9 (208/2008), toutes les autres → G7.
- Notices : `<type façade>.userguide.ini` (B78 = C4 Picasso), source absente ignorée.
- Voix : `SD_DIR_TTS.bin` (tar GNU gzippé) est simplement décompressé sur la SD, sans contrôle fichier par fichier ; `SD_DIR_TTS_ctrl.bin` et `SD_DIR_TTS.crc` ne sont lus par aucun binaire. L'appli ne charge que les voix de la langue courante.
- **Correction** : `f_BigQuick.bin` est couvert par `contract.dat` (taille + extrait de 140 octets) → tout paquet modifié doit régénérer le contrat.

### 11.2 `repack/slim_c4.py`
Retire AUDIO_BT, AUDIO_BT_256, upgrade_256.out, thèmes BigHarmony_2..5 (Peugeot, DS, A9), notices hors NAV B78, voix hors français/anglais (`--voix`, défaut `FrenchFr,EnglishGb`). Régénère ctrl.bin, *_ctrl.bin, l'archive des voix (en-têtes tar d'origine, .inf CRC32/SIZE/SIZE_n, _ctrl, .crc) et contract.dat (64 enregistrements au lieu de 115). Vérification intégrée (cascade ctrl + contrat rejoué).

| Paquet | Taille | Vérification |
|---|---|---|
| d'origine | 1 149 Mo | — |
| C4 (stock / correctif BT) | **233 Mo** | 74 entrées ctrl + 64 enregistrements de contrat OK |

⚠ Pas pour une carte A9 (208/2008). Voix : guidage muet si l'écran est dans une autre langue que FR/EN.

### 11.3 Mise à jour native dans l'émulateur (clé USB virtuelle)
| Étape | État | Détail |
|---|---|---|
| Carte NAV hors A9 | **Ajouté** | `SMEG_BENCH_HW_IDENTITY=MB1,MB2,DB1` (`emu/wsl/patch_bench_hwid.py`). 5,9,9 et 5,10,9 : plantage BCM_SOUND (artefact) ; 3,3,4 refusée par le plugin (« NO Correct HW type ») ; **5,9,4** (ligne 0x10, groupe G7) retenue. |
| Appli : contrat, compatibilité, « Continuer ? », contrôle clé | **Validé** | `UPG_PLUGIN_COMPATIBILITY_OK_UPGRADE`, `UPG_PLUGIN_MEDIA_OK`, STEP 3 → reboot. |
| Reboot en boucle | **Corrigé** | Le micro façade simulé répondait `FF.FF.FF` → « communication avec le Renesas impossible » → reboot. `SMEG_BENCH_MCU_RELEASE=05.e3.01` (version de `RENESAS/FPComSMEG.mot.inf`). Journal natif lu par le shell : `/SYSTEM_TMP_DATA/spy/UPG/UPG_log.txt` (`read_upg_log.sh`). |
| BootRom, Renesas, BigQuick, thème Citroën | **Validé** | BootRom déjà identique (page NAND 0x300, CRC 0x71242c66) ; BigHarmony_1 écrit. |
| Gel au déballage de l'application | **Contourné** | Après formatage FlashFX, `tUpgDisp` (prio 100) boucle sur `vxTimeBaseGet` et affame `UpgTarWrtTask` (155) et les tâches FlashFX (255), restées à `vxTaskEntry`. `taskPrioritySet(taskNameToId("tUpgDisp"),250)` débloque immédiatement (`upg_disp_fix.sh`). Artefact émulateur. |
| Voix sur SD, reboots suivants, démarrage sans clé | **En cours** | `upg_full.sh <zip>` puis `upg_resume.sh`. |

### 11.4 Fin de mise à jour : « End of upgrade » ne veut pas dire « réussie » (2026-12-02, 11 h 30)
| Constat | Détail |
|---|---|
| Mise à jour en plusieurs étapes | Avancement dans `/SYSTEM_TMP_DATA/step.bin` (Phases 0 à 6). Succès : création de `/SYSTEM_DATA/StartApp.txt` (copie de `ssm_boot.out.inf`), effacement de l'étape, « End of upgrade », reboot → l'application démarre. |
| Échec silencieux en Phase 5 (carte SD) | Tout échec SD saute à la fin **en effaçant l'étape** sans créer StartApp.txt ; au démarrage suivant BootRom : « SSM_BOOT.OUT or starApp.txt not in /SYSTEM_DATA disk - SW upgrade required » → la mise à jour recommence à la Phase 0. |
| Cause dans l'émulateur | Carte simulée 5,9,4 (index 0x10) : `ManageSD_8GB` ne connaît que 0x15 (1 partition) et 0x13/0x16/0x1a/0x1b (2 partitions) → « Failed to manage SD 8GB [May be Unknown device] » avec la SD virtuelle de 2 Go. Une carte 0x10 attend une SD > 8 Gio (3 partitions, `ManageSDMultiPartitions`). **Artefact du banc, pas du paquet.** Correctif : SD virtuelle de 16 Gio. |
| Retrait de la clé | Clé laissée à chaque redémarrage ; retirée à chaud (QMP `device_del`) quand l'application démarre, comme dans la voiture (`upg_run.sh`). |
| Écran bleu de mise à jour | Dessiné par `UpgradeDisplayTask` (`OSDApi::setText`) avec le pilote GLES/PowerVR embarqué dans upgrade.out. Noir dans l'émulateur : `WaitForPreviousFrame` → `PollForValue` attend un mot « image terminée » écrit par le GPU, que le modèle PowerVR n'écrit pas → boucle (= cause du gel contourné). **Corrigé (2026-12-02, 15 h)** : le mot est remis à 0 par l'ISR logicielle `MBXIsr` du pilote, jamais déclenchée par le modèle MBX ; `patch_pvr_frame_done.py` (`SMEG_UPGRADE_GL_AUTO=1`) détecte l'adresse de chargement d'upgrade.out et active le pont GL hôte déjà existant (`smeg_gles_upgrade_aliases.inc`) → l'écran bleu s'affiche (versions, étape, « Upgrade in progress », place libre SD) et le gel disparaît **sans** contournement de priorité (thème écrit à 21 % en 6 min). Réserve : texte magenta, couleur réelle à confirmer sur la voiture. |

### 11.5 Mise à jour native complète du paquet C4 (233 Mo, voix FR+EN) : VALIDÉE (2026-12-02, 13 h 25)
| Contrôle | Résultat |
|---|---|
| Déroulé | Carte 5,9,4, SD virtuelle 16 Gio, clé laissée à chaque reboot : passe complète (« End of upgrade at 3629 seconds », dont ~7 min de gel avant déblocage), puis au démarrage suivant **l'application démarre** → clé retirée à chaud ; aucune relance de mise à jour. |
| Interface | Écran radio Citroën en français (`logs/screens/upg_run_180.png`) ; heure remise à zéro par la mise à jour. |
| Carte SD | 3 partitions créées (carte > 8 Gio) ; `/sdhc:0/Data_Base/TTS` = global, FrenchFr, EnglishGb, Bernard, Juliette, Elizabeth, Simon (+ modules French, English et des 4 voix) ; notice sur `/sdhc:2/UserGuide`. |
| Voix | `/SYSTEM/Data_base/SD_DIR_TTS.bin.size` = .inf du paquet réduit (131 234 067 o) — copié seulement après décompression réussie. |

### 11.6 Paquet patché refusé au démarrage : somme de l'en-tête BigQuick (2026-12-02, 15 h) — CORRIGÉ

Première mise à jour complète avec le paquet Bluetooth : la copie se termine, puis SSM_Boot affiche
« Error of checksum for meta_base / ERROR during load_MetaHeader / Reboot in upgrade mode asked » et l'application ne démarre plus.
`ssm_boot.out` `load_MetaHeader` (@000235b4) relit les 64 premiers octets de BigQuick en NAND : mot 0 = 0x10004,
**mot 6 = somme des mots 1..5** (taille décompressée, text, data, bss, taille comprimée), mot 7 = 0xdeadbeef ;
de même mot 14 = somme des mots 9..13 (flux 2). `repack_smeg.py` changeait la taille comprimée (mot 5) sans recalculer le mot 6
(valeur d'erreur 0x592dfad = recalcul exact). Corrigé : recalcul + `check_meta_header`, et `slim_c4.py --verifier` refait ce contrôle.
Après cet échec, les démarrages suivants de l'émulateur ne relançaient pas la mise à jour : la récupération avec une clé d'origine reste à vérifier.

### 11.7 Paquet final C4 (2026-12-02, 18 h 30) — validé dans l'émulateur, prêt pour un essai en voiture

Contenu : patch Bluetooth (file PCM 1500 ms / cible 500 ms), easter egg (appui long Internet → fenêtre texte),
bouton comodo 0x30 → `RequestNextApplication` (page suivante, appui long sans remise à zéro), Citroën seul,
voix françaises seules, logos radio France seulement (RadioLogo.sqlite réécrite, 28 logos ajoutés/remplacés). 155 Mo.
Deux pièges trouvés en chemin et corrigés dans les outils : somme `meta_base` de l'en-tête BigQuick (§11.6) et
zone « spot » du contrat hors d'un fichier réduit (`slim_c4.ajuster_spot`).
Validation : installation native complète depuis la NAND d'origine (41 min), application démarrée, octets des 3 patchs
relus en mémoire, comodo (Ventilation → Réglages → Téléphone → Radio → Navigation) et easter egg vérifiés par captures.
Non vérifiable dans l'émulateur : son Bluetooth réel, façade et comodo réels, réception RDS (logos).
