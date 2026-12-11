#!/usr/bin/env python3
"""Joue le rôle du Pi pour la tâche native tSmegCp (build_hook.py --minuteur --copie) : écrit les images .raw
dans /tmp/nfs/f<n mod 8 en 8 chiffres hexa>.raw (anneau de 8 noms) PUIS le numéro n (4 octets gros-boutistes) dans
/tmp/nfs/n, chacun REMPLACÉ PAR RENOMMAGE (jamais lu à moitié ; validé en QEMU le 11/12 : ~5 i/s). Une image
n'est remplacée que 8 images plus tard.
  alimente_nfs.py <images/s> <durée s> img1.raw [img2.raw ...]"""
import os, struct, sys, time
D = '/tmp/nfs'
ips, duree, imgs = float(sys.argv[1]), float(sys.argv[2]), [open(f, 'rb').read() for f in sys.argv[3:]]
def ecrit(chemin, octets):          # fichier temporaire puis renommage (atomique, nouvel inode)
    open(chemin + '.tmp', 'wb').write(octets); os.rename(chemin + '.tmp', chemin)
n, t0 = 0, time.time()
while time.time() - t0 < duree:
    n += 1
    ecrit(os.path.join(D, 'f%08x.raw' % (n & 7)), imgs[n % len(imgs)])
    ecrit(os.path.join(D, 'n'), struct.pack('>I', n))
    time.sleep(max(0, t0 + n / ips - time.time()))
print('images écrites :', n)
