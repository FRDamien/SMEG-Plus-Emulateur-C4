#!/bin/sh
# Test NFS (voie « GPU » A, docs/AUDIT_AFFICHAGE_GPU.md) : le SMEG lit-il assez vite des fichiers image sur le Pi ?
# Lancé UNE fois par branchement par le superviseur si /media/mmcblk0p1/test_nfs/ACTIF existe.
# Côté SMEG : nfsMount + lectures en mémoire (open/read/close) chronométrées par tickGet, puis nfsUnmount.
# Validé en émulateur le 08/12 (unfs3 compilé dans WSL) : nfsMount numérique OK, lectures complètes 64/256/750 Ko.
# Rien n'est écrit sur le SMEG ; le montage est en RAM (perdu au redémarrage).
CARD=/media/mmcblk0p1; SMEG=192.168.0.1; D=/tmp/nfs
OUT=/tmp/test_nfs_$(date +%Y%m%d_%H%M%S 2>/dev/null || date +%s).txt
mkdir -p $D
for k in 64 256 750; do [ -f $D/f$k.bin ] || dd if=/dev/urandom of=$D/f$k.bin bs=1024 count=$k 2>/dev/null; done
chmod 644 $D/*.bin; chmod 755 $D
echo "$D (ro,no_root_squash,insecure)" > /tmp/exports
pgrep -x rpcbind >/dev/null || rpcbind
pkill -x unfsd 2>/dev/null; sleep 1
unfsd -e /tmp/exports 2>>$OUT; sleep 3
{ echo "== Pi : $(date '+%F %T' 2>/dev/null)"; rpcinfo -p 2>&1 | grep -E " 10000[35] "; } >> $OUT
tx() { awk '/usb0:/{print $10}' /proc/net/dev; }
TX0=$(tx); T0=$(cut -d' ' -f1 /proc/uptime)
(
  sleep 1
  printf 'sysClkRateGet()\r\n'
  printf 'nfsMount("192.168.0.2","/tmp/nfs","/pi")\r\n'; sleep 4
  printf 'nfsDevShow\r\n'; sleep 1
  printf 'tb=malloc(800000)\r\n'; sleep 1
  # référence : coût du shell seul (t0 puis tickGet()-t0 sans lecture), à soustraire
  n=0; while [ $n -lt 3 ]; do printf 't0=tickGet()\r\n'; printf 'tickGet()-t0\r\n'; sleep 1; n=$((n+1)); done
  for k in 64 256 750; do
    n=0
    while [ $n -lt 4 ]; do
      printf 't0=tickGet()\r\n'
      printf 'fd=open("/pi/f%s.bin",0,0)\r\n' $k
      printf 'read(fd,tb,800000)\r\n'
      printf 'close(fd)\r\n'
      printf 'tickGet()-t0\r\n'
      sleep 3; n=$((n+1))
    done
  done
  printf 'nfsUnmount("/pi")\r\n'; sleep 2
  printf 'free(tb)\r\n'; sleep 2
) | nc -w 30 "$SMEG" 23 | tr -cd '\11\12\15\40-\176' >> $OUT
T1=$(cut -d' ' -f1 /proc/uptime)
echo "== Pi : usb0 octets émis $(( $(tx) - TX0 )) en $(awk -v a=$T0 -v b=$T1 'BEGIN{print b-a}') s" >> $OUT
pkill -x unfsd 2>/dev/null
mount -o remount,rw $CARD 2>/dev/null; cp $OUT $CARD/test_nfs/; sync; mount -o remount,ro $CARD 2>/dev/null
