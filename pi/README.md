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
