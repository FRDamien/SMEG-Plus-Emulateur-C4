# Réseau du SMEG émulé : périphérique QEMU `usb-eem` (2026-12-06)

## Fichiers
- Modèle : `emu/wsl/dev-eem.c` ; patch QEMU 9.2 : `emu/wsl/qemu_usb_eem.patch` (dev-eem.c + Kconfig `USB_EEM` + meson). `patch -p1 --dry-run` OK sur `~/smeg/repo/sources/qemu`.
- Build séparé : sources copiées dans `~/smeg/qemu-eem-src`, build dans `~/smeg/qemu-eem-build` → `qemu-system-ppc` (+ `qemu-system-x86_64` pour les tests).
  Configure identique au build actuel, sauf `--enable-slirp` (le build actuel est `--disable-slirp` : pas de `-netdev user`).
  libslirp n'est pas installée dans WSL (pas de sudo) : la libslirp 4.9.1 d'Ubuntu est extraite dans `~/smeg/slirp-local`, avec un rpath dans le binaire.
- Branchement à chaud : `emu/wsl/brancher_eem.sh` (QMP : `netdev_add user` puis `device_add usb-eem`). Options `--etat` et `--retirer`.
- Le binaire actuel `~/smeg/repo/build/qemu/qemu-system-ppc` n'a pas été modifié, et l'instance en cours n'a pas été touchée.

## Le modèle
- Une seule interface CDC 0x02/0x0c/0x07 avec 2 points d'accès bulk (IN 0x81 et OUT 0x02), de 64 octets en full speed et 512 en high speed. Le high speed est obligatoire : l'EHCI du SMEG n'a pas de compagnon.
- VID/PID 0525:a4a1, modifiables par les propriétés `vendorid` et `productid`. Le SMEG ne regarde de toute façon pas le VID/PID.
- Vers l'hôte, chaque transfert IN contient un seul paquet EEM.
  - Par défaut, bmCRC=0 avec la sentinelle `DE AD BE EF`. La propriété `crc=on` envoie une vraie CRC32 en petit-boutiste, mais elle est à éviter avec le SMEG (voir plus bas).
  - Un ZLE de 2 octets est ajouté si la longueur est un multiple de wMaxPacketSize.
- Depuis l'hôte : les paquets EEM sont réassemblés à travers les transferts. Les ZLE sont ignorés. La CRC est vérifiée et une erreur est seulement journalisée. Une commande Echo reçoit une Echo Response. Les autres commandes sont ignorées.
- `debug=on` : trace EEM sur stderr de QEMU.

### TESTÉ (Linux 7.0 `cdc_eem`, invité x86_64, `usb-ehci`, slirp)
- Énumération à 480 Mb/s.
- DHCP slirp, ping, `wget` de 3 Mo avec md5 identique, en `crc=off` comme en `crc=on`.
- Adresse statique 192.168.0.1/30 avec `net=192.168.0.0/24,host=192.168.0.2` : HTTP et ping vers 192.168.0.2 OK.
- `brancher_eem.sh` testé sur une instance x86 jetable (prise QMP séparée) : retrait de `benchusb`, `netdev_add`, `device_add` et `--retirer` OK.
- NON testé : sur le SMEG lui-même. Je n'ai lancé aucune instance SMEG, conformément à la consigne.

## Côté VxWorks (désassemblage de vxWorks.bin + module NAV)
### VÉRIFIÉ
- `usb2CdcInit` (0x522534) est appelé sans condition à la fin de `usrRoot` (0x21acd8).
- La correspondance se fait par **classe/sous-classe/protocole**, sans VID/PID.
  - « usb2CdcEem » est enregistré en 2/0x0c/7 via `usbHstDriverRegister`.
  - Les tests interface == 2, 0x0c, 7 sont en 0x5221bc..0x5221d4.
  - `usb2CdcEemDeviceAdd` (0x52496c) exige exactement 2 points d'accès : un bulk IN et un bulk OUT.
  - Aucune requête de classe, seulement SET_CONFIGURATION.
- Réception côté SMEG :
  - Tampon de 2048 octets, un paquet par transfert, sans réassemblage.
  - Avec bmCRC=0, il exige la sentinelle `de ad be ef`.
  - Avec bmCRC=1, son calcul de CRC est bogué (déduction de lecture) : d'où `crc=off` par défaut.
- Émission côté SMEG : bmCRC=1 avec une vraie CRC32, que le modèle accepte.
- Interface END : `muxDevLoad(cdcEndLoad)`, puis `muxDevStart`, puis `ipAttach(unit,"cdc")` → nom **`cdc0`** (fonction de liaison 0x526500).
- **Pas de DHCP et pas d'IP côté BSP.** C'est l'application NAV qui configure `cdc0` :
  - `C_BCM_CON_DriverWrapperUSB_CDC::D_Connect` (0x4c493d4) appelle `ifconfig("cdc0 192.168.0.1 netmask 255.255.255.252 up")`.
  - Cet appel suit `usbDevEventRegister(7,…,EvtUSB_CDCDeviceAttachedCback)`.
- Le pare-feu de `C_BCM_CON_Connector::Init` bloque 192.168.0.2:8080 sur ppp2 et PAN0. Le « téléphone USB » attendu est donc **192.168.0.2**. C'est pour cela que `brancher_eem.sh` utilise `MODE=smeg` par défaut : slirp en 192.168.0.0/24 avec l'hôte en 192.168.0.2.
- Fonctions shell présentes :
  - `ifconfig` 0x458d98, `ping` 0x459184, `routec`, `routeAdd` ;
  - `ipcom_sysvar_set` 0x3256b0, `ipcom_sysvar_get` 0x3255d8 ;
  - `ipdhcpc_*` ;
  - variables de trace `usb2CdcDebug` 0x866e1c et `usb2CdcEemDebug` 0x866e20 (mettre à 2) ;
  - telnet ipcom sur le port 23.
