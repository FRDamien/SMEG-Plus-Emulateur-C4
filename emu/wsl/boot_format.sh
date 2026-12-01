#!/usr/bin/env bash
# Premier boot : VxWorks formate la NAND virtuelle (copie de travail).
cd ~/smeg/repo
P=artifacts/phase3
[ -f $P/nand-format.pristine.raw ] || cp $P/nand-format.raw $P/nand-format.pristine.raw
rm -f $P/boot1.serial.log $P/boot1.monitor
SMEG_NAND=$P/nand-format.raw SMEG_DISPLAY=none SMEG_SERIAL=file:$P/boot1.serial.log \
  timeout 1800 bash emulation/launch.sh -monitor unix:$P/boot1.monitor,server=on,wait=off \
  > $P/boot1.stdout.log 2>&1
echo "qemu exit=$?"
