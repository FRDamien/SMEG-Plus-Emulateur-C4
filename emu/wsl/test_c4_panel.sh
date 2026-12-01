#!/usr/bin/env bash
# Test sans clic de la façade C4 : utilise Qmp.key() de c4_panel.py pour chaque touche, capture après chaque appui.
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp
pgrep -af c4_panel.py | grep -v pgrep | cut -c1-120 || echo "panneau GTK non lancé"
cat artifacts/phase3/front-panel.log 2>/dev/null | tail -3
for k in ${KEYS:-Ventilation:0x18 Voiture:0x1a Audio:0x15 Navigation:0x16 Reglages:0x17 Internet:0x1b Telephone:0x14 Source:0x3e}; do
  n=${k%%:*}; c=${k##*:}
  r=$(python3 -c "import sys;sys.path.insert(0,'/mnt/c/SMEG/emu/wsl');import c4_panel as p;print(p.Qmp('$Q').key($c) or 'envoye')" 2>&1 | tail -1)
  sleep ${WAIT:-6}
  SETTLE=2 bash /mnt/c/SMEG/emu/wsl/shot.sh c4p_$n >/dev/null && echo "$n ($c): $r -> c4p_$n.ppm"
done
