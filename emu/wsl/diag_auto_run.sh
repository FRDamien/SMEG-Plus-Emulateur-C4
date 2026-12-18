#!/bin/sh
# Superviseur autonome (lancé au démarrage par /etc/init.d/diag-auto).
# Au branchement du SMEG : surveillance continue du carrousel (horodatée) jusqu'au débranchement ;
# 3 BIPS de la voiture (lPlayBeep) dès que la surveillance a lu le SMEG une 1re fois.
# Contrôle des patchs seulement si /media/mmcblk0p1/faire_patchs existe.
# Tout en LECTURE SEULE. À la maison (pas de SMEG) : boucle à vide.
SMEG=192.168.0.1
CARD=/media/mmcblk0p1
L=/sys/class/leds/ACT
led_trig() { [ -w "$L/trigger" ] && echo "$1" > "$L/trigger" 2>/dev/null; }
led() { [ -w "$L/brightness" ] && echo "$1" > "$L/brightness" 2>/dev/null; }

# La carte est montée en LECTURE SEULE (Alpine diskless) : chaque écriture passe par
# remount rw -> écriture -> sync -> remount ro (protège la FAT si le contact coupe le courant).
# (Bug 08/12 14h : les redirections >> vers la carte échouaient -> diag patchs sauté, aucun relevé.)
carte_rw() { mount -o remount,rw "$CARD" 2>/dev/null; }
carte_ro() { sync; mount -o remount,ro "$CARD" 2>/dev/null; }
journal() { carte_rw; echo "$(date '+%F %T' 2>/dev/null) $*" >> "$CARD/diag_auto.log"; carte_ro; }

# Bip « contrôle des patchs terminé » joué PAR la voiture : appel direct de lPlayBeep(1)
# dans le shell VxWorks du SMEG. lPlayBeep n'est PAS dans la table de symboles du shell
# (seuls light+nav sont chargés), on l'appelle donc par son ADRESSE 0x010346f0 (symbole
# abs_symbols_base, firmware 5.43.A.R2). lPlayBeep(1) = bip standard « touche », bénin :
# il relaie vers le callback audio déjà enregistré (SYSTOOL_SetBeepFunc) et retourne -1 si
# aucun callback. Validé en émulateur (3 appels -> handle 0x2f99b8c, shell intact). 3 bips.
beep_voiture() {
  ( sleep 1; n=0; while [ $n -lt 3 ]; do printf '0x010346f0(1)\r\n'; sleep 0.7; n=$((n+1)); done ) \
    | nc -w 8 "$SMEG" 23 >/dev/null 2>&1
}


# ---- TEST DE DÉBIT (seulement si le fichier $CARD/test_debit/ACTIF existe) ----
# Le Pi joue lui-même le téléphone : faux serveur (test_debit/sert.sh) sur 8080 à la place du relais,
# primaryns du SMEG mis EN RAM à 192.168.0.2 (perdu au redémarrage du SMEG ; accord utilisateur 08/12),
# Wi-Fi du Pi LAISSÉ ALLUMÉ (débogage en direct ; la coupure du 08/12 15h a empêché tout accès).
TD=0; [ -f "$CARD/test_debit/ACTIF" ] && TD=1
NS='ipcom_sysvar_set "ipdnsc.primaryns", "192.168.0.2", 1'
test_debit_debut() {
  rc-service smeg-relais stop >/dev/null 2>&1
  pkill -f 'TCP-LISTEN:8080' 2>/dev/null
  cut -d' ' -f1 /proc/uptime > /tmp/td_t0; : > /tmp/td_log
  socat TCP-LISTEN:8080,fork,reuseaddr,backlog=32 EXEC:"sh $CARD/test_debit/sert.sh" >/dev/null 2>&1 &
  sleep 1
  journal "TEST DÉBIT : faux serveur sur 8080 (Wi-Fi laissé allumé pour le direct) ; écoute : $(netstat -ltn 2>/dev/null | grep -c ':8080 ')"
}
test_debit_fin() {
  pkill -f 'test_debit/sert.sh' 2>/dev/null
  rc-service smeg-relais start >/dev/null 2>&1
}

