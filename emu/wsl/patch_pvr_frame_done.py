#!/usr/bin/env python3
"""Écran bleu de mise à jour : liaison automatique du pont GL hôte pour upgrade.out (SMEG_UPGRADE_GL_AUTO=1).

Pourquoi (détail et preuves : emu/wsl/PVR_FRAME_DONE.md) :
- Le mot attendu par WaitForPreviousFrame (upgrade.out @0006d7e4) est l'état du tampon précédent de la cible
  de rendu (+0x44/+0x48 ; 0 libre, 1 TA en cours, 3 TA fini). Seule l'ISR du pilote embarqué, MBXIsr
  (@000d97f4), le remet à 0, sur les interruptions MBX « TA fini » (0x10) puis « rendu 3D fini » (0x04 + 0x40).
- Le modèle MBX (smeg_diu.h) n'exécute ni TA ni 3D et ne lève aucune interruption → le mot ne repasse jamais à 0.
- L'application normale contient le même pilote (WaitForPreviousFrame @01fcc154, MBXIsr @02028d2c) mais ses
  entrées GL sont routées vers le GL hôte (smeg_soft_gles.c + smeg_gles_symbols.inc) : son pilote natif ne
  lance jamais de rendu. Pour upgrade.out, ce routage existe aussi (smeg_gles_upgrade_aliases.inc, 173
  entrées) mais reste inactif tant que la base .text du module n'est pas fournie (SMEG_UPGRADE_GL_BASE ou
  qom-set updater-gl-base) — ce que nos scripts ne font pas.

Ce correctif : avec SMEG_UPGRADE_GL_AUTO=1 (et SMEG_SOFT_GLES=1), au premier accès MBX venant d'un code
inconnu, QEMU cherche autour du PC l'unique base où les 173 signatures masquées concordent, puis lie le pont
(même effet que qom-set updater-gl-base), via async_safe_run_on_cpu (tb_flush hors exécution d'un TB).
Aucune écriture en RAM invitée. Sans la variable : opérations MBX d'origine, aucun changement.

Usage : patch_pvr_frame_done.py <emulation_dir>   (idempotent ; refuse si un ancrage change)
"""
import sys
from pathlib import Path

d = Path(sys.argv[1])
f = d / 'mpc5121e_smeg.c'
t = f.read_text()
MARK = 'SMEG_UPGRADE_GL_AUTO'
if MARK in t:
    print('patch_pvr_frame_done : deja applique')
    sys.exit(0)
if not (d / 'smeg_gles_upgrade_aliases.inc').exists():
    sys.exit('smeg_gles_upgrade_aliases.inc absent du dossier : correctif non applique')

