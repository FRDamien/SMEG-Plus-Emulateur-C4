#!/usr/bin/env bash
# Paquet C4 2026-12-19 (bandeau 100 % SMEG : fenêtre + flèches PNG dans le paquet, flocon, rouge = monter) :
# installation complète, partage du « Pi » VIDE (aucun fen_*.bin), démarrage SANS écriture en RAM, puis :
#   Internet court -> mirror + bandeau v2 ; clics ◀ ▶ (trames clim) ; comodo (sort du mirror, revient par Internet) ;
#   Audio ; Réglages -> Aide interactive.
W=/mnt/c/SMEG/emu/wsl; L=/mnt/c/SMEG/logs; S=$L/screens
Z=/mnt/c/SMEG/repack/out/SMEG_PLUS_UPG_C4_2026-12-19.zip
if [ "${SAUTE_INSTALL:-0}" != 1 ]; then
  bash $W/etape_finale.sh $Z > /tmp/upg_full_1219.log 2>&1
  cp /tmp/upg_full_1219.log $L/upg_1219.log
  grep -q "captures faites" /tmp/upg_full_1219.log || { echo "install 1219 en echec"; exit 1; }
  echo "$(date +%T) installation OK"
  cp ~/smeg/repo/artifacts/c4/nand-c4.raw ~/smeg/repo/artifacts/c4/nand-c4.1219.raw 2>/dev/null
fi
pgrep -f "python3 $W/[a]limente_nfs.py" | xargs -r kill
mkdir -p /tmp/nfs; rm -f /tmp/nfs/*; chmod 755 /tmp/nfs   # VIDE : le bandeau doit venir du paquet
echo "/tmp/nfs (ro,no_root_squash,insecure)" > /tmp/exports
pkill -x unfsd 2>/dev/null; sleep 1; /usr/local/sbin/unfsd -e /tmp/exports >/dev/null 2>&1 </dev/null
bash $W/essai_video.sh nu
python3 - > /tmp/attendu_1219.txt <<'PY'
import json
P = json.load(open('/mnt/c/SMEG/emu/patches/c4_complet_2026-12-19.json'))['patches']
for p in P:
    a = int(p['addr'], 16)
    if a in (0x0205852c, 0x020420dc, 0x01a63210, 0x02d6cfbc, 0x02889d88, 0x02d6e200, 0x02f47b50, 0x026a45c8, 0x02d6e280) or 'logo' in p.get('comment', ''):
        print('%08x %s' % (a, (p.get('new') or '')[:8]))
PY
while read a v; do echo "RAM $a : $(bash $W/lire_ram.sh 0x$a | grep -o '0x[0-9a-f]\{8\}' | sed -n 1p) attendu $v"; done < /tmp/attendu_1219.txt
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp
ev(){ python3 $W/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 $W/qmp_set.py $Q frontpanel-event $(( ($1 << 8) | $2 )) >/dev/null; }
shot(){ python3 emulation/ui_control.py --socket $Q --screenshot $S/$1.ppm >/dev/null 2>&1; python3 $W/ppm2png.py $S/$1.ppm; echo "$(date +%T) capture $1"; }
sleep 20
ev 0x15 1; ev 0x15 2; sleep 25; shot m0_audio
ev 0x1b 1; ev 0x1b 2; sleep 40; shot m1_internet
# clics AVANT toute visite de l'écran clim (objet F1 peut-être absent en émulateur), puis après
clics() {
  ( sleep 6; for xy in "44 420" "44 420" "204 420"; do python3 emulation/ui_control.py --socket $Q --click $xy >/dev/null 2>&1; sleep 7; done ) &
  bash $W/guette_bp.sh 30 024e5134 02652b10 | sort | uniq -c
  wait
}
echo "== clics ◀ ◀ ▶ (clim jamais ouverte ; ◀ = monter)"; clics
shot m2_apres_clics
ev 0x18 1; ev 0x18 2; sleep 40; shot m2b_clim_avant
ev 0x1b 1; ev 0x1b 2; sleep 50
echo "== clics ◀ ◀ ▶ (après visite de la clim)"; clics
ev 0x18 1; ev 0x18 2; sleep 40; shot m2c_clim_apres
ev 0x15 1; ev 0x15 2; sleep 30
ev 0x1b 1; ev 0x1b 2; sleep 50; shot m2d_internet
ev 0x30 1; ev 0x30 2; sleep 40; shot m3_comodo
ev 0x30 1; ev 0x30 2; sleep 40; shot m4_comodo
ev 0x15 1; ev 0x15 2; sleep 30; shot m5_audio
ev 0x30 1; ev 0x30 2; sleep 30; ev 0x30 1; ev 0x30 2; sleep 45; shot m6_comodo_internet
ev 0x15 1; ev 0x15 2; sleep 30; shot m7_audio
ev 0x17 1; ev 0x17 2; sleep 30; shot m8_reglages
python3 emulation/ui_control.py --socket $Q --click 620 157 >/dev/null; sleep 40; shot m9_aide
# Pi absent : plus de serveur NFS du tout, redémarrage, bandeau attendu quand même
pkill -x unfsd; sleep 1
setsid nohup bash $W/essai_video.sh nu > /tmp/boot_sans_pi.log 2>&1 < /dev/null &
sleep 5; for i in $(seq 1 120); do [ "$(wc -l < /tmp/boot_sans_pi.log)" -ge 2 ] && break; sleep 5; done
echo "$(date +%T) redémarrage sans Pi : $(tr '\n' ' ' < /tmp/boot_sans_pi.log)"; sleep 20
ev 0x15 1; ev 0x15 2; sleep 30
ev 0x1b 1; ev 0x1b 2; sleep 60; shot m10_sans_pi
ev 0x30 1; ev 0x30 2; sleep 40; shot m11_sans_pi_comodo
echo "$(date +%T) termine"
