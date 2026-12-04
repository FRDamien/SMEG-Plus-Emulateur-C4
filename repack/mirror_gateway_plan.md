# Mirror : URL construite à l'appui long avec l'adresse du téléphone (passerelle PAN)

Firmware NAV 5.43.A.R2. Suite de `mirror_plan.md` (§8-9). Analyse en **lecture seule** du 2026-12-04 :
aucun paquet construit, aucun fichier du dépôt modifié en dehors de ce document.

## Verdict
**Faisable, en restant dans le flux 1, sans nouvelle RAM.** Au moment de l'appui long, l'accroche lit la variable
système IPCOM **`ipdnsc.primaryns`**, avec la fonction du noyau `ipcom_sysvar_get` @0x003255d8. Le client DHCP
VxWorks y écrit le DNS reçu du téléphone. Sur un partage de connexion Bluetooth Android, ce DNS est l'adresse du
téléphone, c'est-à-dire la passerelle. L'accroche construit ensuite `L"http://a.b.c.d:8080/"` dans sa pile. Si la
variable est vide, absente ou invalide, elle reprend l'URL fixe actuelle (0x028899e4).
Le code est assemblé, les octets d'origine sont vérifiés et l'émulation unicorn passe (13 cas sur 13), avec le
**vrai** `std::wstring::assign` du firmware. **Pas encore testé dans QEMU ni dans la voiture.**

## 1. Où trouver l'adresse du téléphone

### 1.1 Ce que fait le firmware (certain : code désassemblé)
| Élément | Adresse | Preuve |
|---|---|---|
| Connexion PAN | `C_BCM_CON_DriverWrapperBT_PAN::D_Connect` @04c47eb4 (flux 2) | `ipcom_sysvar_set("ipdhcpc.option.requested_options","1 3 6 55")` puis `ifconfig "PAN0 dhcp"` (0x00458d98). Les options demandées sont 3 (routeur) et 6 (DNS). |
| Bail DHCP | `ipdhcpc_iflease` @0x003209bc (BSP, base 0x200000) | route par défaut `SIOCADDRT` + journal « added default gateway = %s », **puis `ipcom_sysvar_set("ipdnsc.primaryns", inet_ntop(DNS[0]))`** @0x00320fe8..0x00320ff4 (puis secondary, tertiary, quaternary et ipsntp). |
| Lecture par l'appli | `C_BCM_CON_Connector` (flux 2) sur `EVT_PAN_DHCP_ACQUIRED` | journal « Address: » (ifAddrGet "PAN0") puis **`ipcom_sysvar_get("ipdnsc.primaryns",0,0)`** -> « Primary DNS: … ». Le module Internet lit donc lui-même cette variable après le DHCP PAN. Même chose dans `Executor::C_BCM_CON_Cheat_Codes::NetinfoCheatCode`. |
| Valeur au démarrage | table `ipdnsc_configure` @0x007a0650 | `ipdnsc.primaryns = ""`, d'où le repli. |
| Fin DUN | `C_BCM_CON_DriverWrapperBT::End` | met `primaryns = ""`, d'où le repli. |
| Fin PAN (`PAN0 -dhcp`) | `ipdhcpc_ifunlease_locked` | **ne remet pas la variable à zéro** : la dernière adresse reste (voir risques). |
| Seuls autres écrivains | `updatePPPDNS` (DUN/PPP) | DNS de l'opérateur, seulement pendant une session DUN. |

`ipcom_sysvar_get(name, buf, &size)` (désassemblé @0x00325330) : prend le mutex des sysvars, cherche la
variable, puis :
- si `*size >= strlen+1` : copie le texte avec son NUL, met `*size = strlen` et renvoie `buf` ;
- sinon : renvoie NULL ;
- relâche le mutex.

Elle ne fait **aucune E/S, aucune attente réseau ni aucun appel bloquant**. Le mutex n'est tenu que le temps d'un
memcpy. Le module Internet l'appelle déjà depuis ses propres tâches. Elle est donc sûre depuis le fil qui appelle
`CreateLoadURL` (tâche du module Internet, lr = 0x04cd41c4).

