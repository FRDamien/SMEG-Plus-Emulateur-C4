#!/usr/bin/env bash
# Séance voiture : PC relié au Pi par Ethernet (Pi 192.168.50.1, DHCP .10-.20, sans passerelle ; Internet du PC
# par le téléphone en USB). Usage :  bash pi/voiture.sh            -> état de la liaison + du Pi
#                                    bash pi/voiture.sh 'commande'  -> commande sur le Pi
PI=${PI:-192.168.50.1}   # repli sans DHCP : PI=fe80::dea6:32ff:fee5:d30a%<n° interface Ethernet>
SSH=(ssh -i "$HOME/.ssh/id_ed25519_smegpi" -o BatchMode=yes -o ConnectTimeout=6
     -o HostKeyAlias=smegpi -o UserKnownHostsFile="$(dirname "$0")/known_hosts" -o StrictHostKeyChecking=accept-new root@$PI)
if [ $# -gt 0 ]; then exec "${SSH[@]}" "$@"; fi
echo "== adresse du PC sur le câble :"; ipconfig | tr -d '\r' | grep -E "192\.168\.50\." || echo "  (pas d'adresse 192.168.50.x : câble ? DHCP ?)"
echo "== ping Pi :"; ping -n 1 -w 1500 $PI | tr -d '\r' | grep -E "TTL|perdus" 
"${SSH[@]}" 'date; uptime; ip -o -4 addr | grep -E "eth0|usb0|wlan0" | sed "s/ *valid.*//"
  echo "== SMEG (cdc0 192.168.0.1) :"; ping -c1 -W2 192.168.0.1 >/dev/null && echo joignable || echo "NON joignable"
  echo "== tâches test :"; pgrep -fl "test_video.sh [e]crire|test_video.sh [b]oucle|test_nfs.s[h]|diag_voitur[e]" || echo aucune
  echo "== derniers journaux :"; tail -5 /media/mmcblk0p1/diag_auto.log; tail -4 /tmp/test_video.txt 2>/dev/null'
