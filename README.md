# SMEG+ 5.43.A.R2 — émulateur QEMU, variante Citroën C4 Picasso II, et notes de rétro-ingénierie

*English summary: add-ons for the [jlfernandes22/SMEG5.43.A.R2](https://github.com/jlfernandes22/SMEG5.43.A.R2) QEMU machine that runs the real PSA/Citroën SMEG+ firmware: a Citroën C4 Picasso II profile, a fix for a DMA race in the emulated SD controller that froze the UI, a simulated climate ECU so the climate page responds to touches, and reverse-engineering notes (CAN frames, config keys, addresses). No firmware is included: bring your own update package.*

Ce dépôt **ne contient aucun fichier du firmware** (ni paquet de mise à jour, ni binaire, ni décompilation). Il ajoute des scripts, des correctifs et de la documentation à la machine QEMU de [jlfernandes22/SMEG5.43.A.R2](https://github.com/jlfernandes22/SMEG5.43.A.R2) (GPLv2), testée au commit `b3b2bd2`.

Tout est d'abord validé dans l'émulateur. Les paquets du [tutoriel](docs/TUTORIEL.md) ont ensuite été testés par l'auteur dans sa propre voiture.

## Tutoriel : Waze sur l'écran SMEG+ de A à Z

**[docs/TUTORIEL.md](docs/TUTORIEL.md)** : construire le paquet patché, l'installer, préparer le téléphone (SmegMirror + Shizuku) et afficher Waze en plein écran sur l'autoradio.

## Résultats en images

[![Écran de mise à jour dans l'émulateur](docs/captures/maj_ecran_bleu.png)](docs/RESULTATS.md)

Captures de l'émulateur : écran bleu de mise à jour, application après mise à jour, pages C4 → **[docs/RESULTATS.md](docs/RESULTATS.md)**

## Ce qui est apporté

| Apport | Fichier | Détail |
|---|---|---|
| Correctif du gel de l'IHM | `emu/wsl/patch_sdhc_dma.py` | Course dans le contrôleur SD émulé : la requête DMA restait haute, le DMA de la lecture suivante partait avant CMD17, et la carte restait bloquée en « sendingdata ». Résultat : lectures SD en échec et IHM figée. |
| Calculateur de clim simulé | `emu/wsl/patch_bench_clim_ecu.py` | Lit `ETAT_PUSH_TACT` (CAN 0x364) émis par le SMEG et renvoie `ETAT_CLIM_AV` (CAN 0x350). Consignes, pulseur, A/C, AUTO, recyclage, répartition et mono réagissent. |
| Menu CLIMATISATION | `emu/wsl/populate_c4.sh` (`CLIM_OPTS`) | Fait apparaître l'onglet gauche de la page Ventilation : la combinaison d'options d'usine ne correspond à aucun menu prévu par le firmware. |
| Message clim simulé | `emu/wsl/patch_bench_clim.py` | Ajoute `ETAT_CLIM_AV` aux messages véhicule de la machine. |
| Profil C4 Picasso II | `emu/wsl/populate_c4.sh`, `launch_c4.sh` | Thèmes G7, skin GRAPHIC (101), marque Citroën, écran LCD combiné, page Voiture = conso + CHECK, antivol neutralisé (VIS 0xFF), français. |
| Logo de démarrage de la marque | `emu/wsl/logo_citroen.sh` | Écrit le logo Citroën dans la NAND émulée par la fonction native du diagnostic (sinon logo Peugeot par défaut). |
| Façade virtuelle C4 | `emu/wsl/c4_panel.py` | Touches Ventilation, Voiture, Audio, Navigation, Réglages, Internet, Téléphone, Source (codes relevés dans le firmware). |
| Carte réseau USB émulée (CDC-EEM) | `emu/wsl/dev-eem.c`, `qemu_usb_eem.patch`, `brancher_eem.sh` | L'autoradio émulé voit un « téléphone » USB et joint SmegMirror (vrai téléphone ou faux) : essai en direct du mirror, tactile compris. Voir `emu/RESEAU_EEM.md`. |
| Appli Android SmegMirror | `android/SmegMirror` | Waze dans un écran virtuel 800x480 (Shizuku), servi en JPEG à l'autoradio, contrôle tactile. |
| Outils | `emu/wsl/*.sh`, `vxsh.py`, `qmp*.py` | Lancement, attente de l'IHM, capture d'écran stable, shell VxWorks par la console série, traces GDB. |
| Notes | `RAPPORT_EMULATEUR_SMEG.md` | Démarche, statuts (Validé / Échec / Bloqué), trames CAN, clés `up_config`, adresses de fonctions. |

## Prérequis

- Windows avec WSL2 (Ubuntu), ou Linux.
- La machine QEMU de jlfernandes22 compilée dans `~/smeg/repo`, en suivant son README.
- **Votre propre** paquet de mise à jour SMEG+ 5.43.A.R2, placé là où le README amont l'indique.
- Ce dépôt cloné dans `C:\SMEG`, vu depuis WSL comme `/mnt/c/SMEG`. Les scripts utilisent ce chemin en dur.

## Utilisation rapide (WSL)

```bash
bash /mnt/c/SMEG/emu/wsl/rebuild_qemu.sh   # applique les 3 patchs à la machine et recompile qemu-system-ppc
bash /mnt/c/SMEG/emu/wsl/populate_c4.sh    # construit l'image NAND « C4 Picasso »
bash /mnt/c/SMEG/emu/wsl/launch_c4.sh      # lance l'émulateur + la façade C4
```

Options de `populate_c4.sh` : `SKIN=101` (GRAPHIC), `BRAND=2` (Citroën) et `PUSH="check"` (boutons de la page Voiture ; `PUSH="check perso"` ajoute « Paramétrage véhicule »).

Depuis Windows (Git Bash), passez par des scripts plutôt que des commandes en ligne, et ajoutez `MSYS_NO_PATHCONV=1` :
`MSYS_NO_PATHCONV=1 wsl.exe -d Ubuntu -- bash /mnt/c/SMEG/emu/wsl/run_c4_bg.sh`

## Soutenir le projet

Ce projet est fait sur mon temps libre. Si l'émulateur, le mirror ou les patchs vous sont utiles, vous pouvez le soutenir avec [GitHub Sponsors](https://github.com/sponsors/FRDamien) : **2 €, 5 € ou 10 € par mois, ou le montant de votre choix**. GitHub affiche les montants en dollars américains, ce qui donne à peu près les mêmes sommes en euros. Merci !

## Avertissements

- Projet personnel, sans lien avec Stellantis, PSA ou leurs fournisseurs. Les noms de marques appartiennent à leurs propriétaires.
- Licence : **GPLv2** (fichier [`LICENSE`](LICENSE)), comme la machine QEMU de jlfernandes22 dont ces travaux dérivent ; les patchs `patch_*.py` modifient du code GPLv2.
- Flasher un paquet modifié dans une vraie voiture comporte un risque : lisez la section « Risques » du [tutoriel](docs/TUTORIEL.md) et gardez une clé de secours avec le paquet officiel. Les réglages de l'émulateur ci-dessus ne concernent que l'image émulée.
