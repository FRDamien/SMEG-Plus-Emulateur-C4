#!/usr/bin/env py
# -*- coding: utf-8 -*-
"""Paquet de mise à jour SMEG+ réduit à la Citroën C4 Picasso II (projet B78, version NAV, carte 512).

    py repack\\slim_c4.py --inventaire                      # classe chaque fichier : garder / retirer + raison
    py repack\\slim_c4.py SOURCE.zip SORTIE.zip               # construit le paquet réduit
    py repack\\slim_c4.py --verifier SORTIE.zip               # revérifie un paquet produit

SOURCE = paquet complet (l'original SMEG_PLUS_UPG.zip, ou une sortie de repack_smeg.py avec patch).

Principe : ne retirer que les GROS contenus destinés à d'autres véhicules ; aucun fichier de contenu
n'est modifié, seuls les fichiers de contrôle sont régénérés :
  1. recopie des fichiers utiles (table REGLES, chaque règle justifiée par la lecture de upgrade.out) ;
  2. *_ctrl.bin : entrées des fichiers retirés supprimées, CRC final recalculé ; ctrl.bin racine idem
     (il contient sa propre taille et le CRC des *_ctrl.bin) ;
  3. contract.dat (contrat chiffré RSA vérifié par l'appli à l'insertion de la clé) : enregistrements
     des fichiers retirés supprimés, nombre d'enregistrements (en-tête +44) mis à jour, contrôles
     recalculés sur les fichiers gardés (clé tirée du f_BigQuick du paquet, outil KRoperUK) ;
  4. revérification indépendante du zip produit (cascade ctrl + contrat déchiffré == fichiers).

Lecture de upgrade.out (decomp/UPGRADE/upgrade.c) qui fonde les règles :
  - UpgradeTask vérifie ctrl.bin, BSP_SMEG_PLUS_256_ctrl.bin, BSP_SMEG_PLUS_512_ctrl.bin,
    USERGUIDE_ctrl.bin, HARMONY_ctrl.bin SANS CONDITION, puis AUDIO_BT(_256)_ctrl.bin OU NAV_ctrl.bin
    selon le produit -> le bloc BSP 256 est gardé, AUDIO_BT* retiré ;
  - UpgradeHarmoniesIfNeeded efface TOUTES les zones de thèmes puis réécrit celles de
    <groupe>.bigharmony.ini (G7 pour la C4) ; UpgradeOneHarmony ignore sans erreur un dossier
    BigHarmony_N absent -> BigHarmony_1 (GRAPHIC) obligatoire, 2..5 retirables ;
  - ManageUserGuideDataForCrossUpgrade lit <type>.userguide.ini (type lu dans la façade : B78 ou G7)
    et ignore une source absente -> seule USERGUIDE/NAV/B78 est gardée.

⚠ Paquet jamais testé sur la voiture. À valider d'abord dans l'émulateur (clé USB virtuelle).
"""
import argparse
import os
import re
import struct
import sys
import zipfile
import zlib

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
KROPER = os.path.join(HERE, '..', 'audit', 'repos', 'smeg-plus-patches', 'tools')
ORIG_ZIP = os.path.join(HERE, '..', 'SMEG_PLUS_UPG.zip')
P = 'SMEG_PLUS_UPG/'