moniteur() {
  # UNE session telnet persistante : 1er échantillon, puis 3 BIPS dans la même session
  # (= « surveillance prête »), puis un échantillon toutes les 3 s. Le Pi horodate chaque ligne.
  NOM="diag_recul_$(date +%Y%m%d_%H%M%S 2>/dev/null || date +%s).txt"
  OUT="/tmp/$NOM"; : > "$OUT"
  journal "surveillance marche arrière -> $NOM"
  ( while sleep 10; do carte_rw; cp "$OUT" "$CARD/$NOM"; [ "$TD" = 1 ] && cp /tmp/td_log "$CARD/${NOM%.txt}_debit.txt"; carte_ro; done ) &
  COPIE=$!
  led_trig timer    # LED : clignotement régulier = surveillance
  (
    sleep 1
    if [ "$TD" = 1 ]; then
      printf 'd ipcom_sysvar_get("ipdnsc.primaryns",0,0),16,1\r\n'
      printf '%s\r\n' "$NS"
      printf 'd ipcom_sysvar_get("ipdnsc.primaryns",0,0),16,1\r\n'
    fi
    printf 'd 0x036776e4,1,4\r\n'
    printf 'd *0x036776e4,40,4\r\n'
    sleep 2
    n=0; while [ $n -lt 3 ]; do printf '0x010346f0(1)\r\n'; sleep 0.7; n=$((n+1)); done
    i=0
    while true; do
      sleep 3
      i=$((i+1))
      # test : remet primaryns toutes les 15 s (le Bluetooth du téléphone peut le réécrire) et le relit
      if [ "$TD" = 1 ] && [ $((i % 5)) = 0 ]; then
        printf '%s\r\n' "$NS"
        printf 'd ipcom_sysvar_get("ipdnsc.primaryns",0,0),16,1\r\n'
      fi
      printf 'd 0x036776e4,1,4\r\n'
      printf 'd *0x036776e4,40,4\r\n'
    done
  ) | nc -w 7200 "$SMEG" 23 | tr -cd '\11\12\15\40-\176' | while IFS= read -r l; do
        printf '%s %s\n' "$(date +%T 2>/dev/null)" "$l"
      done >> "$OUT"
  kill $COPIE 2>/dev/null
  carte_rw; cp "$OUT" "$CARD/$NOM"; [ "$TD" = 1 ] && cp /tmp/td_log "$CARD/${NOM%.txt}_debit.txt"; carte_ro
  NB=$(grep -c 'value' "$OUT")
  if [ "$NB" -eq 0 ]; then   # telnet pas prêt : on n'encombre pas la carte
    carte_rw; rm -f "$CARD/$NOM"; carte_ro; rm -f "$OUT"
    journal "telnet pas encore prêt, nouvel essai"
  else
    journal "surveillance terminée (SMEG perdu ou redémarré), $(wc -l < "$OUT") lignes, $NB réponses"
  fi
  [ "$NB" -gt 0 ]   # échec (telnet pas encore prêt) -> le superviseur réessaie
}

