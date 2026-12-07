#!/usr/bin/env bash
# Écran noir du mirror après Multicity ? Relance QEMU (direct_eem.sh), remet primaryns, puis :
# Internet court -> capture ; Internet long (Multicity) -> capture ; Audio ; Internet court -> capture.
R=$HOME/smeg/repo; Q=$R/artifacts/phase3/interactive.qmp; S=$R/artifacts/phase3/interactive.serial.sock; D=/mnt/c/SMEG/logs/screens
ev() { python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-event $(( ($1<<8)|$2 )) >/dev/null; }
shot() { (cd $R && python3 emulation/ui_control.py --socket $Q --screenshot $D/$1.ppm >/dev/null 2>&1); python3 /mnt/c/SMEG/emu/wsl/ppm2png.py $D/$1.ppm; echo "$(date +%T) capture $1 connexions=$(grep -c connexion /tmp/relais.log)"; }
bash /mnt/c/SMEG/emu/wsl/direct_eem.sh | tail -1
python3 -c "import time;time.sleep(60)"
python3 /mnt/c/SMEG/emu/wsl/vxsh.py $S 3 'ipcom_sysvar_set "ipdnsc.primaryns", "192.168.0.2", 1' | tr -cd '\11\12\15\40-\176' | grep value
ev 0x1b 1; ev 0x1b 2; python3 -c "import time;time.sleep(45)"; shot noir_1_court
ev 0x1b 1; python3 -c "import time;time.sleep(1.5)"; ev 0x1b 4; python3 -c "import time;time.sleep(40)"; shot noir_2_multicity
ev 0x15 1; ev 0x15 2; python3 -c "import time;time.sleep(15)"
ev 0x1b 1; ev 0x1b 2; python3 -c "import time;time.sleep(45)"; shot noir_3_court_apres_multicity
echo fin
