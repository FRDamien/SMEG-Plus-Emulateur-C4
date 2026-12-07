#!/usr/bin/env bash
# Relance QEMU (direct_eem.sh), primaryns, Internet court (mirror), puis roule_stop.py.
R=$HOME/smeg/repo; Q=$R/artifacts/phase3/interactive.qmp; S=$R/artifacts/phase3/interactive.serial.sock
ev() { python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-key-variant 0 >/dev/null; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $Q frontpanel-event $(( ($1<<8)|$2 )) >/dev/null; }
bash /mnt/c/SMEG/emu/wsl/direct_eem.sh | tail -1
python3 -c "import time;time.sleep(60)"
python3 /mnt/c/SMEG/emu/wsl/vxsh.py $S 3 'ipcom_sysvar_set "ipdnsc.primaryns", "192.168.0.2", 1' | tr -cd '\11\12\15\40-\176' | grep value
ev 0x1b 1; ev 0x1b 2; python3 -c "import time;time.sleep(40)"
python3 /mnt/c/SMEG/emu/wsl/roule_stop.py
