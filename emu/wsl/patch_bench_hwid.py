#!/usr/bin/env python3
"""Identité matérielle de la carte simulée réglable (banc uniquement) : SMEG_BENCH_HW_IDENTITY="MB1,MB2,DB1".

Pourquoi : la machine d'origine répond toujours MB1=5, MB2=3, DB1=9 = ligne 21 (0x15) de la table matérielle
de upgrade.out (@0xf09fc, 28 lignes) = NAV « A9 » (Peugeot 208/2008). Sur les lignes 0x14/0x15, upgrade.out
(ManageVehicleGroupTag) prend la liste de thèmes A9.bigharmony.ini ; sur toutes les autres cartes NAV
(lignes 2,5,8,0xd,0x10,0x13,0x16,0x1a,0x1b) il prend G7.bigharmony.ini, groupe de la C4 Picasso (B78).
Pour tester une mise à jour représentative de la C4, il faut une carte NAV hors A9, p. ex. 5,9,9 (ligne 0x13).
Sans la variable, rien ne change (5,3,9 comme avant). La carte réelle de la voiture n'est pas connue.
Usage : patch_bench_hwid.py <emulation_dir>   (idempotent ; refuse si l'ancrage change)
"""
import sys
from pathlib import Path

d = Path(sys.argv[1])
f = d / 'mpc5121e_smeg.c'
t = f.read_text()
MARK = 'SMEG_BENCH_HW_IDENTITY'
if MARK in t:
    print('patch_bench_hwid : deja applique')
    sys.exit(0)
old = '''            bench_identity[1] = 2;
        }
'''
new = '''            bench_identity[1] = 2;
        }
        {
            /* SMEG_BENCH_HW_IDENTITY="MB1,MB2,DB1" : carte simulee (table materielle de upgrade.out). */
            const char *hw = g_getenv("SMEG_BENCH_HW_IDENTITY");
            unsigned mb1, mb2, db1;
            if (hw && *hw) {
                if (sscanf(hw, "%u,%u,%u", &mb1, &mb2, &db1) != 3 || mb1 > 255 || mb2 > 255 || db1 > 255) {
                    error_report("SMEG_BENCH_HW_IDENTITY requires MB1,MB2,DB1");
                    exit(EXIT_FAILURE);
                }
                bench_identity[0] = mb1; bench_identity[1] = mb2; bench_identity[2] = db1;
                warn_report("Virtual board identity %u,%u,%u explicitly configured; not measured car data",
                            mb1, mb2, db1);
            }
        }
'''
if t.count(old) != 1:
    sys.exit('ancrage introuvable ou multiple dans mpc5121e_smeg.c')
f.write_text(t.replace(old, new))
print('patch_bench_hwid : applique')
