#!/usr/bin/env bash
# Cycle complet d'essai du bandeau (QEMU, thème ELLIPTIC) :
# démarrage FRESH + crochet dès le chargement NAV -> IHM prête + état véhicule -> base du thème en RAM ->
# 06c + fenêtre 8/62 avec bandeau (sur place) -> Réglages -> Audio -> Internet (captures logs/screens/<prefixe>_*).
#   cycle_bandeau.sh <prefixe> [hook.json]
W=/mnt/c/SMEG/emu/wsl; S=/mnt/c/SMEG/emu/patches; R=~/smeg/repo; P=$R/artifacts/phase3
J=${2:-/mnt/c/SMEG/emu/bandeau/hook_ELLIPTIC.json}
bash $W/boot_crochet.sh $J
bash $W/wait_c4_ready.sh >/dev/null 2>&1
for i in $(seq 1 60); do grep -q 'etat vehicule envoye' $P/c4_late.log 2>/dev/null && break; sleep 5; done
cd $R
B=$(python3 $W/cherche_theme_ram.py 0130b050000001800000186c 2>&1 | grep -o '@ 0x[0-9a-f]*' | head -1 | cut -c3-)
echo "base thème $B"
python3 - "$B" <<'PY'
import json, sys
b = int(sys.argv[1], 16)
P = json.load(open('/mnt/c/SMEG/emu/patches/ram_bandeau_surplace.json')); P = P['patches'] if isinstance(P, dict) else P
for p in P: p['addr'] = '%08x' % (int(p['addr'], 16) - 0x0a1cac78 + b)
json.dump(P, open('/tmp/bandeau_boot.json', 'w'))
PY
echo "06c : $(python3 $W/ecrit_ram.py $S/ram_06c_attendus.json | grep -c OK)/28, bandeau : $(python3 $W/ecrit_ram.py /tmp/bandeau_boot.json | grep -c OK)/9"
Q=$P/interactive.qmp; O=/mnt/c/SMEG/logs/screens/$1
ev(){ python3 $W/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 $W/qmp_set.py $Q frontpanel-event $(( ($1 << 8) | $2 )) >/dev/null; }
shot(){ sleep $2; python3 emulation/ui_control.py --socket $Q --screenshot ${O}_$1.ppm >/dev/null 2>&1; echo "capture ${O}_$1.ppm"; }
ev 0x17 1; ev 0x17 2; shot 0_reglages 10
ev 0x15 1; ev 0x15 2; shot 1_audio 10
ev 0x1b 1; ev 0x1b 2; shot 2_internet 5
shot 3_internet_plus 8
