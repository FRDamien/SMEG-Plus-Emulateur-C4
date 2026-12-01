#!/usr/bin/env bash
cd ~/smeg/repo
python3 emulation/populate_flash.py --input artifacts/phase3/nand-format.raw \
  --output artifacts/phase3/nand-complete.raw --work artifacts/phase3/populate 2>&1 | tail -30
cp artifacts/phase3/nand-complete.raw artifacts/phase3/nand-complete.pristine.raw
ls -l artifacts/phase3/*.raw
