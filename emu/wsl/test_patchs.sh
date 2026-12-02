#!/usr/bin/env bash
# Tests du système patché en cours d'exécution : octets en RAM (BT, easter egg, comodo) + touches façade avec captures.
#   test_patchs.sh <prefixe_captures>
cd ~/smeg/repo; P=artifacts/phase3; S=$P/interactive.serial.sock; Q=$P/interactive.qmp; O=/mnt/c/SMEG/logs/screens/${1:-tp}
vx(){ python3 /mnt/c/SMEG/emu/wsl/vxsh.py $S 10 "$1" 2>/dev/null | tr -cd '\11\12\15\40-\176'; }
echo "== RAM : BT 0x01826638 / 0x0182664c (attendu 392005dc / 380001f4)"; vx 'd 0x01826638,1,4'; vx 'd 0x0182664c,1,4'
echo "== RAM : easter egg 0x02f47b5c (attendu ff550050), texte 0x02497b50"; vx 'd 0x02f47b5c,1,4'; vx 'd 0x02497b50,6,4'
echo "== RAM : comodo 0x024f9fe8 (attendu 4800395d si patch comodo)"; vx 'd 0x024f9fe8,1,4'
ev(){ python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-event $(( ($1 << 8) | $2 )) >/dev/null; }
shot(){ sleep ${2:-6}; python3 emulation/ui_control.py --socket $Q --screenshot ${O}_$1.ppm >/dev/null 2>&1; python3 -c "from PIL import Image; Image.open('${O}_$1.ppm').save('${O}_$1.png')"; echo "capture ${O}_$1.png"; }

ev 0x16 1; ev 0x16 2; shot 0_nav 8
ev 0x1b 1; ev 0x1b 2; shot 1_internet_court 8
ev 0x16 1; ev 0x16 2; shot 2_retour_nav 8
ev 0x1b 1; sleep 1.5; ev 0x1b 4; shot 3_internet_long 8
shot 4_internet_long_plus10 10
ev 0x17 1; sleep 1.5; ev 0x17 4; shot 5_reglages_long 8
