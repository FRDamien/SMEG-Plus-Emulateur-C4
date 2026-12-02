#!/usr/bin/env bash
# Livraison du paquet validé : dossier « Patch 2026-12-02 » + clé USB D: (dossier SMEG_PLUS_UPG à la racine), avec vérification.
#   bash livrer.sh <paquet.zip> <lisez-moi.txt>
set -euo pipefail
ZIP=$1; LM=$2; DEST="/c/SMEG/Patch 2026-12-02"; CLE=/d
cp "$ZIP" "$LM" "$DEST/"
[ -d "$CLE/SMEG_PLUS_UPG" ] && { echo "ABANDON : $CLE/SMEG_PLUS_UPG existe déjà"; exit 1; }
py -I - "$ZIP" "$CLE" <<'PY'
import sys, zipfile, zlib, os
z = zipfile.ZipFile(sys.argv[1]); out = sys.argv[2]
z.extractall(out)
n = ko = 0
for i in z.infolist():
    if i.is_dir(): continue
    p = os.path.join(out, i.filename)
    c = 0
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): c = zlib.crc32(b, c)
    n += 1; ko += (c != i.CRC or os.path.getsize(p) != i.file_size)
print('clé : %d fichiers relus, %d différence(s)' % (n, ko))
sys.exit(1 if ko else 0)
PY
cp "$LM" "$CLE/"
py -I /c/SMEG/repack/slim_c4.py --verifier "$ZIP" | tail -3
ls "$CLE"
