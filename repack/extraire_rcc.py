#!/usr/bin/env py
"""Extrait un fichier de ressources Qt (.rcc, « qres » v1/v2) : extraire_rcc.py fichier.rcc dossier_sortie"""
import os, struct, sys, zlib

def extraire(path, out):
    d = open(path, 'rb').read()
    assert d[:4] == b'qres', 'pas un fichier qres'
    ver, tree, data, names = struct.unpack_from('>IIII', d, 4)
    node = 22 if ver >= 2 else 14
    def nom(off):
        n, = struct.unpack_from('>H', d, names + off)
        return d[names + off + 6: names + off + 6 + 2 * n].decode('utf-16-be')
    n_fichiers = 0
    def parcourir(i, chemin):
        nonlocal n_fichiers
        base = tree + i * node
        name_off, flags = struct.unpack_from('>IH', d, base)
        nm = nom(name_off) if i else ''
        p = os.path.join(chemin, nm)
        if flags & 2:  # dossier
            cnt, first = struct.unpack_from('>II', d, base + 6)
            for k in range(cnt):
                parcourir(first + k, p)
        else:
            _c, _l, doff = struct.unpack_from('>HHI', d, base + 6)
            size, = struct.unpack_from('>I', d, data + doff)
            blob = d[data + doff + 4: data + doff + 4 + size]
            if flags & 1:
                blob = zlib.decompress(blob[4:])
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'wb').write(blob)
            n_fichiers += 1
    parcourir(0, out)
    return n_fichiers

if __name__ == '__main__':
    print(extraire(sys.argv[1], sys.argv[2]), 'fichiers extraits dans', sys.argv[2])
