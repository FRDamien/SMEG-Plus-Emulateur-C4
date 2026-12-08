#!/usr/bin/env bash
# Essai MJPEG sous QtWebKit 4.5.2 (SMEG émulé, déjà démarré par direct_eem.sh) avec mjpeg_essai.py sur 127.0.0.1:8080.
# Pour chaque variante (/tmp/mjpeg_mode) : Audio puis Internet court (le mirror recharge « / »), attente,
# puis 2 captures à 3 s d'écart : si le numéro / la couleur change, le flux s'affiche.
# Usage : essai_iframe.sh [variantes...]   (défaut : img iframe object top jpeg)
R=$HOME/smeg/repo; Q=$R/artifacts/phase3/interactive.qmp; S=$R/artifacts/phase3/interactive.serial.sock; D=/mnt/c/SMEG/logs/screens
ev() { python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-event $(( ($1<<8)|$2 )) >/dev/null; }
shot() { (cd $R && python3 emulation/ui_control.py --socket $Q --screenshot $D/$1.ppm >/dev/null 2>&1); python3 /mnt/c/SMEG/emu/wsl/ppm2png.py $D/$1.ppm >/dev/null; }
attendre() { python3 -c "import time;time.sleep($1)"; }
python3 /mnt/c/SMEG/emu/wsl/vxsh.py $S 3 'ipcom_sysvar_set "ipdnsc.primaryns", "192.168.0.2", 1' | tr -cd '\11\12\15\40-\176' | grep value
for m in ${@:-img iframe object top jpeg}; do
  echo $m > /tmp/mjpeg_mode
  echo "$(date +%T) === variante $m"
  ev 0x15 1; ev 0x15 2; attendre 8
  ev 0x1b 1; ev 0x1b 2; attendre 25
  shot mj_${m}_a; attendre 3; shot mj_${m}_b
  echo "$(date +%T) captures mj_${m}_a / mj_${m}_b"
done
