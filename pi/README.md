# Pont Raspberry Pi 4 : SMEG+ ↔ téléphone par USB

Le Pi remplace le Bluetooth (20-27 Ko/s) par une liaison USB entre le SMEG et le téléphone.

- **Côté SMEG** (port USB-C du Pi, mode périphérique `dwc2`) : gadget USB **CDC-EEM** (`/etc/init.d/smeg-eem`),
  adresse `192.168.0.2/30`. Le SMEG configure lui-même `cdc0` en `192.168.0.1/30` et attend le mirror en `http://192.168.0.2:8080/`.
- **Côté téléphone** (port USB-A du Pi) : partage de connexion USB du téléphone ; `/etc/smeg/surveille-tel`
  (service `smeg-tel`) lance `udhcpc` sur l'interface `rndis_host` / `cdc_ncm` qui apparaît.
- **Relais** (`smeg-relais`) : `socat` écoute sur 8080 et transmet chaque connexion au port 8080 du téléphone
  (passerelle du partage USB ; `telephone.txt` sur la carte pour forcer une adresse lors d'essais).

Système : Alpine Linux aarch64 « diskless » (tout en RAM, configuration dans `smegpi.apkovl.tar.gz` sur la carte).
Attention : `lbu` ignore `/etc/init.d` et `/root` ; ils sont ajoutés par `lbu include`.

Carte préparée sans droits administrateur sous Windows (MBR + FAT32 écrits directement sur le volume).
`usercfg.txt` : `dtoverlay=dwc2,dr_mode=peripheral`.

## Ethernet (accès direct en voiture) et économie d'énergie — 11/12/2026
- `eth0` en adresse fixe **192.168.50.1/24** (pas de passerelle : la route par défaut reste au Wi-Fi ou au téléphone).
  `udhcpd` (paquet `busybox-extras`, en cache sur la carte) distribue 192.168.50.10–20 **sur eth0 seulement**, sans routeur ni DNS :
  le PC branché en direct reçoit une adresse automatiquement et garde son Internet. Connexion : `ssh root@192.168.50.1`.
  Ne pas brancher eth0 sur une box : le Pi y servirait du DHCP.
- `usercfg.txt` : `dtoverlay=disable-bt`, `dtparam=audio=off`, `camera_auto_detect=0`, `display_auto_detect=0`, `disable_splash=1`
  (déjà : `arm_freq=600`, `over_voltage=-2`). `/etc/modprobe.d/smeg-eco.conf` : Bluetooth et décodeur HEVC non chargés.
  Sans écran branché au démarrage, le firmware n'active pas la sortie HDMI. Wi-Fi conservé (accès à la maison).
- Vérifié après redémarrage : eth0, wlan0 et usb0 ont leur adresse ; udhcpd, smeg-*, diag-* et sshd sont démarrés ; aucun module Bluetooth ni HEVC chargé.
