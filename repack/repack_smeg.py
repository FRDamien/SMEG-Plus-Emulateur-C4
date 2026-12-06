#!/usr/bin/env py
# -*- coding: utf-8 -*-
"""Reconstruit un paquet SMEG+ flashable (variante NAV) après un patch de l'application.

    py repack_smeg.py stock  out\SMEG_PLUS_UPG_stock.zip
    py repack_smeg.py ..\emu\patches\bt_latence_moderee.json  out\SMEG_PLUS_UPG_btmod.zip

Principe (le plus conservateur possible) :
  - on part du binaire inflaté du flux 1 (f_BigQuick.bin.dec), on applique les octets du patch ;
  - on recompresse le flux 1 en zlib ; le flux 2 (module Internet, base 0x04c00000) est GARDÉ
    octet pour octet, sauf si un patch vise une adresse >= 0x04c00000 : il est alors patché dans
    f_BigQuick_2.bin.dec et recompressé (mot d'en-tête 13 = taille comprimée + 3, comme le mot 5
    du flux 1 ; mot 14 = somme des mots 9..13) ;
  - on met à jour uniquement les champs d'en-tête qui décrivent les flux (taille comprimée, offset
    du flux 2) ; les autres mots d'en-tête restent identiques à l'origine ;
  - on recalcule toute la cascade de CRC externe : f_BigQuick.bin.inf, smeg.inf (BIGQUICK_CRC32),
    NAV_ctrl.bin (3 enreg. + trailer), ctrl.bin racine (enreg. NAV_ctrl.bin + trailer) ;
  - le zip de sortie est construit à partir de la LISTE EXACTE du zip d'origine, en ne remplaçant
    que les 5 fichiers modifiés (aucun fichier d'analyse n'est inclus).

Auto-vérifications (sinon abandon) : round-trip zlib des 2 flux, octets patchés présents,
flux 2 inchangé, et re-parsing complet de la cascade de CRC sur le résultat.

⚠ Flasher un paquet reconstruit comporte un risque matériel. Voir le README.
"""
import io
import os
import re
import struct
import sys
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r'C:\SMEG\SMEG_PLUS_UPG'
ORIG_ZIP = r'C:\SMEG\SMEG_PLUS_UPG.zip'
PREFIX = 'SMEG_PLUS_UPG/'
APP_BASE = 0x01000000
APP2_BASE = 0x04c00000          # module Internet (flux 2), f_BigQuick_2.bin.dec
BASE = ROOT
sys.path.insert(0, os.path.join(HERE, '..', 'emu'))

s32 = lambda v: v - (1 << 32) if v >= (1 << 31) else v
u32 = lambda v: v & 0xffffffff


def ctrl_crc16(data):  # type 3 des ctrl.bin (non utilisé ici mais fourni pour cohérence)
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xD415 if crc & 1 else crc >> 1
    return crc


# ----------------------------------------------------------------- patchs
def load_patch_bytes(spec_path):
    """Renvoie [(file_offset, orig_bytes, new_bytes)] à partir d'un JSON patchlab, ou [] pour stock."""
    if spec_path == 'stock':
        return []
    import patchlab
    fw = patchlab.Firmware()
    _spec, items = patchlab.load_patch(spec_path, fw)
    out = []
    for it in items:
        out.append((it['addr'], it['orig'], it['new']))
    return out


def apply_patches(img, base, patches, tag):
    for addr, orig, new in patches:
        off = addr - base
        if off < 0 or off + len(new) > len(img):
            raise SystemExit('ABANDON : 0x%x hors du %s' % (addr, tag))
        if orig is not None and bytes(img[off:off + len(orig)]) != orig:
            raise SystemExit("ABANDON : octets d'origine inattendus à 0x%x (attendu %s, trouvé %s)"
                             % (addr, orig.hex(), bytes(img[off:off + len(orig)]).hex()))
        img[off:off + len(new)] = new