# (motif, garder?, raison) — premier motif qui correspond gagne. Chemins relatifs à SMEG_PLUS_UPG/.
REGLES = [
    (r'(HARMONY|USERGUIDE)/[^/]+\.ini(\.inf)?$', True,
     "listes thèmes/notices par véhicule (quelques Ko ; l'outil choisit celle du véhicule)"),
    (r'AUDIO_BT_256(/|_ctrl\.bin$)', False, "appli autoradio SANS navigation, carte 256 Mo"),
    (r'AUDIO_BT(/|_ctrl\.bin$)', False, "appli autoradio SANS navigation (la voiture a la NAV)"),
    (r'BSP/SMEG_PLUS_256/|BSP_SMEG_PLUS_256_ctrl\.bin$', True,
     "noyau carte 256 Mo : inutile à la voiture, mais son contrôle est vérifié sans condition"),
    (r'upgrade_256\.out', False, "outil de mise à jour des cartes 256 Mo"),
    (r'BSP/SMEG_PLUS_512/|BSP_SMEG_PLUS_512_ctrl\.bin$', True,
     "noyau VxWorks carte 512 Mo (celui de la NAV : BSP_CRC32 de NAV/smeg.inf)"),
    (r'NAV(/|_ctrl\.bin$)', True, "appli NAV de la voiture (programme, ressources, voix)"),
    (r'HARMONY/BigHarmony_1/', True,
     "thèmes Citroën GRAPHIC/ELLIPTIC/CUBIC (la voiture : GRAPHIC) — OBLIGATOIRE"),
    (r'HARMONY/BigHarmony_[23]/', False,
     "thèmes Peugeot (REDLINE/REFLEX/ESSENTIEL) et DS (SQUARE/WARMLIGHT/ESSENTIEL DS)"),
    (r'HARMONY/BigHarmony_[45]/', False, "thèmes autoradio sans navigation (prototypes A9)"),
    (r'HARMONY_ctrl\.bin$', True, "contrôle des thèmes (régénéré)"),
    (r'USERGUIDE/NAV/B78/', True, "notice embarquée NAV de la C4 Picasso (B78)"),
    (r'USERGUIDE/(NAV|AUDIO_BT)/', False, "notices d'autres véhicules (A9/E3/T9) ou sans navigation"),
    (r'USERGUIDE_ctrl\.bin$', True, "contrôle des notices (régénéré)"),
    (r'RENESAS/', True, "micrologiciel de la façade (commun)"),
    (r'(upgrade|upgrade_lib|UpgPlugin)\.out(\.inf)?$', True, "outil de mise à jour"),
    (r'(ctrl\.bin|contract\.dat|flasher\.(inf|crc)|media\.inf)$', True,
     "contrôles racine (ctrl.bin et contract.dat régénérés)"),
]


def classer(rel):
    for motif, garder, raison in REGLES:
        if re.match(motif, rel):
            return garder, raison
    raise SystemExit('fichier non classé : %s (ajouter une règle)' % rel)


# ------------------------------------------------------------------ ctrl.bin
# en-tête 0x30 (date, version, nb @0x2c) + n × 264 o (nom 256, type u32, valeur u32) + crc32(tout ce qui précède)
def ctrl_parse(d):
    n = struct.unpack('>I', d[0x2c:0x30])[0]
    if len(d) != 0x30 + n * 264 + 4 or struct.unpack('>I', d[-4:])[0] != zlib.crc32(d[:-4]):
        raise SystemExit('ctrl.bin incohérent')
    recs = []
    for i in range(n):
        r = d[0x30 + i * 264:0x30 + (i + 1) * 264]
        recs.append((r[:256].split(b'\0')[0].decode('latin1'), *struct.unpack('>II', r[256:])))
    return d[:0x2c], recs


def ctrl_build(head, recs):
    body = head + struct.pack('>I', len(recs))
    for nom, t, v in recs:
        body += nom.encode('latin1').ljust(256, b'\0') + struct.pack('>II', t, v)
    return body + struct.pack('>I', zlib.crc32(body))


# ------------------------------------------------------------------ contrat
def contrat(nav_app, raw):
    """Renvoie (pc, key, header, recs) du contrat déchiffré."""
    sys.path.insert(0, KROPER)
    import patch_contract as pc  # noqa: E402
    from appimage import inflate  # noqa: E402
    for key in pc.find_keys(inflate(nav_app)[1]):
        try:
            blocks = [pc.decrypt_block(raw[i:i + 256], key) for i in range(0, len(raw), 256)]
        except ValueError:
            continue
        if blocks[0].startswith(pc.HEADER_MSG) and pc.MAGIC in blocks[0]:
            return pc, key, blocks[0], blocks[1:]
    raise SystemExit('contrat non déchiffrable')


def rel_of(rec):
    return rec[:rec.index(b'\0')].decode().lstrip('/')[len('SMEG_PLUS_UPG/'):]


