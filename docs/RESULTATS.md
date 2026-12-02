# Résultats en images

Toutes les images sont des **captures de l'émulateur** (QEMU, firmware SMEG+ 5.43.A.R2, profil Citroën C4 Picasso II). Il n'y a aucune photo de voiture. Le firmware n'est pas fourni : chacun utilise son propre paquet de mise à jour.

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
