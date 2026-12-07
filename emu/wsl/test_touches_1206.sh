#!/usr/bin/env bash
# Tests touches du paquet 06 : Internet COURT = mirror (MIRR posé), Internet LONG = Internet d'origine, comodo, non-régressions.
cd ~/smeg/repo; P=artifacts/phase3; Q=$P/interactive.qmp; O=/mnt/c/SMEG/logs/screens/${1:-t06}
ev(){ python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-event $(( ($1 << 8) | $2 )) >/dev/null; }
shot(){ sleep ${2:-25}; python3 emulation/ui_control.py --socket $Q --screenshot ${O}_$1.ppm >/dev/null 2>&1; echo "capture ${O}_$1"; }
flag(){ echo "drapeau MIRR : $(bash /mnt/c/SMEG/emu/wsl/lire_ram.sh 0x0377d700 | grep -o '0x[0-9a-f]\{8\}' | sed -n 1p) (4d495252 = posé)"; }
ev 0x15 1; ev 0x15 2; shot 0_audio
ev 0x1b 1; shot 1_internet_appui_seul 15
ev 0x1b 2; shot 2_internet_court_mirror 30; flag
ev 0x15 1; ev 0x15 2; shot 3_audio
ev 0x1b 1; sleep 1.5; ev 0x1b 4; shot 4_internet_long_origine 30
ev 0x15 1; ev 0x15 2; shot 5_sortie_audio
ev 0x30 1; ev 0x30 2; shot 6_comodo_court
ev 0x30 1; sleep 1.5; ev 0x30 3; shot 7_comodo_long_notice; flag
ev 0x17 1; ev 0x17 2; shot 8_reglages_court
ev 0x17 1; sleep 1.5; ev 0x17 4; shot 9_reglages_long
echo fin
