#!/usr/bin/env bash
# Vérifie qu'on QUITTE l'écran notice/mirror par les touches façade (sécurité avant de masquer la croix).
#   test_sortie_notice.sh <prefixe> [touche_sortie=0x15]
cd ~/smeg/repo; P=artifacts/phase3; Q=$P/interactive.qmp; O=/mnt/c/SMEG/logs/screens/${1:-ts}
ev(){ python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-event $(( ($1 << 8) | $2 )) >/dev/null; }
shot(){ sleep ${2:-8}; python3 emulation/ui_control.py --socket $Q --screenshot ${O}_$1.ppm >/dev/null 2>&1; python3 -c "from PIL import Image; Image.open('${O}_$1.ppm').save('${O}_$1.png')" 2>/dev/null; echo "capture ${O}_$1"; }
K=${2:-0x15}
ev 0x1b 1; sleep 1.5; ev 0x1b 4; shot 1_internet_long 30
ev $K 1; ev $K 2; shot 2_sortie_$K 30
ev 0x1b 1; sleep 1.5; ev 0x1b 4; shot 3_internet_long_bis 30
ev 0x17 1; ev 0x17 2; shot 4_sortie_reglages 30
