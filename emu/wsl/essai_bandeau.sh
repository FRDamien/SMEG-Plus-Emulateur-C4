#!/usr/bin/env bash
# Essai « vue web réduite » : capture Internet avant/après une écriture RAM du thème.
#   essai_bandeau.sh <prefixe> [patch.json] [orig]
cd ~/smeg/repo; P=artifacts/phase3; Q=$P/interactive.qmp; O=/mnt/c/SMEG/logs/screens/${1:-bd}
ev(){ python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-event $(( ($1 << 8) | $2 )) >/dev/null; }
shot(){ sleep ${2:-6}; python3 emulation/ui_control.py --socket $Q --screenshot ${O}_$1.ppm >/dev/null 2>&1; echo "capture ${O}_$1.ppm"; }
ev 0x15 1; ev 0x15 2; shot 0_audio 8          # quitter Internet (page Audio)
[ -n "$2" ] && python3 /mnt/c/SMEG/emu/wsl/ecrit_ram.py "$2" $3
ev 0x1b 1; ev 0x1b 2; shot 1_internet 12
shot 2_internet_plus 15