# --- 1. Code de détection, inséré avant le getter QOM existant de updater-gl-base. ---
anchor1 = '''static void smeg_get_upgrade_gl_base(Object *obj, Visitor *v,
'''
code1 = r'''/* patch_pvr_frame_done (SMEG_UPGRADE_GL_AUTO=1) : liaison automatique du pont GL
 * hote pour upgrade.out. Le modele MBX n'execute ni TA ni rendu 3D et ne leve pas
 * l'interruption MBX : MBXIsr (upgrade.out @000d97f4) ne remet donc jamais a 0
 * l'etat du tampon precedent (+0x44/+0x48) que WaitForPreviousFrame attend.
 * L'appli normale evite ce chemin car ses entrees GL sont routees vers le GL hote ;
 * on fait de meme ici : au premier acces MBX depuis un code inconnu, on cherche
 * autour du PC l'unique base .text ou les signatures masquees de
 * smeg_gles_upgrade_aliases.inc concordent toutes, puis on renseigne la base
 * (equivalent de qom-set updater-gl-base). Lecture seule de la RAM invitee. */
typedef struct SmegUpgAlias {
    uint32_t offset;
    unsigned export_index;
    uint32_t signature[4], mask[4];
} SmegUpgAlias;
static const SmegUpgAlias smeg_upg_aliases[] = {
#include "smeg_gles_upgrade_aliases.inc"
};
#define SMEG_UPG_TEXT_SPAN 0x160000u /* .text de upgrade.out : 0x159e0c octets */
#define SMEG_UPG_MAX_WINDOWS 16
#define SMEG_UPG_MAX_RECHECKS 64

static struct {
    bool enabled, pending;
    uint32_t extra; /* +0x74 pour upgrade_256.out (meme regle que lookup_upgrade) */
    unsigned windows, rechecks;
    uint32_t window[SMEG_UPG_MAX_WINDOWS];
} smeg_upg_probe;

static bool smeg_upg_matches(const uint8_t *buf, uint64_t buf_lo,
                             uint64_t buf_len, uint64_t base)
{
    for (size_t i = 0; i < G_N_ELEMENTS(smeg_upg_aliases); i++) {
        const SmegUpgAlias *a = &smeg_upg_aliases[i];
        uint64_t at = base + a->offset + smeg_upg_probe.extra;
        if (at < buf_lo || at + 16 > buf_lo + buf_len) {
            return false;
        }
        for (unsigned k = 0; k < 4; k++) {
            uint32_t w = ldl_be_p(buf + (at - buf_lo) + 4 * k);
            if ((w & a->mask[k]) != (a->signature[k] & a->mask[k])) {
                return false;
            }
        }
    }
    return true;
}

/* Execute hors de tout TB (contexte exclusif) : tb_flush y est sur. */
static void smeg_upg_bind_work(CPUState *cs, run_on_cpu_data data)
{
    uint32_t base = (uint32_t)data.host_ulong;
    smeg_upg_probe.pending = false;
    if (smeg_soft_gles_set_upgrade_base(base)) {
        warn_report("SMEG_UPGRADE_GL_AUTO: updater GL bridge %s (upgrade .text base %08x)",
                    base ? "bound" : "unbound", base);
    } else {
        warn_report("SMEG_UPGRADE_GL_AUTO: base %08x refused (SMEG_SOFT_GLES=1 required)", base);
    }
}

static void smeg_upg_schedule(SmegMachineState *s, uint32_t base)
{
    smeg_upg_probe.pending = true;
    async_safe_run_on_cpu(CPU(s->cpu), smeg_upg_bind_work,
                          RUN_ON_CPU_HOST_ULONG(base));
}

static void smeg_upg_probe_access(SmegMachineState *s)
{
    uint64_t ram = MACHINE(s)->ram_size;
    uint32_t nip = (uint32_t)s->cpu->env.nip;
    uint32_t bound = smeg_soft_gles_get_upgrade_base();

    if (!smeg_upg_probe.enabled || smeg_upg_probe.pending) {
        return;
    }
    if (bound) {
        /* Garde-fou : acces MBX depuis un autre code -> le module est-il toujours la ? */
        if ((nip >= bound && nip - bound < SMEG_UPG_TEXT_SPAN) ||
            smeg_upg_probe.rechecks >= SMEG_UPG_MAX_RECHECKS) {
            return;
        }
        smeg_upg_probe.rechecks++;
        uint64_t len = MIN((uint64_t)SMEG_UPG_TEXT_SPAN + 16, ram - bound);
        g_autofree uint8_t *cur = g_malloc(len);
        if (address_space_read(&address_space_memory, bound, MEMTXATTRS_UNSPECIFIED,
                               cur, len) != MEMTX_OK ||
            !smeg_upg_matches(cur, bound, len, bound)) {
            smeg_upg_schedule(s, 0); /* empreinte disparue : on delie */
        }
        return;
    }
    if (nip < 0x01000000 || nip >= ram) {
        return;
    }
    for (unsigned i = 0; i < smeg_upg_probe.windows; i++) {
        if (smeg_upg_probe.window[i] == nip >> 16) {
            return;
        }
    }
    if (smeg_upg_probe.windows >= SMEG_UPG_MAX_WINDOWS) {
        return;
    }
    smeg_upg_probe.window[smeg_upg_probe.windows++] = nip >> 16;

    uint64_t lo = nip > 0x01000000 + SMEG_UPG_TEXT_SPAN ?
                  ((uint64_t)nip - SMEG_UPG_TEXT_SPAN) & ~3ull : 0x01000000;
    uint64_t hi = MIN((uint64_t)nip + SMEG_UPG_TEXT_SPAN + 16, ram);
    g_autofree uint8_t *buf = g_malloc(hi - lo);
    if (address_space_read(&address_space_memory, lo, MEMTXATTRS_UNSPECIFIED,
                           buf, hi - lo) != MEMTX_OK) {
        return;
    }
    uint32_t found = 0;
    unsigned count = 0;
    for (uint64_t base = lo; base <= nip && base < 0x1f000000; base += 4) {
        if (smeg_upg_matches(buf, lo, hi - lo, base)) {
            found = (uint32_t)base;
            count++;
        }
    }
    if (count == 1) {
        smeg_upg_schedule(s, found);
    } else {
        qemu_log_mask(LOG_UNIMP, "SMEG_UPGRADE_GL_AUTO: MBX access pc=%08x: "
                      "%u updater fingerprint match(es), not bound\n", nip, count);
    }
}

static uint64_t smeg_mbx_probe_read(void *opaque, hwaddr off, unsigned size)
{
    smeg_upg_probe_access(opaque);
    return smeg_mbx_read(opaque, off, size);
}

static void smeg_mbx_probe_write(void *opaque, hwaddr off, uint64_t value,
                                 unsigned size)
{
    smeg_upg_probe_access(opaque);
    smeg_mbx_write(opaque, off, value, size);
}

static const MemoryRegionOps smeg_mbx_probe_ops = {
    .read = smeg_mbx_probe_read,
    .write = smeg_mbx_probe_write,
    .endianness = DEVICE_BIG_ENDIAN,
    .valid = { .min_access_size = 4, .max_access_size = 4 },
    .impl = { .min_access_size = 4, .max_access_size = 4 },
};

'''

