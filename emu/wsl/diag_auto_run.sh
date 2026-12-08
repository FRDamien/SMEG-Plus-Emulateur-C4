#!/bin/sh
# Superviseur autonome (lancé au démarrage par /etc/init.d/diag-auto).
# Au branchement du SMEG : 1) diagnostic « patchs » UNE FOIS (fin signalée par 3 BIPS de la voiture
#    via lPlayBeep + LED : 10 clignotements puis fixe),
# 2) surveillance continue du carrousel (horodatée) jusqu'au débranchement (LED : clignotement lent).
# Tout en LECTURE SEULE. À la maison (pas de SMEG) : boucle à vide.
SMEG=192.168.0.1
CARD=/media/mmcblk0p1
L=/sys/class/leds/ACT
led_trig() { [ -w "$L/trigger" ] && echo "$1" > "$L/trigger" 2>/dev/null; }
led() { [ -w "$L/brightness" ] && echo "$1" > "$L/brightness" 2>/dev/null; }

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

signal_fin() { beep_voiture; led_trig none; i=0; while [ $i -lt 10 ]; do led 1; sleep 0.15; led 0; sleep 0.15; i=$((i+1)); done; led 1; }

moniteur() {
  # une session telnet persistante ; le Pi horodate chaque ligne reçue. Change-detection faite hors-ligne.
  OUT="$CARD/diag_recul_$(date +%Y%m%d_%H%M%S 2>/dev/null || date +%s).txt"
  led_trig timer    # LED : clignotement régulier = surveillance
  (
    sleep 1
    while true; do
      printf 'd 0x036776e4,1,4\r\n'
      printf 'd *0x036776e4,40,4\r\n'
      sleep 3
    done
  ) | nc -w 7200 "$SMEG" 23 | tr -cd '\11\12\15\40-\176\n' | while IFS= read -r l; do
        printf '%s %s\n' "$(date +%T 2>/dev/null)" "$l"
      done >> "$OUT"
  sync
}

done=0
while true; do
  if ping -c1 -W2 "$SMEG" >/dev/null 2>&1; then
    if [ "$done" = 0 ]; then
      led_trig heartbeat
      sleep 20
      sh "$CARD/diag_voiture.sh" patchs >> "$CARD/diag_auto.log" 2>&1
      echo "$(date 2>/dev/null) patchs fait" >> "$CARD/diag_auto.log"; sync
      signal_fin
      done=1
      moniteur     # surveillance jusqu'à perte du SMEG (nc rend la main au reboot SMEG)
    fi
  else
    [ "$done" = 1 ] && led_trig mmc0
    done=0
  fi
  sleep 5
done