def ajuster_spot(rec, taille, log):
    """CheckType 3 (« spot ») : le contrat garde `length` octets lus à `offset` dans le fichier (champs à 64/68).
    Si le fichier a été réduit sous offset+length (ex. voix anglaises retirées : SD_DIR_TTS.bin 125 -> 57 Mo,
    offset d'origine 101 762 615), l'appli lit au-delà de la fin et refuse la clé (« RsaCheckDataBlock CheckType 3:
    failed of 'memcmp' », constaté dans l'émulateur le 2026-12-02). On replace alors la zone au milieu du fichier."""
    if rec[63] != 3:
        return rec
    length, offset = struct.unpack_from('>II', rec, 64)
    if offset + length <= taille:
        return rec
    nouv = max(0, (taille - length) // 2)
    log('  contrat : zone de contrôle de %s déplacée %d -> %d (fichier réduit à %d o)'
        % (rel_of(rec), offset, nouv, taille))
    out = bytearray(rec)
    struct.pack_into('>I', out, 68, nouv)
    return bytes(out)


def contract_rebuild(lire, gardes, log):
    pc, key, header, recs = contrat(lire('NAV/AppBin/f_BigQuick.bin'), lire('contract.dat'))
    lower = {k.lower(): k for k in gardes}   # FAT insensible à la casse (6 chemins diffèrent par la casse)
    out, retires, maj = [], 0, 0
    for rec in recs:
        k = lower.get(rel_of(rec).lower())
        if k is None:
            retires += 1
            continue
        data = lire(k)
        rec = ajuster_spot(rec, len(data), log)
        payload, _ = pc.check_of(rec, data)
        new = pc.rebuild_record(rec, payload)
        maj += new != rec
        out.append(new)
    header = bytearray(header)
    struct.pack_into('>I', header, 44, len(out))
    log('%-26s %3d -> %3d enregistrements (%d retirés, %d recalculés)'
        % ('contract.dat', len(recs), len(out), retires, maj))
    return pc.encrypt_block(bytes(header), key) + b''.join(pc.encrypt_block(r, key) for r in out)


# ------------------------------------------------------------------ voix (SD_DIR_TTS)
# Lu dans upgrade.out : SD_DIR_TTS.bin (tar GNU gzippé, 394 fichiers) est simplement décompressé sur la SD
# (/SD_DIR_TTS) après suppression des anciens dossiers (SD_DIR_desc.bin), puis SD_DIR_TTS.bin.inf est copié en
# /SYSTEM/Data_base/SD_DIR_TTS.bin.size ; aucun contrôle fichier par fichier. UpgPlugin ne lit que SIZE_4 du .inf.
# SD_DIR_TTS_ctrl.bin et SD_DIR_TTS.crc ne sont lus par aucun binaire (recherche de chaînes) : régénérés par
# cohérence (CRC16 de .crc : formule inconnue, valeur d'origine gardée). L'appli (C_BCM_LangDatabase::
# GetTTSModuleName) ne charge que les modules de la langue et des voix COURANTES.
def _tar_membres(raw):
    off = 0
    while off + 512 <= len(raw):
        h = raw[off:off + 512]
        if h == b'\0' * 512:
            return
        size = int(h[124:136].strip(b'\0 ') or b'0', 8)
        if h[156:157] not in (b'0', b'\0'):
            raise SystemExit('entrée tar inattendue (type %r) dans SD_DIR_TTS' % h[156:157])
        fin = off + 512 + (size + 511) // 512 * 512
        yield h[:100].split(b'\0')[0].decode(), size, raw[off:fin], raw[off + 512:off + 512 + size]
        off = fin


def reduire_tts(z, langues, log):
    import gzip
    s32 = lambda v: v - (1 << 32) if v >= (1 << 31) else v
    raw = gzip.decompress(z.read(P + 'NAV/SD_DIR_TTS.bin'))
    membres = list(_tar_membres(raw))
    contenu = {n: d for n, _, _, d in membres}
    dossiers, confs = set(), {'global.ttsconf'}
    for n, d in contenu.items():
        if not n.endswith('.ttsconf'):
            continue
        txt = d.decode('utf-8', 'replace')
        m = re.search(r'<voice [^>]*mothertongue="([^"]+)"[^>]*basename="([^"]+)"', txt)
        l = re.search(r'<language name="([^"]+)" basename="([^"]+)"', txt)
        if m and m.group(1) in langues:
            confs.add(n); dossiers.add(m.group(2))
        elif l and l.group(1) in langues:
            confs.add(n); dossiers.add(l.group(2))
    garde = [x for x in membres
             if (x[0].removesuffix('.inf') in confs) or
             (x[0].startswith('modules/') and x[0].split('/')[1] in dossiers)]
    tar = b''.join(x[2] for x in garde) + b'\0' * 1024
    tar += b'\0' * (-len(tar) % 10240)
    gz = gzip.compress(tar, compresslevel=9, mtime=0)
    tailles = [x[1] for x in garde]
    inf = 'CRC32: %d\r\nSIZE: %d\r\n' % (s32(zlib.crc32(gz)), sum(tailles))
    inf += ''.join('SIZE_%d: %d\r\n' % (k, sum(-(-t // (k * 1024)) * k * 1024 for t in tailles)) for k in (1, 2, 4, 8, 16, 32))
    orig_inf = z.read(P + 'NAV/SD_DIR_TTS.bin.inf')
    queue = orig_inf.split(b'SIZE_32:', 1)[1].split(b'\r\n', 1)[1]   # ce qui suit SIZE_32 (lignes vides…)
    inf = inf.encode() + queue
    head, recs = ctrl_parse(z.read(P + 'NAV/SD_DIR_TTS_ctrl.bin'))
    noms = {'/TTS/' + x[0] for x in garde}
    ctrl = ctrl_build(head, [r for r in recs if r[0] in noms])
    crc = re.sub(rb'NUMBERFILES:\d+', b'NUMBERFILES:%d' % len(garde), z.read(P + 'NAV/SD_DIR_TTS.crc'))
    log('voix %-21s %3d -> %3d fichiers, %.0f -> %.0f Mo (dossiers : %s)'
        % ('+'.join(langues), len(membres), len(garde), len(raw) / 1e6, len(tar) / 1e6, ', '.join(sorted(dossiers))))
    return {'NAV/SD_DIR_TTS.bin': gz, 'NAV/SD_DIR_TTS.bin.inf': inf,
            'NAV/SD_DIR_TTS_ctrl.bin': ctrl, 'NAV/SD_DIR_TTS.crc': crc}


def _tar_entete(modele, nom, taille):
    """En-tête tar 512 o pour un nouveau fichier, copié d'un membre voisin (mode, uid, date…) : nom, taille, somme."""
    h = bytearray(modele[:512])
    h[0:100] = nom.encode().ljust(100, b'\0')
    h[124:136] = b'%011o\0' % taille
    h[148:156] = b' ' * 8
    h[148:156] = b'%06o\0 ' % sum(h)
    return bytes(h)


def logos_radio(z, dossier, log, smeg=None):
    """Logos radio : on ne garde que la France, on ajoute/remplace les logos de `dossier` (Large/Medium/Small/FR_*.png
    + logos_recuperes.csv « PI;nom;fichier;… », PI multiples séparés par |) et on réécrit RadioLogo.sqlite
    (table PI_Logo_List : ID, CC, PI, Logo — l'autoradio associe le code PI RDS reçu au fichier).
    Tout est dans NAV/system.bin (tar gzip) : on régénère system.bin, system.bin.inf et system_ctrl.bin."""
    import csv, gzip, os, sqlite3, tempfile
    s32 = lambda v: v - (1 << 32) if v >= (1 << 31) else v
    raw = gzip.decompress(z.read(P + 'NAV/system.bin'))
    membres = list(_tar_membres(raw))
    LOGO, DB = 'Data_base/radio/logo/', 'Data_base/sqlite/RadioLogo.sqlite'
    # 1. table PI -> logo : lignes FR d'origine, puis les nouveaux logos (prioritaires)
    db_orig = next(d for n, _, _, d in membres if n == DB)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.sqlite'); tmp.write(db_orig); tmp.close()
    c = sqlite3.connect(tmp.name)
    table = {pi: logo for pi, logo in c.execute("SELECT PI, Logo FROM PI_Logo_List WHERE CC='FR'")}
    nouveaux = {}
    for row in csv.DictReader(open(os.path.join(dossier, 'logos_recuperes.csv'), encoding='utf-8'), delimiter=';'):
        f = row['fichier'].strip()
        for t in ('Large', 'Medium', 'Small'):
            nouveaux[t + '/' + f] = open(os.path.join(dossier, t, f), 'rb').read()
        for pi in row['PI'].split('|'):
            if pi.strip():
                table[pi.strip().upper()] = f
    c.execute('DELETE FROM PI_Logo_List')
    for i, (pi, logo) in enumerate(sorted(table.items(), key=lambda x: (x[1], x[0])), 1):
        c.execute('INSERT INTO PI_Logo_List (ID, CC, PI, Logo) VALUES (?,?,?,?)', (str(i), 'FR', pi, logo))
    c.commit(); c.execute('VACUUM'); c.close()
    db = open(tmp.name, 'rb').read(); os.unlink(tmp.name)
    utiles = {v.strip() for v in table.values()}  # la base d origine a des noms suivis d espaces (FR_CherieFM.png   …)
    # 2. nouveau tar : logos FR utiles (nouveaux en priorité), base remplacée, le reste intact
    modele = next(b for n, _, b, _ in membres if n.startswith(LOGO))
    sortie, contenu, vus = [], {}, set()
    for n, sz, b, d in membres:
        if n.startswith(LOGO):
            rel = n[len(LOGO):]
            if os.path.basename(rel) not in utiles or rel in nouveaux:
                continue
        elif n == DB:
            b, d = _tar_entete(b, n, len(db)) + db + b'\0' * (-len(db) % 512), db
        sortie.append(b); contenu[n] = d; vus.add(n)
    for rel, data in sorted(nouveaux.items()):
        n = LOGO + rel
        sortie.append(_tar_entete(modele, n, len(data)) + data + b'\0' * (-len(data) % 512)); contenu[n] = data
    # fichiers du bandeau du mirror (18/12) : fenêtres fen_<signature du thème>.bin + flèches PNG, installés sous
    # /SYSTEM/Data_base/smeg/ et lus par le SMEG lui-même (tSmegCp, crochet) : le Pi n'apporte que les images.
    if smeg:
        for f in sorted(os.listdir(smeg)):
            if f.endswith(('.bin', '.png')):
                n, data = 'Data_base/smeg/' + f, open(os.path.join(smeg, f), 'rb').read()
                assert n not in contenu
                sortie.append(_tar_entete(modele, n, len(data)) + data + b'\0' * (-len(data) % 512)); contenu[n] = data
                log('bandeau : /SYSTEM/%s (%d o)' % (n, len(data)))
    manquants = [f for f in utiles if not any(k.endswith('/' + f) for k in contenu)]
    if manquants:
        raise SystemExit('logos référencés mais absents : %s' % manquants)
    tar = b''.join(sortie) + b'\0' * 1024
    tar += b'\0' * (-len(tar) % 10240)
    gz = gzip.compress(tar, compresslevel=9, mtime=0)
    tailles = [len(d) for d in contenu.values()]
    inf = 'CRC32: %d\r\nSIZE: %d\r\n' % (s32(zlib.crc32(gz)), sum(tailles))
    inf += ''.join('SIZE_%d: %d\r\n' % (k, sum(-(-t // (k * 1024)) * k * 1024 for t in tailles)) for k in (1, 2, 4, 8, 16, 32))
    queue = z.read(P + 'NAV/system.bin.inf').split(b'SIZE_32:', 1)[1].split(b'\r\n', 1)[1]
    # 3. system_ctrl.bin : un enregistrement par fichier du tar (/SYSTEM/<nom>, type 2 = CRC32)
    head, recs = ctrl_parse(z.read(P + 'NAV/system_ctrl.bin'))
    par_nom = {r[0]: r for r in recs}
    nouv = []
    for r in recs:
        n = r[0][len('/SYSTEM/'):]
        if n not in contenu:
            continue
        nouv.append((r[0], r[1], zlib.crc32(contenu[n]) if r[1] == 2 else (len(contenu[n]) if r[1] == 1 else r[2])))
    for n in contenu:
        if '/SYSTEM/' + n not in par_nom:
            nouv.append(('/SYSTEM/' + n, 2, zlib.crc32(contenu[n])))
    n_fr = sum(1 for n in contenu if n.startswith(LOGO))
    log('logos radio : %d -> %d fichiers (FR seulement, %d nouveaux/remplacés), %d codes PI, system.bin %.1f -> %.1f Mo'
        % (sum(1 for n, *_ in membres if n.startswith(LOGO)), n_fr, len(nouveaux), len(table),
           len(z.read(P + 'NAV/system.bin')) / 1e6, len(gz) / 1e6))
    return {'NAV/system.bin': gz, 'NAV/system.bin.inf': inf.encode() + queue,
            'NAV/system_ctrl.bin': ctrl_build(head, nouv)}


# ------------------------------------------------------------------ construction
def construire(source, sortie, log=print, langues=('FrenchFr', 'EnglishGb'), logos=None, smeg=None):
    z = zipfile.ZipFile(source)
    gardes = {i.filename[len(P):] for i in z.infolist() if not i.is_dir() and classer(i.filename[len(P):])[0]}
    petits = {}

    def lire(rel):
        return petits[rel] if rel in petits else z.read(P + rel)

    for rel in gardes:
        if rel.endswith(('ctrl.bin', 'contract.dat')) and '/' not in rel:
            petits[rel] = z.read(P + rel)

    modifies = {}
    if langues:
        modifies = reduire_tts(z, langues, log)
    if smeg and not logos:
        raise SystemExit('--smeg demande --logos (même réécriture de system.bin)')
    if logos:
        modifies.update(logos_radio(z, logos, log, smeg))
    petits.update(modifies)

    # *_ctrl.bin de second niveau (racine du paquet)
    for nom in sorted(k for k in petits if k.endswith('_ctrl.bin') and '/' not in k):
        head, recs = ctrl_parse(petits[nom])
        nouv = []
        for c, t, v in recs:
            rel = c.lstrip('/')
            if rel not in gardes:
                continue
            if rel in modifies:
                assert t == 2, rel
                v = zlib.crc32(modifies[rel])
            nouv.append((c, t, v))
        if nouv != recs:
            petits[nom] = ctrl_build(head, nouv)
        log('%-26s %3d -> %3d enregistrements' % (nom, len(recs), len(nouv)))

    # ctrl.bin racine (contient sa propre taille et le CRC des *_ctrl.bin)
    head, recs = ctrl_parse(petits['ctrl.bin'])
    nouv = []
    for c, t, v in recs:
        rel = c.lstrip('/')
        if rel not in gardes:
            continue
        if rel == 'ctrl.bin':
            assert t == 1
        elif rel in petits:
            assert t == 2
            v = zlib.crc32(petits[rel])
        nouv.append((c, t, v))
    taille = 0x30 + len(nouv) * 264 + 4
    nouv = [(c, t, taille if c == '/ctrl.bin' else v) for c, t, v in nouv]
    petits['ctrl.bin'] = ctrl_build(head, nouv)
    log('%-26s %3d -> %3d enregistrements' % ('ctrl.bin', len(recs), len(nouv)))

    petits['contract.dat'] = contract_rebuild(lire, gardes, log)

    os.makedirs(os.path.dirname(os.path.abspath(sortie)), exist_ok=True)
    tmp = sortie + '.part'
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_STORED, allowZip64=True) as out:
        for i in z.infolist():
            rel = i.filename[len(P):]
            if i.is_dir():
                if any(g.startswith(rel) for g in gardes):
                    out.writestr(zipfile.ZipInfo(i.filename, i.date_time), b'')
                continue
            if rel not in gardes:
                continue
            zi = zipfile.ZipInfo(i.filename, i.date_time)
            if rel in petits:
                out.writestr(zi, petits[rel])
            else:
                with z.open(i) as src, out.open(zi, 'w', force_zip64=True) as dst:
                    for b in iter(lambda: src.read(1 << 22), b''):
                        dst.write(b)
    os.replace(tmp, sortie)
    log('écrit %s (%.1f Mo, %d fichiers)' % (sortie, os.path.getsize(sortie) / 1e6, len(gardes)))


# ------------------------------------------------------------------ vérification indépendante
def verifier(path, log=print):
    z = zipfile.ZipFile(path)
    noms = {i.filename[len(P):]: i for i in z.infolist() if not i.is_dir()}
    lower = {k.lower(): k for k in noms}
    crc_cache = {}

    def crc(rel):
        if rel not in crc_cache:
            c = 0
            with z.open(noms[rel]) as f:
                for b in iter(lambda: f.read(1 << 22), b''):
                    c = zlib.crc32(b, c)
            crc_cache[rel] = c
        return crc_cache[rel]

    err = 0
    # 1. cascade ctrl.bin -> *_ctrl.bin -> fichiers (type 1 = taille, 2 = CRC32 ; type 3 = présence seule)
    _, racine = ctrl_parse(z.read(P + 'ctrl.bin'))
    a_voir = [('ctrl.bin', racine)]
    for c, t, v in racine:
        rel = c.lstrip('/')
        if rel.endswith('_ctrl.bin') and rel in noms:
            a_voir.append((rel, ctrl_parse(z.read(P + rel))[1]))
    n = 0
    for src, recs in a_voir:
        for c, t, v in recs:
            rel = lower.get(c.lstrip('/').lower())
            n += 1
            if rel is None:
                log('  ABSENT %s (cité par %s)' % (c, src)); err += 1
            elif t == 1 and noms[rel].file_size != v or t == 2 and crc(rel) != v:
                log('  KO %s (cité par %s)' % (c, src)); err += 1
    log('vérif. contrôles ctrl : %d entrées, %s' % (n, 'OK' if not err else '%d ERREUR(S)' % err))
    # 2. contrat : déchiffrer et rejouer chaque enregistrement contre le fichier du zip
    pc, key, header, recs = contrat(z.read(P + 'NAV/AppBin/f_BigQuick.bin'), z.read(P + 'contract.dat'))
    e2 = 0
    if struct.unpack('>I', header[44:48])[0] != len(recs):
        log("  KO nombre d'enregistrements du contrat"); e2 += 1
    for rec in recs:
        rel = lower.get(rel_of(rec).lower())
        if rel is None:
            log('  ABSENT (contrat) ' + rel_of(rec)); e2 += 1; continue
        data = z.read(P + rel)
        if rec[63] == 3 and sum(struct.unpack_from('>II', rec, 64)) > len(data):
            log('  KO (contrat) zone de contrôle hors du fichier : ' + rel); e2 += 1; continue
        payload, _ = pc.check_of(rec, data)
        if pc.rebuild_record(rec, payload) != rec:
            log('  KO (contrat) ' + rel); e2 += 1
    log('vérif. contrat : %d enregistrements, %s' % (len(recs), 'OK' if not e2 else '%d ERREUR(S)' % e2))
    # 3. en-tête BigQuick tel que le relit SSM_Boot au démarrage (load_MetaHeader)
    w = struct.unpack_from('>16I', z.read(P + 'NAV/AppBin/f_BigQuick.bin')[:64], 0)
    e3 = not (w[0] == 0x10004 and w[7] == w[15] == 0xdeadbeef
              and sum(w[1:6]) & 0xffffffff == w[6] and sum(w[9:14]) & 0xffffffff == w[14])
    log('vérif. en-tête BigQuick (SSM_Boot) : %s' % ('ERREUR — l\'appli ne démarrerait pas' if e3 else 'OK'))
    if err + e2 + e3:
        raise SystemExit(1)


def inventaire(source):
    z = zipfile.ZipFile(source)
    par = {}
    for i in z.infolist():
        if i.is_dir():
            continue
        g, r = classer(i.filename[len(P):])
        par.setdefault((g, r), []).append(i.file_size)
    for (g, r), L in sorted(par.items(), key=lambda x: (not x[0][0], -sum(x[1]))):
        print('%s %7.1f Mo %3d fichiers  %s' % ('GARDER ' if g else 'RETIRER', sum(L) / 1e6, len(L), r))
    for g in (True, False):
        L = [s for (gg, _), v in par.items() if gg == g for s in v]
        print('Total %-7s : %7.1f Mo (%d fichiers)' % ('gardé' if g else 'retiré', sum(L) / 1e6, len(L)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source', nargs='?', default=ORIG_ZIP)
    ap.add_argument('sortie', nargs='?')
    ap.add_argument('--inventaire', action='store_true')
    ap.add_argument('--verifier', action='store_true', help='source = paquet réduit à revérifier')
    ap.add_argument('--logos', help='dossier de logos radio FR (Large/Medium/Small + logos_recuperes.csv) : '
                    'logos étrangers retirés, logos FR ajoutés, RadioLogo.sqlite réécrite')
    ap.add_argument('--smeg', help='dossier des fichiers du bandeau (fen_*.bin, *.png) -> /SYSTEM/Data_base/smeg/')
    ap.add_argument('--voix', default='FrenchFr,EnglishGb',
                    help="langues des voix gardées (défaut FrenchFr,EnglishGb ; 'toutes' = archive d'origine)")
    a = ap.parse_args()
    if a.verifier:
        verifier(a.source)
    elif a.inventaire or not a.sortie:
        inventaire(a.source)
    else:
        construire(a.source, a.sortie, langues=None if a.voix == 'toutes' else tuple(a.voix.split(',')), logos=a.logos, smeg=a.smeg)
        verifier(a.sortie)


if __name__ == '__main__':
    main()