# --- 2. Choix des opérations MBX à l'initialisation (inchangées sans la variable). ---
anchor2 = '''    memory_region_init_io(&s->mbx, OBJECT(machine), &smeg_mbx_ops, s,
                          "smeg.experimental-mbx", 16 * MiB);
'''
code2 = '''    smeg_upg_probe.enabled = g_strcmp0(g_getenv("SMEG_UPGRADE_GL_AUTO"), "1") == 0 &&
                             g_strcmp0(g_getenv("SMEG_SOFT_GLES"), "1") == 0;
    smeg_upg_probe.extra = g_strcmp0(g_getenv("SMEG_BSP_VARIANT"), "256") == 0 ? 0x74 : 0;
    if (smeg_upg_probe.enabled) {
        warn_report("SMEG_UPGRADE_GL_AUTO=1: updater GL entries will be routed to host GL "
                    "once upgrade.out is fingerprinted");
    }
    memory_region_init_io(&s->mbx, OBJECT(machine),
                          smeg_upg_probe.enabled ? &smeg_mbx_probe_ops : &smeg_mbx_ops, s,
                          "smeg.experimental-mbx", 16 * MiB);
'''

for name, anchor in (('getter updater-gl-base', anchor1), ('init MBX', anchor2)):
    if t.count(anchor) != 1:
        sys.exit(f'ancrage « {name} » introuvable ou multiple dans mpc5121e_smeg.c : correctif non applique')
if '#include "smeg_diu.h"' not in t:
    sys.exit('smeg_diu.h (smeg_mbx_read/write) non inclus : correctif non applique')
if t.index('#include "smeg_diu.h"') > t.index(anchor1):
    sys.exit('smeg_diu.h inclus apres le getter : correctif non applique')

t = t.replace(anchor1, code1 + anchor1).replace(anchor2, code2)
f.write_text(t)
print('patch_pvr_frame_done : applique')
