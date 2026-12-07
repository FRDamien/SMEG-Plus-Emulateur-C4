#!/usr/bin/env bash
# Audio puis Internet court : le SMEG émulé recharge la page du mirror ; capture au bout de $1 s (défaut 30).
R=$HOME/smeg/repo; Q=$R/artifacts/phase3/interactive.qmp; D=/mnt/c/SMEG/logs/screens
ev() { python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-event $(( ($1<<8)|$2 )) >/dev/null; }
ev 0x15 1; ev 0x15 2; python3 -c "import time;time.sleep(8)"
ev 0x1b 1; ev 0x1b 2; python3 -c "import time;time.sleep(${1:-30})"
(cd $R && python3 emulation/ui_control.py --socket $Q --screenshot $D/${2:-pipe}.ppm >/dev/null 2>&1); python3 /mnt/c/SMEG/emu/wsl/ppm2png.py $D/${2:-pipe}.ppm; echo capture ${2:-pipe}