### 1.2 Espace mémoire flux 1 / flux 2 (certain)
VxWorks 6.7 charge ici des modules noyau (DKM), dans un seul espace d'adressage plat :
- le flux 2 appelle directement `CreateLoadURL` du flux 1 (0x026f3cf4) et les fonctions du BSP par adresse
  absolue (`ipcom_sysvar_get` 0x003255d8, `ifAddrGet` 0x00568fe4…) ;
- le registre r13 (SDA du noyau) est commun à toutes ces tâches.

La donnée n'est d'ailleurs ni dans le flux 1 ni dans le flux 2 : elle est dans le noyau IPCOM, qu'on peut lire de
partout. Aucune variable globale du flux 2 n'est nécessaire.

### 1.3 Pourquoi le DNS plutôt que la vraie passerelle
- Le firmware **ne garde la passerelle que dans la table de routage**. Le rappel d'options
  `ipdhcpc_option_callback` @0x00211644 pointe vers un défaut qui ignore tout, et `ConnectivityDhcpClientHook`
  est sans rapport.
- La lire demanderait `ipcom_sysctl` (NET_RT_DUMP) avec un tampon alloué, puis l'analyse de messages `rt_msghdr`
  et de sockaddr de longueur variable : environ 3 fois plus de code, plus fragile.
- L'adresse PAN du SMEG (`ifAddrGet("PAN0")`) ne donne pas celle du téléphone : depuis Android 11, la partie hôte
  n'est pas forcément « .1 ».
- **Variante B (non écrite)** : la route par défaut lue par `ipcom_sysctl`. À n'écrire que si le test voiture
  montre DNS ≠ passerelle.

**Hypothèse à confirmer (Android)** : le serveur DHCP du partage de connexion (`IpServer`/`DhcpServer`, Android
10 et plus) annonce comme routeur **et** comme DNS l'adresse du téléphone sur l'interface bt-pan. C'est le
comportement d'AOSP. Pour HyperOS, ce n'est pas vérifié. Deux moyens de contrôle :
- dans la voiture : journal spy « Primary DNS: … » (Connector), ou cheat-code NETINFO s'il est accessible ;
- ou afficher dans SmegMirror l'adresse bt-pan du téléphone et la comparer.

## 2. Patch proposé

### 2.1 Zones
| Zone | Plage | Statut |
|---|---|---|
| EGG2, P1/P2/P3, STUB, sites Aide interactive | voir mirror_plan §8 | inchangés |
| URL fixe (repli) | 0x028899e4..0x02889b44 (Rosace_enable) | **inchangée**, sert de repli |
| STUB | 0x02889b44 (28 o) | inchangé |
| croix_mirror CAVE | 0x02889ca0..0x02889d20 | inchangé |
| **BUILD (nouveau)** | **0x02889e00..0x02889f28** (296 o, dans `do_test_Rosace_init` 0x02889e00..0x02889f5c, morte) | libre ; origine vérifiée |
| **HOOK v3** | **0x02889f5c..0x0288a014** (184 o au lieu de 176, dans `do_test_TFT_available` qui finit en 0x0288a038) | remplace le HOOK de patch_mirror |
| futur internet auto | 0x027fedf4 (4 o) | hors zone |

Le script vérifie l'absence de chevauchement avec tous les patchs de `bt_agressif_mirror_comodo.json`, de
`croix_mirror.json`, avec 0x027fedf4 et avec la zone URL entière (175 caractères).
`do_test_Rosace_init` a le même statut que les autres `do_test_Rosace_*` (mirror_plan §8 « Contrôle des zones ») :
- aucune référence hors de ses branches internes et de son FDE ;
- son nom n'existe que dans la table de symboles du shell.

### 2.2 Code