# ----------------------------------------------------------------- f_BigQuick
def rebuild_bigquick(patches):
    raw = open(os.path.join(BASE, 'NAV/AppBin/f_BigQuick.bin'), 'rb').read()
    s1 = bytearray(open(os.path.join(BASE, 'NAV/AppBin/f_BigQuick.bin.dec'), 'rb').read())
    hdr = bytearray(raw[:0x800])
    e1_blk = struct.unpack_from('>I', raw, 0x20)[0]
    orig_off1 = (e1_blk + 1) * 2048
    comp2 = raw[orig_off1 + 1:]                      # flux 2 compressé, octet pour octet
    s2 = zlib.decompress(comp2)                      # pour vérifier qu'il est intact ensuite

    p1 = [p for p in patches if p[0] < APP2_BASE]
    p2 = [p for p in patches if p[0] >= APP2_BASE]
    apply_patches(s1, APP_BASE, p1, 'flux 1')
    if p2:
        s2_ref = open(os.path.join(BASE, 'NAV/AppBin/f_BigQuick_2.bin.dec'), 'rb').read()
        if s2_ref != s2:
            raise SystemExit('ABANDON : f_BigQuick_2.bin.dec ne correspond pas au flux 2 du paquet')
        s2 = bytearray(s2)
        apply_patches(s2, APP2_BASE, p2, 'flux 2')
        s2 = bytes(s2)
        # 2 octets de fin après le zlib (rôle inconnu, comptés dans le mot 13 ; le flux 1 vit avec 0)
        comp2 = zlib.compress(s2, 9) + bytes(2)
        print('   flux 2 patché (%d patchs), recompressé : %d octets' % (len(p2), len(comp2) - 2))

    comp1 = zlib.compress(bytes(s1), 9)
    new_off1 = ((0x801 + len(comp1) + 2047) // 2048) * 2048
    # en-tête : seuls les champs décrivant les flux changent
    struct.pack_into('>I', hdr, 0x14, u32(len(comp1) + 3))     # e0[5] = taille comprimée flux 1
    struct.pack_into('>I', hdr, 0x20, u32(new_off1 // 2048 - 1))  # e1[0] = bloc du flux 2
    if p2:
        struct.pack_into('>I', hdr, 0x34, u32(len(comp2) - 2 + 3))  # e1[5] (mot 13) = taille comprimée flux 2
    # Sommes de contrôle de l'en-tête vérifiées par SSM_Boot (ssm_boot.out load_MetaHeader @000235b4) :
    #   meta_base      : mot 6  (0x18) = somme des mots 1..5  (taille décompressée, text, data, bss, taille comprimée)
    #   meta_postponed : mot 14 (0x38) = somme des mots 9..13 ; mots 7 et 15 = 0xdeadbeef.
    # Oublier de recalculer le mot 6 -> « Error of checksum for meta_base », l'application ne démarre plus
    # et SSM_Boot redemande une mise à jour (constaté dans l'émulateur le 2026-12-02).
    w = list(struct.unpack_from('>16I', hdr, 0))
    w[6] = sum(w[1:6]) & 0xffffffff
    w[14] = sum(w[9:14]) & 0xffffffff
    struct.pack_into('>16I', hdr, 0, *w)
    out = bytearray(hdr)
    out.append(0x08)
    out += comp1
    out += b'\x00' * (new_off1 - len(out))
    out.append(0x08)
    out += comp2

    # --- auto-vérif round-trip ---
    z = zlib.decompressobj(); r1 = z.decompress(bytes(out[0x801:]))
    if r1 != bytes(s1):
        raise SystemExit('ABANDON : le flux 1 reconstruit ne redonne pas l\'image patchée')
    z = zlib.decompressobj(); r2 = z.decompress(bytes(out[new_off1 + 1:]))
    if r2 != s2:
        raise SystemExit('ABANDON : le flux 2 (Internet) a été altéré')
    check_meta_header(bytes(out))
    return bytes(out)


def check_meta_header(data):
    """Rejoue les contrôles de SSM_Boot (load_MetaHeader) sur l'en-tête d'un f_BigQuick.bin."""
    w = struct.unpack_from('>16I', data, 0)
    ok = (w[0] == 0x10004 and w[7] == 0xdeadbeef and w[15] == 0xdeadbeef
          and (sum(w[1:6]) & 0xffffffff) == w[6] and (sum(w[9:14]) & 0xffffffff) == w[14])
    if not ok:
        raise SystemExit('ABANDON : en-tête BigQuick refusé par SSM_Boot (sommes meta_base/meta_postponed)')
    print('   en-tête BigQuick : sommes meta_base 0x%08x / meta_postponed 0x%08x OK' % (w[6], w[14]))


# ----------------------------------------------------------------- cascade CRC
def parse_ctrl(data):
    n = struct.unpack_from('>I', data, 0x2c)[0]
    recs = []
    off = 0x30
    for _ in range(n):
        name = data[off:off + 256].split(b'\0')[0].decode('latin-1')
        ct, val = struct.unpack_from('>II', data, off + 256)
        recs.append([name, ct, val, off])
        off += 264
    return recs, off


def set_ctrl_crc(data, name, crc):
    data = bytearray(data)
    recs, body_end = parse_ctrl(data)
    hit = [r for r in recs if r[0] == name and r[1] == 2]
    if len(hit) != 1:
        raise SystemExit('ABANDON : enreg. type 2 introuvable/ambigu pour %s' % name)
    struct.pack_into('>I', data, hit[0][3] + 256 + 4, u32(crc))
    struct.pack_into('>I', data, body_end, zlib.crc32(data[:body_end]) & 0xffffffff)  # trailer
    return bytes(data)


def build(spec_path, out_zip):
    patches = load_patch_bytes(spec_path)
    print('== %s : %d patch(s)' % (os.path.basename(spec_path), len(patches)))

    bq = rebuild_bigquick(patches)
    bq_crc = zlib.crc32(bq) & 0xffffffff
    orig_crc = zlib.crc32(open(os.path.join(BASE, 'NAV/AppBin/f_BigQuick.bin'), 'rb').read()) & 0xffffffff
    print('   f_BigQuick.bin : %d o, CRC 0x%08x (origine 0x%08x)' % (len(bq), bq_crc, orig_crc))
    if not patches and bq_crc != orig_crc:
        print('   [info] stock : la recompression zlib diffère de l\'origine (normal), '
              'mais le flux inflaté est identique — voir auto-vérif OK.')

    bq_inf = ('CRC32: %d\r\n' % s32(bq_crc)).encode('latin-1')
    bq_inf_crc = zlib.crc32(bq_inf) & 0xffffffff

    smeg = open(os.path.join(BASE, 'NAV/smeg.inf'), 'rb').read()
    smeg = re.sub(rb'BIGQUICK_CRC32: -?\d+', ('BIGQUICK_CRC32: %d' % s32(bq_crc)).encode('latin-1'), smeg)
    smeg_crc = zlib.crc32(smeg) & 0xffffffff

    nav_ctrl = open(os.path.join(BASE, 'NAV_ctrl.bin'), 'rb').read()
    nav_ctrl = set_ctrl_crc(nav_ctrl, '/NAV/AppBin/f_BigQuick.bin', bq_crc)
    nav_ctrl = set_ctrl_crc(nav_ctrl, '/NAV/AppBin/f_BigQuick.bin.inf', bq_inf_crc)
    nav_ctrl = set_ctrl_crc(nav_ctrl, '/NAV/smeg.inf', smeg_crc)
    nav_ctrl_crc = zlib.crc32(nav_ctrl) & 0xffffffff

    root_ctrl = open(os.path.join(BASE, 'ctrl.bin'), 'rb').read()
    root_ctrl = set_ctrl_crc(root_ctrl, '/NAV_ctrl.bin', nav_ctrl_crc)

    mods = {
        PREFIX + 'NAV/AppBin/f_BigQuick.bin': bq,
        PREFIX + 'NAV/AppBin/f_BigQuick.bin.inf': bq_inf,
        PREFIX + 'NAV/smeg.inf': smeg,
        PREFIX + 'NAV_ctrl.bin': nav_ctrl,
        PREFIX + 'ctrl.bin': root_ctrl,
    }

    # --- re-vérification de toute la cascade sur les octets finaux ---
    def ctrl_val(data, name):
        recs, _ = parse_ctrl(data)
        return next(r[2] for r in recs if r[0] == name and r[1] == 2)
    assert ctrl_val(nav_ctrl, '/NAV/AppBin/f_BigQuick.bin') == bq_crc
    assert ctrl_val(nav_ctrl, '/NAV/smeg.inf') == smeg_crc
    assert ctrl_val(root_ctrl, '/NAV_ctrl.bin') == nav_ctrl_crc
    for d in (nav_ctrl, root_ctrl):
        _r, be = parse_ctrl(d)
        assert struct.unpack_from('>I', d, be)[0] == zlib.crc32(d[:be]) & 0xffffffff, 'trailer KO'
    print('   cascade CRC recalculée et re-vérifiée : OK')

    # --- zip à partir de la liste EXACTE du zip d'origine ---
    os.makedirs(os.path.dirname(out_zip), exist_ok=True)
    zin = zipfile.ZipFile(ORIG_ZIP)
    with zipfile.ZipFile(out_zip, 'w', allowZip64=True) as zout:
        for info in zin.infolist():
            if info.filename in mods:
                data = mods[info.filename]
            else:
                data = zin.read(info.filename)
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zi.internal_attr = info.internal_attr
            zout.writestr(zi, data)
    zin.close()
    changed = {k.split(PREFIX)[1]: len(v) for k, v in mods.items()}
    print('   zip : %s (%d entrées, %d fichiers modifiés)' % (out_zip, len(zipfile.ZipFile(out_zip).namelist()), len(mods)))
    for k, v in changed.items():
        print('       modifié : %s (%d o)' % (k, v))
    return out_zip


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print(__doc__); sys.exit(1)
    build(sys.argv[1], sys.argv[2])
