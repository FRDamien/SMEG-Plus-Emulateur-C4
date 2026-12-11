#!/usr/bin/env bash
# Essai « voie GPU A » en émulateur (ELLIPTIC) : crochet (avec emplacement libre) + fenêtre 8/62 avec widget
# vidéo 7900 (emu/patches/ram_bandeau_video.json) + carte réseau USB (192.168.0.2 = WSL, partage NFS).
#   essai_video.sh demarrer      redémarre, écrit crochet + 06c + fenêtre, branche l'EEM
#   essai_video.sh ouvrir <pfx>  ouvre le mirror (touche Internet) et capture logs/screens/<pfx>.ppm
#   essai_video.sh fermer        revient au menu (touche Réglages)
W=/mnt/c/SMEG/emu/wsl; S=/mnt/c/SMEG/emu/patches; R=~/smeg/repo; P=$R/artifacts/phase3
Q=$P/interactive.qmp
ev(){ python3 $W/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 $W/qmp_set.py $Q frontpanel-event $(( ($1 << 8) | $2 )) >/dev/null; }
case "$1" in
demarrer)
  USB=1 bash $W/boot_crochet.sh ${HOOK:-/mnt/c/SMEG/emu/bandeau/hook_ELLIPTIC.json}
  bash $W/wait_c4_ready.sh >/dev/null 2>&1
  for i in $(seq 1 60); do grep -q 'etat vehicule envoye' $P/c4_late.log 2>/dev/null && break; sleep 5; done
  cd $R
  B=$(python3 $W/cherche_theme_ram.py 0130b050000001800000186c 2>&1 | grep -o '@ 0x[0-9a-f]*' | head -1 | cut -c3-)
  echo "base thème $B"
  python3 - "$B" <<'PY'
import json, sys
b = int(sys.argv[1], 16)
P = json.load(open('/mnt/c/SMEG/emu/patches/ram_bandeau_video.json'))
for p in P: p['addr'] = '%08x' % (int(p['addr'], 16) - 0x0a1cac78 + b)
json.dump(P, open('/tmp/video_boot.json', 'w'))
PY
  echo "06c : $(python3 $W/ecrit_ram.py $S/ram_06c_attendus.json | grep -c OK)/28"
  # FENETRE=0 : pas de fenêtre écrite sur place (essai de la fenêtre installée par la tâche tSmegCp / le shell)
  [ "${FENETRE:-1}" = 1 ] && echo "fenêtre : $(python3 $W/ecrit_ram.py /tmp/video_boot.json | grep -c OK)/9"
  sleep 60
  HOSTFWD="tcp:127.0.0.1:2323-192.168.0.1:23" bash $W/brancher_eem.sh >/dev/null 2>&1; sleep 10; bash $W/brancher_eem.sh --etat 2>&1 | grep -c usb-eem
  ;;
nu)   # comme en voiture : démarrage SANS crochet ni fenêtre (seulement 06c = état du firmware de la voiture),
      # carte réseau avec telnet redirigé (127.0.0.1:2323 -> 192.168.0.1:23) pour lancer test_video.sh tel quel
  bash $W/stop_emu.sh >/dev/null 2>&1; rm -f $P/interactive.serial.log
  export SMEG_BENCH_HW_IDENTITY=5,9,4 SMEG_BENCH_MCU_RELEASE=05.e3.01 SMEG_BENCH_MCU_UPG_CONFIG=80300000000000000000000000000000
  export FRESH=0 KEEP_USB=1 SMEG_USB_HOTPLUG=1
  TEMP_EXT=14 setsid nohup bash $W/run_c4_usb.sh $HOME/smeg/usb/upg_full.raw >/dev/null 2>&1 < /dev/null &
  for i in $(seq 1 300); do grep -qa "DownloadAllSymbol(.*abs_symbols_nav" $P/interactive.serial.log 2>/dev/null && break; sleep 2; done
  bash $W/wait_c4_ready.sh >/dev/null 2>&1
  cd $R; echo "06c : $(python3 $W/ecrit_ram.py $S/ram_06c_attendus.json | grep -c OK)/28"
  sleep 60
  HOSTFWD="tcp:127.0.0.1:2323-192.168.0.1:23" bash $W/brancher_eem.sh >/dev/null 2>&1; sleep 15
  bash $W/brancher_eem.sh --etat 2>&1 | grep -c usb-eem
  ;;
ouvrir)
  ev 0x1b 1; ev 0x1b 2; sleep ${ATT:-12}
  cd $R; python3 emulation/ui_control.py --socket $Q --screenshot /mnt/c/SMEG/logs/screens/$2.ppm >/dev/null 2>&1; echo "capture $2"
  ;;
fermer)
  ev 0x17 1; ev 0x17 2; sleep 6
  ;;
esac