**HOOK v3** (0x02889f5c). Les tests sont identiques à la version actuelle (drapeau MIRR, wstring Dinkumware,
« qr » « c: »). Seule change la partie qui fournit l'URL :
```
02889f5c  stwu r1,-0x30(r1) ; mflr r0 ; stw r0,0x34(r1) ; stw r31,0x2c(r1) ; mr r31,r1   (= prologue du FDE)
02889f70  stw r3,8(r31) ; stw r4,0xc(r31)
02889f78  FLAG==MAGIC ? sinon -> out
02889f90  texte = (cap>=8) ? *(r4+4) : r4+4 ; "qr" "c:" ? sinon -> out
02889fcc  stwu r1,-0x50(r1)          ; tampon wchar_t[32] en r1+8 (CFA = r31+0x30 : déroulement inchangé)
02889fd0  addi r3,r1,8
02889fd4  bl   0x02889e00            ; BUILD -> r4 = URL (tampon ou URL fixe)
02889fd8  lwz  r3,0xc(r31)           ; la wstring de l'appelant
02889fdc  lis/addi/mtctr/bctrl 0x0216d9b4   ; std::wstring::operator=(const wchar_t*)
02889fec  addi r1,r1,0x50
02889ff0  out: lwz r3,8(r31) ; lwz r4,0xc(r31) ; épilogue ; stwu r1,-0x20(r1) ; b 0x026f3cf8
```
**BUILD** (0x02889e00). C'est une fonction feuille vue de l'accroche. Elle n'appelle que du C (pas d'exception
C++) :
```
02889e00  cadre 0x30 ; r31 = tampon wchar_t
02889e14  size(r1+0x18)=16 ; ipcom_sysvar_get("ipdnsc.primaryns", r1+8, &size)  [lis/addi/mtctr/bctrl 0x003255d8]
02889e3c  NULL (absente, ou >= 16 caractères) -> repli
02889e44  validation : seulement des chiffres et des '.', exactement 3 points, longueur >= 7
          (la longueur <= 15 est garantie par le tampon de 16 o) ; sinon -> repli
02889e94  w("http://") ; w(adresse) ; w(":8080/") ; NUL 16 bits ; r4 = tampon
02889ec8  repli : r4 = 0x028899e4 (URL fixe UTF-16BE actuelle)
02889ed0  épilogue ; blr
02889ee8  w : boucle ASCII -> UTF-16BE (lbz / sth), beqlr sur le NUL
02889f04  constantes "ipdnsc.primaryns\0" "http://\0" ":8080/\0"
```
Piège évité : `addi r0,r0,-0x30` vaut `li r0,-0x30` en PowerPC (rA=0 signifie la valeur 0). Le validateur
travaille donc sur r9. C'est la 1re version de l'émulation qui l'a révélé.

### 2.3 Octets (contrôlés sur le `f_BigQuick.bin.dec` d'ORIGINE)
- **0x02889f5c** (184 o)
  - orig : `9421ffd0 7c0802a6 90010034 93e1002c 7c3f0b78 3d200289 39299840 7d2903a6 4e800421 7c601b78 901f0008 801f0008 2f800000 419e0088 807f0008 3d200288 3929dd80 7d2903a6 4e800421 7c601b78 2f800000 419e0038 3d200330 3869aca8 38800000 38a00000 38c00000 38e00000 39000000 39200000 3d600103 396b46d0 7d6903a6 4e800421 48000034 3d200330 3869aca8 38800000 38a00000 38c00000 38e00000 39000000 39200000 3d600103 396b46d0 7d6903a6`
  - new : `9421ffd0 7c0802a6 90010034 93e1002c 7c3f0b78 907f0008 909f000c 3d200378 8009d700 3d604d49 616b5252 7f805800 409e0064 80040018 2b800008 39240004 419c0008 81240004 80090000 3d600071 616b0072 7f805800 409e003c 80090004 3d600063 616b003a 7f805800 409e0028 9421ffb0 38610008 4bfffe2d 807f000c 3d200217 3929d9b4 7d2903a6 4e800421 38210050 807f0008 809f000c 81610000 800b0004 7c0803a6 83ebfffc 7d615b78 9421ffe0 4be69ce8`
