# Tutoriel de A à Z : Waze sur l'écran SMEG+ d'une Citroën C4 Picasso II

Ce guide explique comment obtenir, en partant de zéro :

- **Waze affiché en plein écran sur l'autoradio** (800x480, tactile), envoyé par le téléphone en Bluetooth ;
- Waze qui **reste affiché en roulant** s'il a été ouvert à l'arrêt ;
- un **son Bluetooth moins en retard** (tampon réduit de 3 s à 0,8 s) ;
- quelques conforts : comodo qui passe à la page suivante, Internet qui se reconnecte tout seul,
  paquet allégé (Citroën seul, voix françaises).

> **Lisez d'abord la section « Risques ».** On modifie le logiciel de l'autoradio. Tout a été validé
> dans un émulateur, puis une partie seulement dans une vraie voiture. Vous le faites à vos risques.

---

## 0. Est-ce que ça marche pour moi ?

Oui seulement si **tout** est vrai :

| Il faut | Comment vérifier |
|---|---|
| Une **Citroën C4 Picasso II** (ou Grand C4 Picasso, projet B78) avec l'écran **SMEG+ version NAV** (avec navigation) | Réglages → appui long sur la touche Réglages → page « Informations système » |
| Logiciel **SMEG5.43.A.R2** | Même page : « Soft : SMEG5.43.A.R2 » |
| Un téléphone **Android 11 ou plus récent** avec Waze | Paramètres → À propos |
| Un PC **Windows** (ou Linux) | — |

Une autre voiture, une autre version de logiciel ou un modèle sans navigation : **n'essayez pas**.
L'outil refuse d'ailleurs de construire le paquet si les octets d'origine ne correspondent pas.

## Risques (à lire)

- Une mise à jour ratée peut rendre l'autoradio inutilisable jusqu'à une remise à zéro avec le paquet officiel.
  La récupération avec la clé « ORIGINE » n'a **pas** pu être testée dans tous les cas.
- Ne coupez **jamais** le contact pendant une mise à jour. Moteur tournant de préférence.
- Le mirror ne remplace pas votre attention : réglez Waze **à l'arrêt**.
- SmegMirror n'a ni mot de passe ni chiffrement : tout appareil du même réseau peut piloter le téléphone.
  En partage Bluetooth, seul l'autoradio est connecté. **Jamais sur un Wi-Fi public.**
- Projet personnel, sans lien avec Stellantis ni ses fournisseurs.

---

## 1. Ce qu'il faut

- Une **clé USB** FAT32 de 1 Go ou plus (idéalement **deux** : une « ORIGINE » de secours, une « PATCH »).
- Le **paquet officiel de mise à jour SMEG+ 5.43.A.R2** de votre voiture : `SMEG_PLUS_UPG.zip` (≈ 1,07 Go).
  Vous devez vous le procurer vous-même, par le service officiel de mise à jour du constructeur.
  **Il n'est pas (et ne sera jamais) dans ce dépôt.**
