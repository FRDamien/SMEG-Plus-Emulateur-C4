#!/usr/bin/env bash
# Test du patch « faux mirror » sur le système en cours : octets RAM, appui long Internet, drapeau, journal, captures.
#   test_mirror.sh <prefixe_captures>
cd ~/smeg/repo; P=artifacts/phase3; S=$P/interactive.serial.sock; Q=$P/interactive.qmp; O=/mnt/c/SMEG/logs/screens/${1:-tm}
vx(){ python3 /mnt/c/SMEG/emu/wsl/vxsh.py $S 10 "$1" 2>/dev/null | tr -cd '\11\12\15\40-\176'; }
ev(){ python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-event $(( ($1 << 8) | $2 )) >/dev/null; }
shot(){ sleep ${2:-6}; python3 emulation/ui_control.py --socket $Q --screenshot ${O}_$1.ppm >/dev/null 2>&1; python3 -c "from PIL import Image; Image.open('${O}_$1.ppm').save('${O}_$1.png')" 2>/dev/null; echo "capture ${O}_$1.ppm"; }
echo "== RAM : BT (392005dc / 380001f4)"; vx 'd 0x01826638,1,4'; vx 'd 0x0182664c,1,4'
echo "== RAM : KIM 0x02f47b5c (ff550050), CreateLoadURL 0x026f3cf4 (48196268), Aide 0x0249c48c (3d200289)"; vx 'd 0x02f47b5c,1,4'; vx 'd 0x026f3cf4,1,4'; vx 'd 0x0249c48c,2,4'
echo "== RAM : URL 0x028899e4"; vx 'd 0x028899e4,12,4'
echo "== RAM : comodo 0x024f9fe8 (4800395d)"; vx 'd 0x024f9fe8,1,4'
echo "== drapeau 0x0377d700 avant"; vx 'd 0x0377d700,1,4'
L0=$(wc -c < $P/interactive.serial.log)
ev 0x16 1; ev 0x16 2; shot 0_nav 8
ev 0x1b 1; sleep 1.5; ev 0x1b 4; shot 1_internet_long 10
shot 2_internet_long_plus20 20
echo "== drapeau 0x0377d700 après (4d495252 = MIRR)"; vx 'd 0x0377d700,1,4'
echo "== journal série depuis l'appui long (INET/URL/qrc/google/HELP)"
tail -c +$L0 $P/interactive.serial.log | tr -cd '\11\12\15\40-\176' | grep -iE "INET|URL|qrc|google|HELP|notice|exception|crash" | head -40
ev 0x16 1; ev 0x16 2; shot 3_retour_nav 8
ev 0x1b 1; ev 0x1b 2; shot 4_internet_court 8
ev 0x17 1; sleep 1.5; ev 0x17 4; shot 5_reglages_long 8
echo "== fin test_mirror"