- **0x02889e00** (296 o)
  - orig : `9421feb0 7c0802a6 90010154 93a10144 93e1014c 7c3f0b78 3d200289 39299840 …` (texte complet dans le JSON)
  - new : `9421ffd0 7c0802a6 90010034 93e1002c 7c7f1b78 38000010 90010018 3c600289 38639f04 38810008 38a10018 3d200032 392955d8 7d2903a6 4e800421 2f830000 419e0088 39410008 39600000 39800000 892a0000 2f890000 419e002c 394a0001 398c0001 2f89002e 409e000c 396b0001 4bffffe0 3929ffd0 2b890009 419d004c 4bffffd0 2f8b0003 409e0040 2f8c0007 419c0038 7fe9fb78 3d400289 394a9f18 48000049 39410008 48000041 3d400289 394a9f20 48000035 38000000 b0090000 7fe4fb78 4800000c 3c800289 388499e4 81610000 800b0004 7c0803a6 83ebfffc 7d615b78 4e800020 880a0000 2f800000 4d9e0020 b0090000 394a0001 39290002 4bffffe8 6970646e 73632e70 72696d61 72796e73 00000000 68747470 3a2f2f00 3a383038 302f0000`

Fichiers produits (gardés dans le dépôt : `repack/patch_mirror_gw.py` et `emu/patches/mirror_gateway.json` ; les autres étaient temporaires) :
- `mirror_gw.py` : générateur, contrôle et émulation. Il importe `repack\patch_mirror.py` en lecture seule.
- `mirror_gateway.json` : les 2 entrées seules.
- `bt_agressif_mirror_gw_comodo.json` : `bt_agressif_mirror_comodo.json` avec l'entrée HOOK remplacée et BUILD
  ajouté (16 entrées, toutes les origines revérifiées). À combiner avec `croix_mirror.json` (+ 0x027fedf4).

**Fusion** : l'adresse HOOK est la même que dans l'ancien JSON. Il faut **remplacer** son entrée, pas en ajouter
une. Pour l'intégrer proprement, il faudrait reprendre `build_hook()` de `patch_mirror.py` et ajouter BUILD (à
faire si validé).

### 2.4 Émulation unicorn : 13/13 OK
Image = .dec d'origine + `bt_agressif_mirror_comodo.json` + `croix_mirror.json` + les 2 nouvelles entrées.
- Départ en 0x026f3cf4, wstring Dinkumware réelle (+4 tampon ou pointeur, +0x14 taille, +0x18 capacité).
- `ipcom_sysvar_get` est simulé selon son désassemblage, y compris le refus si le tampon est trop petit.
- **`std::wstring::assign` du firmware est exécuté pour de vrai** : seul `operator new` @0x0029c0a8 est simulé.

| Drapeau | URL d'entrée | primaryns | Résultat |
|---|---|---|---|
| MIRR | qrc:/UserGuide/index_FR.html | 10.72.26.1 | `http://10.72.26.1:8080/` (taille 23) |
| MIRR | idem | 192.168.44.1 | `http://192.168.44.1:8080/` |
| MIRR | idem | 172.16.255.254 | `http://172.16.255.254:8080/` (27 caractères, IP de 15 car. : maximum) |
| MIRR | idem | 10.72.26.198 | `http://10.72.26.198:8080/` |
| MIRR | idem | absente / "" / "1.2.3" / "fe80::1" / 19 car. / "10.0.0.1x" | repli `http://www.google.fr` |
| MIRR | qrc:/a (texte court dans le tampon) | 10.72.26.1 | `http://10.72.26.1:8080/` |
| 0 | qrc:/… | 10.72.26.1 | inchangé (vraie notice) |
| MIRR | http://portail/ | 10.72.26.1 | inchangé |

Dans tous les cas, l'émulation reprend en 0x026f3cf8 avec :
- un cadre de 0x20 ;
- r3, r4, LR et r13..r31 intacts ;
- une taille de wstring cohérente.

## 3. Risques, certain / hypothèse

**Certain (code et octets)**
- Le DHCP PAN écrit `ipdnsc.primaryns`, et le module Internet la relit après `EVT_PAN_DHCP_ACQUIRED`.
- `ipcom_sysvar_get` ne bloque pas, et sa sémantique est connue.
- L'espace d'adressage est plat.
- Les octets d'origine sont vérifiés, les zones sont libres et ne se chevauchent pas.
- Le HOOK garde le prologue du FDE et un CFA r31+0x30.

