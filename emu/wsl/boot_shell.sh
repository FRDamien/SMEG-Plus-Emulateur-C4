#!/usr/bin/env bash
# Boot avec console série sur prise unix (journalisée) + moniteur. Usage: boot_shell.sh <nand> <tag> [args qemu...]
cd ~/smeg/repo; P=artifacts/phase3; N=$1; T=$2; shift 2
rm -f $P/$T.serial.log $P/$T.monitor $P/$T.serial.sock
SMEG_NAND=$N SMEG_DISPLAY=${SMEG_DISPLAY:-none} SMEG_SERIAL=chardev:s0 timeout ${SMEG_TIMEOUT:-3600} bash emulation/launch.sh \
  -chardev socket,id=s0,path=$P/$T.serial.sock,server=on,wait=off,logfile=$P/$T.serial.log \
  -monitor unix:$P/$T.monitor,server=on,wait=off "$@" > $P/$T.stdout.log 2>&1
echo "qemu exit=$?"
