#!/usr/bin/env bash
# Attend la fenêtre native « Mise à jour logiciel… Continuer ? » puis appuie sur « Oui » (318,405).
# Détection : pixel (240,200) gris clair sur l'écran radio, noir dans la fenêtre ; bouton Oui gris foncé (318,405).
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp
px() { python3 - "$1" <<'PY'
import sys
d=open(sys.argv[1],'rb').read(); parts=d.split(b'\n',3); w,h=map(int,parts[1].split()); px=parts[3]
def g(x,y): o=(y*w+x)*3; return sum(px[o:o+3])//3
print(g(240,200), g(318,405), g(165,300))
PY
}
for i in $(seq 1 ${1:-80}); do
  python3 emulation/ui_control.py --socket $Q --screenshot /tmp/c.ppm >/dev/null 2>&1 || { sleep 10; continue; }
  read a b c < <(px /tmp/c.ppm)
  if [ "$a" -lt 40 ] && [ "$b" -gt 25 ] && [ "$b" -lt 90 ] && [ "$c" -gt 60 ]; then
    cp /tmp/c.ppm /mnt/c/SMEG/logs/screens/upg_confirm.ppm
    python3 emulation/ui_control.py --socket $Q --click 318 405 >/dev/null && echo "Oui appuye ($a $b $c)"
    sleep 10; python3 emulation/ui_control.py --socket $Q --screenshot /mnt/c/SMEG/logs/screens/upg_after_oui.ppm >/dev/null
    exit 0
  fi
  sleep 10
done
echo "fenetre non vue"; exit 1
