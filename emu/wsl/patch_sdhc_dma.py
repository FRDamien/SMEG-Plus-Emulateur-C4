#!/usr/bin/env python3
"""Corrige une course du contrôleur SD émulé (smeg_sdhc.h) : requête DMA restée haute.

Constat 2026-12-01 (trace SMEG_TRACE_SD) : la sortie dma_irq n'est mise à jour que par un minuteur
différé. Sous charge, elle reste à 1 après la fin d'un transfert ; le pilote arme le DMA de la lecture
suivante AVANT d'envoyer CMD17, le DMA part aussitôt (smeg_dma_start ne teste que ce niveau) et lit
des zéros dans la FIFO (left == 0). La vraie lecture n'est jamais vidée : carte bloquée en
« sendingdata », puis « CMD16/17/18 in a wrong state » à chaque essai -> lectures SD en échec, IHM figée.

Correctif : baisser dma_irq de façon synchrone dès que les données ne sont plus prêtes. La montée reste
différée par le minuteur (contrainte de réentrance MMIO décrite dans le fichier d'origine). Aucune
donnée n'est fabriquée. Usage : patch_sdhc_dma.py <emulation_dir>  (idempotent ; refuse si l'ancrage a changé)
"""
import sys
from pathlib import Path

f = Path(sys.argv[1]) / "smeg_sdhc.h"
t = f.read_text()
MARK = "SMEG_SDHC_DMA_SYNC_LOWER"
if MARK in t:
    print("deja applique")
    sys.exit(0)

old = """    if (s->dma_timer) {
        timer_mod(s->dma_timer, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL));
    }
}"""
new = """    /* SMEG_SDHC_DMA_SYNC_LOWER: deassert at once when data is no longer ready,
     * so a stale request cannot start the next DMA before its read command. */
    if (!(s->left && !(s->status & 0x2000) &&
          (s->write || sdbus_data_ready(&s->bus)))) {
        qemu_set_irq(s->dma_irq, 0);
    }
    if (s->dma_timer) {
        timer_mod(s->dma_timer, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL));
    }
}"""
if t.count(old) != 1:
    sys.exit("ancrage introuvable ou multiple dans smeg_sdhc.h")
f.write_text(t.replace(old, new))
print("applique")
