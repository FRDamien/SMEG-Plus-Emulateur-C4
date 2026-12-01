#!/usr/bin/env bash
# shot.sh <nom> [args ui_control...] : action puis capture
cd ~/smeg/repo; N=$1; shift
Q=artifacts/phase3/interactive.qmp
[ $# -gt 0 ] && python3 emulation/ui_control.py --socket $Q "$@"
python3 emulation/ui_control.py --socket $Q --settle ${SETTLE:-4} --screenshot artifacts/phase3/$N.ppm >/dev/null && cp artifacts/phase3/$N.ppm /mnt/c/SMEG/logs/screens/ && echo ok $N