- Sur le PC : **Python 3.10+** ([python.org](https://www.python.org), cocher « Add to PATH ») et **Git** ([git-scm.com](https://git-scm.com)).
- Sur le téléphone : **Waze**, **Shizuku** (Play Store) et **SmegMirror** (ce dépôt).

## 2. Faire d'abord la clé de secours « ORIGINE »

Avant toute modification, gardez de quoi revenir en arrière :

1. Formatez une clé en **FAT32**.
2. Dézippez `SMEG_PLUS_UPG.zip` : à la **racine** de la clé, on doit voir le dossier `SMEG_PLUS_UPG`
   (avec `ctrl.bin`, `contract.dat`, `NAV`…). Pas le .zip, pas de dossier intermédiaire.
3. Étiquetez-la « ORIGINE » et rangez-la dans la voiture.

## 3. Préparer le PC

Ouvrez **Git Bash** (installé avec Git) et tapez :

```bash
# 1) Le projet, OBLIGATOIREMENT dans C:\SMEG (les scripts utilisent ce chemin)
git clone https://github.com/FRDamien/SMEG-Plus-Emulateur-C4.git /c/SMEG

# 2) Un outil tiers utilisé pour re-signer le contrat du paquet (KRoperUK, testé au commit 2ec92a1)
git clone https://github.com/KRoperUK/smeg-plus-patches.git /c/SMEG/audit/repos/smeg-plus-patches

# 3) Les modules Python
py -m pip install unicorn capstone keystone-engine
```

Puis copiez votre `SMEG_PLUS_UPG.zip` dans `C:\SMEG\` et **dézippez-le là aussi** : vous devez avoir
`C:\SMEG\SMEG_PLUS_UPG.zip` **et** le dossier `C:\SMEG\SMEG_PLUS_UPG\`.

## 4. Construire le paquet patché

Toujours dans Git Bash :

```bash
cd /c/SMEG

# a) Décompresser l'application de l'autoradio (crée NAV/AppBin/f_BigQuick.bin.dec)
py firmware_outils/decompile_upg.py --bigquick

# b) Appliquer les 26 patchs (le fichier les décrit tous, avec leurs octets d'origine)
cd repack
py repack_smeg.py ../emu/patches/c4_complet_2026-12-06.json out/SMEG_PLUS_UPG_complet.zip

# c) Alléger le paquet pour la C4 Picasso, voix françaises seulement (≈ 155 Mo au lieu de 1,07 Go)
py slim_c4.py out/SMEG_PLUS_UPG_complet.zip out/SMEG_PLUS_UPG_C4.zip --voix FrenchFr

# d) Revérifier le paquet final  — NE JAMAIS flasher un paquet qui n'affiche pas OK partout
py slim_c4.py --verifier out/SMEG_PLUS_UPG_C4.zip
```

La dernière commande doit afficher :

```
vérif. contrôles ctrl : 74 entrées, OK
vérif. contrat : 64 enregistrements, OK
vérif. en-tête BigQuick (SSM_Boot) : OK
```

Si une étape s'arrête avec une erreur, **ne flashez rien** : votre paquet n'est probablement pas
exactement la version 5.43.A.R2 NAV.

> Logos radio : le paquet de l'auteur contient aussi des logos de radios françaises (`--logos logos_fr`).
> Ces images appartiennent aux radios et ne sont pas publiées ; sans cette option, on garde les logos d'origine.

## 5. Installer le paquet dans la voiture

1. Formatez la clé « PATCH » en FAT32, dézippez `out/SMEG_PLUS_UPG_C4.zip` dedans
   (dossier `SMEG_PLUS_UPG` à la racine).
2. Moteur tournant, insérez la clé. L'autoradio propose la mise à jour : **Oui**.
3. Écran bleu, textes, redémarrages : **ne touchez à rien** (de 15 à 30 minutes).
4. Quand la radio revient : **retirez la clé**. S'il repropose une mise à jour : **Non**, puis retirez la clé.
5. Contrôle rapide : appui long sur Réglages → la page « Informations système » s'affiche toujours.

En cas de problème : réinstallez avec la clé **ORIGINE** de la même façon.

## 6. Préparer le téléphone (une seule fois)

### 6.1 Installer SmegMirror

- Le plus simple : compiler l'APK avec `android/SmegMirror/build_sdk.sh` (voir
  [android/SmegMirror/README.md](../android/SmegMirror/README.md), il faut le SDK Android et un JDK),
  puis l'installer (`adb install -r app-debug.apk` ou copier l'APK sur le téléphone et l'ouvrir).

### 6.2 Démarrer Shizuku

Shizuku permet à SmegMirror de créer un **écran virtuel 800x480** où Waze tourne, sans rien afficher sur le téléphone.

1. Installez **Shizuku**.
2. Paramètres → À propos → touchez 7 fois « Numéro de build » (ou « Version de MIUI/HyperOS ») pour activer les **Options pour les développeurs**.
3. Options pour les développeurs → **Débogage sans fil** : activé.
4. Ouvrez Shizuku → « Démarrer par le débogage sans fil » → suivez le jumelage par code (la première fois).
5. Dans SmegMirror : **« Autoriser SmegMirror dans Shizuku »** → Accepter.

⚠ **Shizuku s'arrête à chaque redémarrage du téléphone** : refaites l'étape 4 après un redémarrage.

### 6.3 Activer le tactile (facultatif mais conseillé)

1. Dans SmegMirror : **« Activer le contrôle tactile »** → l'écran Accessibilité s'ouvre.
2. Activez **« SmegMirror : contrôle tactile »**.
3. Si c'est grisé (« paramètre restreint ») : Paramètres → Applis → SmegMirror → menu **⋮** →
   **« Autoriser les paramètres restreints »**, puis recommencez.
4. Xiaomi : mettez SmegMirror en *Démarrage automatique* et batterie *Aucune restriction*.
   Sur Xiaomi, il faut aussi activer **« Débogage USB (Paramètres de sécurité) »** dans les Options pour les développeurs.

### 6.4 Relier le téléphone à la voiture

1. Associez le téléphone à l'autoradio en Bluetooth (comme pour la musique).
2. Sur le téléphone : Paramètres → Partage de connexion → **Partage de connexion Bluetooth : activé**.
   (Il se **désactive après un redémarrage** du téléphone : pensez à le réactiver.)
3. La première fois, sur l'autoradio : Téléphone → paramètres du téléphone → cochez **Internet**.
   Ensuite, le paquet patché le redemande tout seul à chaque reconnexion.

## 7. Utilisation au quotidien

**Avant de partir, à l'arrêt :**

1. Téléphone : partage Bluetooth activé, Shizuku démarré.
2. SmegMirror → **Démarrer** (l'appli ne fait plus que Waze, en 800x480).
3. Autoradio : **appui court sur la touche Internet** (ou **appui long sur le bouton du comodo**).
   Waze apparaît en plein écran. L'adresse du téléphone est trouvée automatiquement, et la connexion
   Internet Bluetooth est demandée toute seule si elle manque.
4. Vous pouvez rouler : **Waze reste affiché et s'ouvre aussi en roulant**, le tactile reste actif (pour le passager).

**Pour sortir** : n'importe quelle touche de façade (Audio, Navigation, Réglages…).

**À savoir :**

- Après une marche arrière (caméra), l'autoradio revient sur Waze.
- La vraie notice (Réglages → Aide interactive) et le navigateur Internet gardent le blocage d'origine en roulant.
- **Appui long** sur Internet : la fenêtre d'origine (Citroën Multicity Connect).
- SmegMirror coupe l'option de développeur **« Forcer le mode bureau »** pendant le mirror et la rétablit à l'arrêt :
  sinon Android ajoute une barre de navigation à l'écran de Waze, qui perd sa barre d'heure d'arrivée.
- Bouton du comodo, appui court : page suivante (Audio → Navigation → Internet → Voiture → Ventilation → Réglages → Téléphone).
  L'appui long ne remet plus le trajet à zéro : il ouvre Waze.
- Musique en streaming Bluetooth + Waze en même temps : prévu par le firmware, **à confirmer en voiture**.
  (Le message « Internet indisponible pendant lecture Streaming Bluetooth » ne concerne que le vrai navigateur.)

## 8. Dépannage

| Problème | Solution |
|---|---|
| Écran noir ou « HTTP ERROR » à l'ouverture de Waze | Partage Bluetooth activé ? SmegMirror « EN MARCHE » ? Internet coché dans les profils du téléphone sur l'autoradio ? |
| SmegMirror : « Shizuku non démarré » | Le téléphone a redémarré : relancez Shizuku (§ 6.2, étape 4). |
| Le tactile ne répond pas | Service d'accessibilité SmegMirror actif (§ 6.3) ? |
| Coupures du son Bluetooth | Le profil de latence est agressif (0,8 s). Reconstruisez avec un profil moins agressif ou revenez à la clé ORIGINE. |
| « Forcer le mode bureau » resté désactivé (SmegMirror tué de force) | Le réactiver dans les Options pour les développeurs. |
| L'autoradio se comporte mal | Clé **ORIGINE** (§ 2), même procédure qu'au § 5. |

## 9. Ce qui est vérifié, et ce qui ne l'est pas

| Élément | Émulateur QEMU | Vraie voiture |
|---|---|---|
| Installation du paquet, contrôles, démarrage | ✅ | ✅ (versions précédentes) |
| Latence Bluetooth réduite | ✅ (valeurs en mémoire) | ✅ profil 1,5 s ; profil 0,8 s à confirmer |
| Mirror plein écran (appui court Internet), sans croix | ✅ | ✅ affichage (appui long, 04c) ; sans croix à confirmer |
| Appui long Internet → fenêtre d'origine | ✅ | à confirmer |
| Adresse du téléphone automatique | ✅ (code) | à confirmer |
| Mirror ouvert ET gardé en roulant, tactile en roulant | ✅ (vitesse simulée, essai en direct) | à confirmer |
| Retour sur Waze après marche arrière | ✅ | à confirmer |
| Comodo page suivante / appui long | ✅ | ✅ page suivante |
| Internet au relâchement, reconnexion Internet auto | ✅ | à confirmer |
| SmegMirror Waze 800x480 (Shizuku) | ✅ Waze réel affiché et piloté au tactile dans l'autoradio émulé (réseau USB) | ✅ sur le téléphone ; en voiture à confirmer |
| Mémoire du navigateur de l'autoradio (plus de rechargement toutes les 14 s) | ✅ 30 min stables | à confirmer |

Détails techniques : [docs/RESULTATS.md](RESULTATS.md), les plans `repack/*_plan.md` (un par patch) et
[android/SmegMirror/README.md](../android/SmegMirror/README.md).
