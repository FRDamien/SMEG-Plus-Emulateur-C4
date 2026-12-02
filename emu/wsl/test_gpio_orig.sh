#!/usr/bin/env bash
cd ~/smeg/repo; T=$(mktemp -d)
git show HEAD:emulation/mpc5121e_smeg.c > $T/mpc5121e_smeg.c; cp emulation/test_gpio_board.py $T/
python3 $T/test_gpio_board.py 2>&1 | grep -a "Assertion\|passed"; rm -rf $T
