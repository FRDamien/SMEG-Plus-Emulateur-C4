#!/usr/bin/env python3
"""Analyse du test de rendu (pi/test_debit/sert.sh) : analyse_rendu.py td_log [...]
Par mode : images servies/s (côté Pi) et images AFFICHÉES/s (mesurées par la page du SMEG)."""
import sys, collections
serv = collections.defaultdict(list); aff = collections.defaultdict(lambda: [0, 0])
for f in sys.argv[1:]:
    for l in open(f, errors='replace'):
        c = l.split()
        if len(c) == 5 and c[1] == 'AFF':
            try: aff[c[2]][0] += int(c[3]); aff[c[2]][1] += int(c[4])
            except ValueError: pass
        elif len(c) == 3 and c[1] in 'EFGHT' and c[2].isdigit():
            serv[c[1]].append((float(c[0]), int(c[2])))
NOMS = {'E': '<img> 800x480 (actuel)', 'F': '<img> 800x360', 'G': '<img> 400x240 agrandi', 'H': 'canvas 400x240 agrandi', 'T': 'tuiles 400x240'}
print('%-2s %-24s %8s %8s %9s %8s' % ('', 'mode', 'servi/s', 'Ko/img', 'affiché/s', 'durée'))
for m in 'EFGHT':
    s = serv.get(m, []); n, ms = aff[m]
    # durée côté Pi : somme des intervalles < 5 s entre images consécutives du même mode
    dur = sum(b[0] - a[0] for a, b in zip(s, s[1:]) if b[0] - a[0] < 5) or 0
    print('%-2s %-24s %8s %8s %9s %7.0fs' % (m, NOMS[m], '%.2f' % (len(s) / dur) if dur else '-',
          '%.1f' % (sum(x[1] for x in s) / len(s) / 1024) if s else '-', '%.2f' % (n * 1000 / ms) if ms else '-', ms / 1000))
