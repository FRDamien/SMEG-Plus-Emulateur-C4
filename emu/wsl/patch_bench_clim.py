#!/usr/bin/env python3
"""Ajoute ETAT_CLIM_AV (CAN 0x350 -> NET local 0x28, 7 octets) aux messages simules de la machine.

Usage : patch_bench_clim.py <emulation_dir>   (idempotent ; refuse si un ancrage a change)
Contenu initial : variable d'environnement SMEG_BENCH_CLIM=<14 hex> (ex. 0d00000b0b2140).
"""
import sys
from pathlib import Path

d = Path(sys.argv[1])
c = d / "mpc5121e_smeg.c"
h = d / "smeg_mcu_peer.h"
ct, ht = c.read_text(), h.read_text()

if "SMEG_BENCH_CLIM" in ct:
    print("deja applique")
    sys.exit(0)

edits_c = [
    ("#define SMEG_BENCH_NET_COUNT 11", "#define SMEG_BENCH_NET_COUNT 12"),
    ("{0x1a, 0x05, 0x0c, 0x15, 0x0f, 0x0e, 0x0b, 0x22, 0x02, 0x13, 0x1d};",
     "{0x1a, 0x05, 0x0c, 0x15, 0x0f, 0x0e, 0x0b, 0x22, 0x02, 0x13, 0x1d, 0x28};"),
    ("{5, 8, 6, 8, 7, 5, 8, 5, 8, 5, 1};", "{5, 8, 6, 8, 7, 5, 8, 5, 8, 5, 1, 7};"),
    ("100000000, 100000000, 100000000, 50000000, 500000000, 500000000, 200000000, 100000000, 500000000, 1000000000, 500000000\n",
     "100000000, 100000000, 100000000, 50000000, 500000000, 500000000, 200000000, 100000000, 500000000, 1000000000, 500000000, 500000000\n"),
    ("    if (g_strcmp0(g_getenv(\"SMEG_BENCH_BODY_CONFIG\"), \"1\") == 0) {",
     "    {\n"
     "        /* ETAT_CLIM_AV (CAN0x350 -> NET local0x28, len7) : simulated front climate\n"
     "         * state, decoded from C_BCM_CAN_MSG_ETAT_CLIM_AV accessors. Bench only. */\n"
     "        const char *clim = g_getenv(\"SMEG_BENCH_CLIM\");\n"
     "        if (clim && strlen(clim) == 14) {\n"
     "            for (unsigned i = 0; i < 7; i++) {\n"
     "                int hi = g_ascii_xdigit_value(clim[2 * i]);\n"
     "                int lo = g_ascii_xdigit_value(clim[2 * i + 1]);\n"
     "                s->bench_net_payload[11][i] = (hi < 0 || lo < 0) ? 0 : (hi << 4) | lo;\n"
     "            }\n"
     "            s->bench_net_valid |= 0x800;\n"
     "        }\n"
     "    }\n"
     "    if (g_strcmp0(g_getenv(\"SMEG_BENCH_BODY_CONFIG\"), \"1\") == 0) {"),
]
for old, new in edits_c:
    if ct.count(old) != 1:
        sys.exit("ancrage introuvable ou multiple dans %s : %r" % (c.name, old[:60]))
    ct = ct.replace(old, new)

old_h = "local_id==0x13?5:local_id==0x1d?1:0;"
if ht.count(old_h) != 1:
    sys.exit("ancrage introuvable dans smeg_mcu_peer.h")
ht = ht.replace(old_h, "local_id==0x13?5:local_id==0x1d?1:local_id==0x28?7:0;")

c.write_text(ct)
h.write_text(ht)
print("patch applique : NET0x28 ETAT_CLIM_AV")
