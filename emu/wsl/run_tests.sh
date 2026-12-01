#!/usr/bin/env bash
cd ~/smeg/repo
for t in "python3 emulation/test_gles_metadata.py" "python3 emulation/test_diu_scanout.py" "python3 emulation/test_ehci_fsl_speed.py" "bash emulation/test_soft_gles.sh" "python3 emulation/test_gpio_board.py"; do
  echo "=== $t"; $t > /tmp/t.log 2>&1; echo "rc=$?"; tail -5 /tmp/t.log
done
