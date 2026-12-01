#!/usr/bin/env bash
# keyscan.sh k1 k2 ... : pour chaque code, appui court (1 puis 2), capture, puis retour (code 0x3e? non) -> on revient via une touche connue.
cd ~/smeg/repo; Q=artifacts/phase3/interactive.qmp
for k in "$@"; do
  if [ -n "${RESET:-}" ]; then python3 emulation/ui_control.py --socket $Q --key $RESET 1 >/dev/null; sleep 0.2; python3 emulation/ui_control.py --socket $Q --key $RESET 2 >/dev/null; sleep ${RESET_WAIT:-15}; fi
  python3 emulation/ui_control.py --socket $Q --key $k 1 >/dev/null; sleep 0.2
  python3 emulation/ui_control.py --socket $Q --key $k 2 >/dev/null
  python3 emulation/ui_control.py --socket $Q --settle ${SETTLE:-25} --screenshot artifacts/phase3/key_$k.ppm >/dev/null
  cp artifacts/phase3/key_$k.ppm /mnt/c/SMEG/logs/screens/ && echo "ok $k"
done