- `ipdnsc.primaryns` est vide par défaut.

### HYPOTHÈSES
- `D_Connect` n'est appelé que si la machine d'états de connectivité choisit le profil USB_CDC. Sinon, il faut faire l'`ifconfig` à la main (ci-dessous).
- Le patch mirror lit `ipdnsc.primaryns`, qui reste vide sur cdc0 puisqu'il n'y a pas de DHCP. Il prend alors son repli `http://192.168.44.1:8080/`. Il faut donc forcer `primaryns` = 192.168.0.2.
- Dans `ipcom_sysvar_set`, le 3ᵉ argument 1 correspond à OVERWRITE (valeur ipcom habituelle).

## Utiliser le nouveau binaire au prochain lancement (lanceurs non modifiés)
`emulation/launch.sh` code le chemin en dur (`$PWD/build/qemu/qemu-system-ppc`) : il n'y a **aucune variable d'environnement** pour le changer.
Une fois l'instance actuelle ARRÊTÉE :
```
cd ~/smeg/repo/build/qemu
cp -p qemu-system-ppc qemu-system-ppc.sans-eem          # sauvegarde
ln -sf ~/smeg/qemu-eem-build/qemu-system-ppc qemu-system-ppc
# retour arrière : mv -f qemu-system-ppc.sans-eem qemu-system-ppc
```
Attention : `rebuild_qemu.sh` refait un `ninja` dans `build/qemu`, ce qui remplace le lien. Pour la durée, appliquer `qemu_usb_eem.patch` à `sources/qemu`, puis lancer `meson configure -Dslirp=enabled` avec `PKG_CONFIG_PATH=~/smeg/slirp-local/root/usr/lib/x86_64-linux-gnu/pkgconfig` dans `build/qemu`.
Le build séparé est une copie des sources du 06/12 : les patchs `emulation/*.c` appliqués plus tard par `rebuild_qemu.sh` n'y sont pas.

L'EHCI du SMEG n'existe que si `SMEG_USB_MEDIA` est défini, et il n'a **qu'un port** (`portnr = 1`). Il y a deux façons de libérer ce port pour `usb-eem` :
- lancer avec la clé et `SMEG_USB_HOTPLUG=1`, ce qui crée le contrôleur sans clé branchée ;
- laisser `brancher_eem.sh` retirer `benchusb` (`GARDER_CLE=1` pour l'en empêcher).

## Commandes
```
# WSL : serveur (faux téléphone) sur le port 8080 de WSL, puis :
bash /mnt/c/SMEG/emu/wsl/brancher_eem.sh            # MODE=smeg (défaut) ; DEBUG=1 pour tracer
bash /mnt/c/SMEG/emu/wsl/brancher_eem.sh --etat
# shell VxWorks (vxsh.py), si cdc0 n'est pas configurée par l'appli :
usb2CdcEemDebug = 2
ifconfig "cdc0 192.168.0.1 netmask 255.255.255.252 up"
ping "192.168.0.2"
ipcom_sysvar_set "ipdnsc.primaryns", "192.168.0.2", 1
ifconfig "cdc0"
```
Avec `MODE=slirp` (10.0.2.0/24, hôte 10.0.2.2), il faut à la place :
- `ifconfig "cdc0 10.0.2.15 netmask 255.255.255.0 up"` et primaryns = 10.0.2.2 ;
- ou `ipdhcpc` (non vérifié).

slirp refuse `dns=` égal à l'hôte et un `guestfwd` sur l'adresse DNS (testé). Le DHCP de slirp ne peut donc pas fournir lui-même primaryns = hôte.

Serveur sous Windows plutôt que WSL (WSL en NAT, passerelle 172.23.192.1) : il faut un relais dans WSL de 127.0.0.1:8080 vers 172.23.192.1:8080, car `adb forward` n'écoute que sur le 127.0.0.1 de Windows.

## Essai sur le SMEG (07/12, matin) — VALIDÉ
- 1er essai : rien (pas de cdc0). Trace gdb (`emu/wsl/trace_eem.py`) : l'énumération lit le descripteur de configuration puis le refuse (-7) :
  le contrôle des points d'accès (0x55f4bc) exige wMaxPacketSize = 512 en haute vitesse, or le modèle servait le descripteur
  PLEINE vitesse (64) : il manquait `handle_attach = usb_desc_attach` (choix du descripteur selon la vitesse au branchement). Corrigé.
- Ensuite : `cdc0` configurée PAR L'APPLI NAV toute seule (192.168.0.1/30), ping 192.168.0.2 OK.
- `ipcom_sysvar_set "ipdnsc.primaryns", "192.168.0.2", 1` puis Internet court -> le mirror affiche le faux téléphone
  (android/SmegMirror/test-pc/TestServer sous Windows + `emu/wsl/relais_8080.py` dans WSL). Lanceur : `emu/wsl/direct_eem.sh`.
- Tactile (`emu/wsl/tactile_direct.py`) : appuis reçus à l'arrêt ET en roulant (50 km/h simulés). Coordonnées fausses sous
  QtWebKit avec offsetLeft (-200,368 pour 200,380) -> Page.java box() calcule la position par centrage : corrigé, coordonnées exactes.
- Mode auto : le SMEG ouvre le flux MJPEG puis bascule en JPEG au bout de 6 s (onload du MJPEG jamais vu sous QtWebKit ?).