journal "démarrage du Pi (diag-auto)"
done=0
while true; do
  if ping -c1 -W2 "$SMEG" >/dev/null 2>&1; then
    if [ "$done" = 0 ]; then
      journal "SMEG joignable (ping 192.168.0.1 OK)"
      led_trig heartbeat
      # Contrôle des patchs : seulement si le fichier faire_patchs existe sur la carte (validé 28/28 le 08/12).
      if [ -f "$CARD/faire_patchs" ]; then
        res=$(sh "$CARD/diag_voiture.sh" patchs 2>&1); journal "patchs fait : $res"
      fi
      # Test NFS (voie GPU A) : une fois par démarrage du Pi si test_nfs/ACTIF existe (avant la surveillance)
      if [ -f "$CARD/test_nfs/ACTIF" ] && [ ! -f /tmp/nfs_fait ]; then
        touch /tmp/nfs_fait; journal "test NFS : début"
        sh "$CARD/test_nfs/test_nfs.sh" >/dev/null 2>&1; journal "test NFS : fini"
      fi
      # Essai d'affichage (voie GPU A) : SEULEMENT si test_video/ACTIF existe (écrit en RAM du SMEG : crochet +
      # fenêtre du mirror, vérifiés ; effacé au redémarrage du SMEG). Puis images alternées 10 min en tâche de fond.
      if [ -f "$CARD/test_video/ACTIF" ] && [ ! -f /tmp/video_fait ]; then
        touch /tmp/video_fait; TVN="$CARD/test_video/test_video_$(date +%Y%m%d_%H%M%S 2>/dev/null).txt"
        journal "test vidéo : écriture"
        OUT=/tmp/test_video.txt sh "$CARD/test_video/test_video.sh" ecrire >/dev/null 2>&1
        journal "test vidéo : $(grep -v '^    |' /tmp/test_video.txt | tail -1)"
        carte_rw; cp /tmp/test_video.txt "$TVN"; carte_ro
        ( OUT=/tmp/test_video.txt sh "$CARD/test_video/test_video.sh" boucle >/dev/null 2>&1
          carte_rw; cp /tmp/test_video.txt "$TVN"; carte_ro ) &
      fi
      [ "$TD" = 1 ] && test_debit_debut
      # EN VOITURE (18/12, partage USB du téléphone abandonné, trop lent) : le Pi rejoint en Wi-Fi le point d'accès
      # « 16AP » que SmegMirror allume sur le téléphone (wifi.txt : 16AP prioritaire). Wi-Fi laissé allumé ; s'il
      # n'est pas associé à 16AP, nouvelle recherche toutes les 30 s (le point d'accès peut s'allumer après le Pi).
      # Alimentation : prévoir le chargeur 3 A (sous-tensions vues quand le Wi-Fi cherche sur le seul USB du SMEG).
      [ -f /tmp/wifi_coupe ] && { rm -f /tmp/wifi_coupe; ip link set wlan0 up 2>/dev/null; rc-service wpa_supplicant start >/dev/null 2>&1; }
      if ! wpa_cli -i wlan0 status 2>/dev/null | grep -q '^ssid=16AP$'; then
        n16=$(( ${n16:-0} + 1 ))
        if [ $(( n16 % 6 )) = 1 ]; then wpa_cli -i wlan0 scan >/dev/null 2>&1; wpa_cli -i wlan0 reassociate >/dev/null 2>&1; fi
      elif [ "${n16:-0}" != 0 ]; then
        n16=0; journal "Wi-Fi : associé à 16AP ($(ip -4 addr show wlan0 | awk '/inet /{print $2; exit}'))"
      fi
      # FLUX VIDÉO (SMEG flashé avec le crochet --minuteur --copie) : si video/ACTIF existe, flux_video.sh (images
      # RAW du téléphone + fenêtre du mirror dans le partage NFS) lancé une fois par démarrage du Pi.
      if [ -f "$CARD/video/ACTIF" ] && ! pgrep -f "[f]lux_video.sh" >/dev/null; then
        sh "$CARD/video/flux_video.sh" >/dev/null 2>&1 &
        journal "flux vidéo lancé"
      fi
      if moniteur; then done=1; else sleep 5; fi   # bips envoyés dès la 1re lecture réussie
    fi
  else
    [ "$done" = 1 ] && { led_trig mmc0; journal "SMEG perdu"; [ "$TD" = 1 ] && test_debit_fin; }
    done=0
  fi
  sleep 5
done
