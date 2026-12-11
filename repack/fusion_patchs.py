#!/usr/bin/env py
# -*- coding: utf-8 -*-
"""Fusionne un paquet de patchs patchlab (ex. c4_complet_2026-12-06c.json) et un crochet généré par
emu/bandeau/build_hook.py (liste {addr, orig, new, note}) en UN fichier patchlab pour repack_smeg.py.
Refuse tout chevauchement d'adresses et vérifie chaque entrée contre le firmware d'origine (patchlab).
    py fusion_patchs.py <base.json> <crochet.json> <sortie.json> <nom>"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'emu'))
import patchlab
base, crochet, sortie, nom = sys.argv[1:5]
B = json.load(open(base, encoding='utf-8'))
H = json.load(open(crochet, encoding='utf-8'))
fw = patchlab.Firmware()
_s, items = patchlab.load_patch(base, fw)
zones = [(it['addr'], it['addr'] + len(it['new']), it['comment']) for it in items]
for h in H:
    a = int(h['addr'], 16); n = len(h['new']) // 2
    for (x, y, c) in zones:
        assert not (x < a + n and a < y), 'chevauchement %#x (%s) / %#x (%s)' % (a, h['note'], x, c)
    zones.append((a, a + n, h['note']))
out = dict(B)
out['name'] = nom
out['description'] = B.get('description', '') + ' + crochet ' + os.path.basename(crochet)
out['patches'] = list(B['patches']) + [{'addr': h['addr'], 'orig': h['orig'], 'new': h['new'],
                                        'comment': 'crochet : ' + h['note']} for h in H]
json.dump(out, open(sortie, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
_s, items = patchlab.load_patch(sortie, fw)
res, _ok = patchlab.check_patches(fw, items)
ko = [r for r in res if r[0] == 'ERREUR' and ('origine' in r[2] or 'tailles' in r[2])]  # « instruction invalide » = données (chaînes, tables) : sans objet
print('%s : %d entrées (%d + %d), %d erreur(s)' % (sortie, len(items), len(B['patches']), len(H), len(ko)))
for r in ko: print(' ', r)
sys.exit(1 if ko else 0)