**Hypothèses**
1. **Android** : DNS annoncé = adresse du téléphone = passerelle (AOSP oui ; HyperOS à vérifier). Si c'est faux,
   par exemple un DNS public, l'URL pointe ailleurs : il faudra la variante B.
2. **Valeur restée en mémoire** : après une déconnexion PAN, l'ancienne adresse reste. Un appui long sans PAN
   ouvre `http://<ancienne IP>:8080/` (échec de chargement, sans danger) et pas l'URL de repli. Le repli ne joue
   qu'avant tout DHCP depuis le démarrage, ou après une session DUN (variable "").
3. **Session DUN (PPP) active** : primaryns = DNS de l'opérateur, donc URL inutile. C'est sans conséquence, le
   mirror demande de toute façon le PAN.
4. Une adresse aberrante mais bien formée (`999.1.1.1`) passe la validation : l'URL est invalide, sans danger.
5. Pas de FDE propre pour BUILD (dans `do_test_Rosace_init`, CFA différent). Ce n'est pas grave tant qu'aucune
   exception C++ ne traverse BUILD : il n'appelle que `ipcom_sysvar_get`, qui est en C. `operator=` est appelé
   depuis le HOOK, dont le FDE est correct.
6. Le reste ne change pas par rapport à mirror_plan : la vue web est masquée en roulant, le rendu MJPEG et la
   taille de la zone ne changent pas.

## 4. Plan de test QEMU
L'émulateur n'a pas de Bluetooth PAN : aucun DHCP sur PAN0, donc `ipdnsc.primaryns` vaut "" (valeur par défaut).
Les deux branches se testent quand même :
1. **Paquet** : `bt_agressif_mirror_gw_comodo.json` + `croix_mirror.json`, puis `repack_smeg` et `slim_c4`, puis
   installation comme pour le test précédent (`enchainer_mirror.sh`).
2. **Repli** : appui long Internet. Avec gdb (`trace_mirror.py`, PhyMemMode), placer des points d'arrêt :
   - 0x02889e3c : retour de `ipcom_sysvar_get`, r3 attendu = 0 ;
   - 0x02889fd8 : r4 attendu = 0x028899e4 ;
   - 0x04cd41c4 : la wstring doit valoir l'URL fixe.

   Le résultat doit être identique au test du 2026-12-02.
3. **Branche adresse, sans gdb** : dans le shell VxWorks (`vxsh.py`, shell C), taper
   `ipcom_sysvar_set("ipdnsc.primaryns","10.72.26.1",1)`. On peut contrôler avec
   `ipcom_sysvar_get("ipdnsc.primaryns",0,0)` (le shell affiche le pointeur ; `d` le texte).
   Puis faire un appui long : en 0x04cd41c4, la wstring doit valoir `http://10.72.26.1:8080/` (taille 0x17).
   Refaire avec `172.16.255.254` (taille 0x1b), puis `""` (retour au repli).
4. **Variante par injection** si le shell n'est pas disponible : point d'arrêt en 0x02889e3c, écrire l'ASCII
   `10.72.26.1\0` en r1+8, puis r3 = r1+8, et continuer.
5. **Non-régressions** :
   - Aide interactive donne la vraie notice ;
   - Internet court ;
   - croix masquée ;
   - comodo ;
   - Réglages long et Audio long.
6. **Voiture (à l'arrêt)** : partage BT actif, SmegMirror sur le port 8080, appui long. Vérifier l'adresse affichée
   par SmegMirror et, si possible, la trace spy « Primary DNS: ». Si la page ne charge pas mais que l'adresse est
   bien celle du téléphone : le problème vient de la route, de la page ou de QtWebKit, pas de l'URL.

**Recommandation** : pour le repli, prendre plutôt `http://192.168.44.1:8080/` (ancienne valeur par défaut
d'Android) que google.fr, avec `patch_mirror.py --url`. L'URL de repli est le seul élément qu'il faut choisir avant
de construire le paquet.
