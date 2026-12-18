# -*- coding: utf-8 -*-
"""Flèches du bandeau (18/12) : ◀ rouge (monter la consigne) et ▶ bleu (baisser), fond transparent, lissées
(dessin 8x puis réduction). Couleurs relevées sur les triangles ▲ rouge / ▼ bleu de l'écran clim (thème ELLIPTIC).
Installées par le paquet sous /SYSTEM/Data_base/smeg/ (slim_c4.py --smeg)."""
import os
from PIL import Image, ImageDraw

ICI = os.path.dirname(os.path.abspath(__file__))
L, H, K = 40, 44, 8
ROUGE, BLEU = (208, 20, 20, 255), (28, 123, 206, 255)


def fleche(gauche, coul):
    im = Image.new('RGBA', (L * K, H * K), (0, 0, 0, 0))
    m = 2 * K
    pts = [(L * K - m, m), (L * K - m, H * K - m), (m, H * K // 2)] if gauche else \
          [(m, m), (m, H * K - m), (L * K - m, H * K // 2)]
    ImageDraw.Draw(im).polygon(pts, fill=coul)
    return im.resize((L, H), Image.LANCZOS)


if __name__ == '__main__':
    fleche(True, ROUGE).save(os.path.join(ICI, 'fleche_g.png'), optimize=True)
    fleche(False, BLEU).save(os.path.join(ICI, 'fleche_d.png'), optimize=True)
    print('fleche_g.png / fleche_d.png %dx%d' % (L, H))
