# Tests à faire en voiture par telnet (shell du SMEG)

Liste tenue à jour : chaque test qu'on ne peut faire qu'avec la vraie voiture, avec la commande exacte et ce
qu'on attend. **Tout est en lecture seule** sauf mention contraire.

Accès : PC relié au Pi en Ethernet → `bash pi/voiture.sh` (état), puis les commandes du shell du SMEG, ligne par
ligne, via le Pi (`telnet 192.168.0.1`, ou `shell_smeg.sh` côté émulateur). Le shell avale ~1 ligne/s.

⚠ Variables du shell : toujours des noms `smeg…` (`smegp`, `smegtb`…). `tw`, `b`… sont des FONCTIONS du noyau :
`tw=malloc(…)` écrit dans leur code et plante le SMEG (vu en émulateur le 11/12).

## 1. Après le flash du paquet 2026-12-11 (crochet vidéo ; les boutons clim n'y sont PAS)

✅ Fait le 15/12 : 1.1 OK, 1.2 = `0x130b050` (**ELLIPTIC** en voiture), 1.3 OK, 1.4 OK, 1.5 = 0,53 i/s (35 copies en 66 s,
P+32 = 184 tops), 1.6 = P+44 égal à P+28. Limite = partage USB téléphone → Pi (~380 Ko/s).

| # | Quoi | Commandes | Attendu |
|---|------|-----------|---------|
| 1.1 | Crochet présent (vient du flash) | `*0x0205852c` `*0x020420dc` `*0x01a63210` | `0x48d14a90` `0x48d2b1e0` `0x4930a2e0` |
| 1.2 | Thème chargé | `smegtb=*(*0x036d3880+0x10)` puis `*smegtb` | `0xedf908` (GRAPHIC) |
| 1.3 | Tâche de copie lancée | `smegp=*0x036deea8` puis `*(smegp+40)` | identifiant de tâche ≠ 0 (`i` : tâche `tSmegCp`) |
| 1.4 | Minuteur vivant | `*(smegp+56)` deux fois à 5 s d'écart | +50 environ (10 battements/s) |
| 1.5 | Débit réel (mirror ouvert, SmegMirror en RAW) | `*(smegp+28)` à t et t+60 s ; `*(smegp+32)` | (Δ copies)/60 = images/s ; P+32 = durée d'une copie en tops (500/s) |
| 1.6 | Images envoyées à l'écran | `*(smegp+44)` | = `*(smegp+28)` (chaque copie affichée) |
| 1.7 | Si pas d'image | `*(smegp+24)` `*(smegp+20)` `*(smegp+36)` | étape (1 ouverture source, 2 destination, 3 lecture, 4 écriture, 5 nouvelle image), dernier code de retour, dernier n° lu dans /pi/n |

## 2. Boutons clim du bandeau

| # | Quoi | Commandes | Attendu |
|---|------|-----------|---------|
| 2.1 | Écran clim courant | `smegcl=*0x036d40b8` puis `*(smegcl+0x7c)` | -1 si l'écran clim n'a jamais été ouvert depuis le démarrage, sinon 0..5 |
| 2.2 | Configuration clim de la voiture | `smegcf=*(*0x03677944+0x84)` puis `*(smegcf+4)` et `*(char*)(smegcf+8)` | à noter : donne l'écran utilisé par le crochet (cfg+4 = 2 → 3 − (cfg+8 = 0) ; 3 → 5 − (cfg+8 = 0) ; sinon (cfg+4 = 1) ; écran = [4,3,5,1,2,0][config]) |
| 2.3 | Appui sur « + » du bandeau | (à l'écran) puis 2.1 | la consigne gauche monte ; noter si rien ne bouge |

## 3. Bandeau

| # | Quoi | Commandes | Attendu |
|---|------|-----------|---------|
| 3.1 | Température habitacle (DY vide) | à définir : relever les messages clim 21/x reçus par l'IHM | trouver quel message porte la température intérieure |

## Historique

- 15/12 : section 1 faite en voiture (vidéo native affichée, pas de tactile).
- 11/12 : liste créée (demande utilisateur : « mettre d'un côté tous les tests à faire via telnet »).
