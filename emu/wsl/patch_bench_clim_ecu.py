#!/usr/bin/env python3
"""Calculateur de clim simulé (banc uniquement) : les touches de la page Ventilation agissent.

Le SMEG n'applique pas lui-même une commande clim : il émet ETAT_PUSH_TACT (CAN 0x364, NET local TX 0x13,
C_BCM_CAN_MSG_ETAT_PUSH_TACT::SetClimCommand @012a26ac) et le calculateur de clim renvoie ETAT_CLIM_AV
(CAN 0x350, NET local 0x28). Ce patch fait jouer ce rôle à la machine QEMU, sur fronts montants des bits :
  octet0 : b7/b6 consigne G +/-, b5/b4 consigne D +/-, b3/b2 pulseur +/-, b1 pieds, b0 aérateurs
  octet1 : b7 haut/pare-brise, b6 recyclage, b5 AQS, b4 mono, b3 A/C, b2 AUTO
Sémantique ETAT_CLIM_AV relue dans le firmware (C_BCM_CAN_MSG_ETAT_CLIM_AV::Get*, C_BCM_CLIM_STATUS::*Processing,
tables @02f4ac78..02f4acc8) :
  D0 b3-2 A/C (<2 = allumé, 2 = éteint) ; D3/D4 b4-0 consignes (index i -> 15,5 + 0,5 i, valide < 0x17) ;
  D5 b3-0 pulseur (0 AUTO, 1 arrêt, 2..9 = vitesses 1..8), b6-4 recyclage (3 = allumé) ;
  D6 b7-4 répartition (0 auto, 2 pieds, 3 aérateurs, 4 haut, 5 P+A, 6 P+H, 7 A+H, 8 tout).
Choix de simulation (non tirés du firmware, propres au banc) : « + »/« - » depuis AUTO ou arrêt -> vitesse 4 ;
AUTO -> pulseur et répartition automatiques + A/C allumé. Mono/AQS ignorés (absents de la page C4).
Usage : patch_bench_clim_ecu.py <emulation_dir>  (après patch_bench_clim.py ; idempotent ; refuse si un ancrage change)
"""
import sys
from pathlib import Path

d = Path(sys.argv[1])
MARK = "SMEG_BENCH_CLIM_ECU"


def patch(name, edits):
    f = d / name
    t = f.read_text()
    if MARK in t:
        return "deja applique"
    for old, new in edits:
        if t.count(old) != 1:
            sys.exit("ancrage introuvable ou multiple dans %s : %r" % (name, old[:70]))
        t = t.replace(old, new)
    f.write_text(t)
    return "applique"


peer = [
    ("    uint8_t body_pending, body_level; /* Latest Welcome Lighting level, not a pulse. */",
     "    uint8_t body_pending, body_level; /* Latest Welcome Lighting level, not a pulse. */\n"
     "    uint8_t clim_push_last[2]; uint16_t clim_edges; /* SMEG_BENCH_CLIM_ECU */"),
    ("s->body_pending = s->body_level = 0;",
     "s->body_pending = s->body_level = 0;\n"
     "        s->clim_push_last[0] = s->clim_push_last[1] = 0; s->clim_edges = 0;"),
    ("        pos+=len+5;\n    }\n    memcpy(s->ecu_last_aa,tx,90);",
     "        /* SMEG_BENCH_CLIM_ECU: ETAT_PUSH_TACT (CAN0x364, local TX 0x13), climate\n"
     "         * key states from C_BCM_CAN_MSG_ETAT_PUSH_TACT::SetClimCommand. Rising\n"
     "         * edges only, so periodic re-emission of a held key acts once. */\n"
     "        if((s->bench_ecu_mask&8)&&tx[pos]==2&&tx[pos+1]==0x13&&len>=2&&\n"
     "           smeg_mcu_crc_valid(tx+pos,len+3)) {\n"
     "            const uint8_t *data=tx+pos+3;\n"
     "            s->clim_edges|=(uint16_t)(((data[0]&~s->clim_push_last[0]&0xffu)<<8)|\n"
     "                                      (data[1]&~s->clim_push_last[1]&0xffu));\n"
     "            s->clim_push_last[0]=data[0];s->clim_push_last[1]=data[1];\n"
     "        }\n"
     "        pos+=len+5;\n    }\n    memcpy(s->ecu_last_aa,tx,90);"),
]

ecu = [
    ("static inline unsigned smeg_bench_ecu_apply(",
     "/* SMEG_BENCH_CLIM_ECU: simulated front climate ECU. Applies key edges from\n"
     " * ETAT_PUSH_TACT to the ETAT_CLIM_AV fixture (7 bytes). Bench only. */\n"
     "static const uint8_t smeg_clim_dist_to_set[9] = {0, 0, 1, 2, 4, 3, 5, 6, 7};\n"
     "static const uint8_t smeg_clim_set_to_dist[8] = {0, 2, 3, 5, 4, 6, 7, 8};\n"
     "static inline int smeg_bench_clim_apply(SmegMcuPeer *peer, uint8_t c[8], int valid)\n"
     "{\n"
     "    unsigned e = peer->clim_edges, b0 = e >> 8, b1 = e & 0xff;\n"
     "    uint8_t before[7];\n"
     "    peer->clim_edges = 0;\n"
     "    if (!e || !valid || !c) return 0;\n"
     "    memcpy(before, c, 7);\n"
     "    unsigned tl = c[3] & 0x1f, tr = c[4] & 0x1f;\n"
     "    if ((b0 & 0x80) && tl < 0x16) tl++;\n"
     "    if ((b0 & 0x40) && tl > 0) tl--;\n"
     "    if ((b0 & 0x20) && tr < 0x16) tr++;\n"
     "    if ((b0 & 0x10) && tr > 0) tr--;\n"
     "    c[3] = (c[3] & 0xe0) | tl;\n"
     "    c[4] = (c[4] & 0xe0) | tr;\n"
     "    unsigned p = c[5] & 0xf;\n"
     "    if (b0 & 8) p = p < 2 ? 5 : (p < 9 ? p + 1 : 9);\n"
     "    if (b0 & 4) p = p < 2 ? 5 : (p > 2 ? p - 1 : 1);\n"
     "    unsigned dist = c[6] >> 4;\n"
     "    unsigned set = dist < 9 ? smeg_clim_dist_to_set[dist] : 0;\n"
     "    if (b0 & 2) set ^= 1;      /* pieds */\n"
     "    if (b0 & 1) set ^= 2;      /* aerateurs */\n"
     "    if (b1 & 0x80) set ^= 4;   /* haut / pare-brise */\n"
     "    if (b0 & 3 || b1 & 0x80) dist = smeg_clim_set_to_dist[set];\n"
     "    unsigned ac = (c[0] >> 2) & 3;\n"
     "    if (b1 & 8) ac = ac < 2 ? 2 : 0;\n"
     "    unsigned rec = (c[5] >> 4) & 7;\n"
     "    if (b1 & 0x40) rec = rec == 3 ? 0 : 3;\n"
     "    if (b1 & 4) { p = 0; dist = 0; ac = 0; }\n"
     "    c[0] = (c[0] & ~0x0cu) | (ac << 2);\n"
     "    c[5] = (c[5] & 0x80) | (rec << 4) | p;\n"
     "    c[6] = (c[6] & 0x0f) | (dist << 4);\n"
     "    return memcmp(before, c, 7) != 0;\n"
     "}\n\n"
     "static inline unsigned smeg_bench_ecu_apply("),
]

mach = [
    ("            ((s->bench_net_valid & 3) |\n"
     "             ((s->bench_net_valid & 0x30) == 0x30 ? 4 : 0)) : 0;",
     "            ((s->bench_net_valid & 3) |\n"
     "             ((s->bench_net_valid & 0x30) == 0x30 ? 4 : 0) |\n"
     "             ((s->bench_net_valid & 0x800) ? 8 : 0)) : 0; /* SMEG_BENCH_CLIM_ECU */"),
    ("            changed |= 0x10;\n        }\n",
     "            changed |= 0x10;\n        }\n"
     "        if (smeg_bench_clim_apply(&s->mcu, s->bench_net_payload[11],\n"
     "                                  (s->bench_net_valid & 0x800) != 0)) {\n"
     "            changed |= 0x20;\n"
     "        }\n"),
    ("            if (changed & 0x10) {\n"
     "                smeg_mcu_peer_net(&s->mcu, 0x0f, s->bench_net_payload[4], 7);\n"
     "            }\n",
     "            if (changed & 0x10) {\n"
     "                smeg_mcu_peer_net(&s->mcu, 0x0f, s->bench_net_payload[4], 7);\n"
     "            }\n"
     "            if (changed & 0x20) {\n"
     "                const uint8_t *c = s->bench_net_payload[11];\n"
     "                smeg_mcu_peer_net(&s->mcu, 0x28, s->bench_net_payload[11], 7);\n"
     "                qemu_log_mask(LOG_UNIMP, \"SMEG bench clim ETAT_CLIM_AV=%02x%02x%02x%02x%02x%02x%02x (simulated only)\\n\",\n"
     "                              c[0], c[1], c[2], c[3], c[4], c[5], c[6]);\n"
     "            }\n"),
]

if "SMEG_BENCH_CLIM" not in (d / "mpc5121e_smeg.c").read_text():
    sys.exit("appliquer d'abord patch_bench_clim.py (ETAT_CLIM_AV, slot 11)")
print("smeg_mcu_peer.h:", patch("smeg_mcu_peer.h", peer))
print("smeg_bench_ecu.h:", patch("smeg_bench_ecu.h", ecu))
print("mpc5121e_smeg.c:", patch("mpc5121e_smeg.c", mach))

# Étape 2 : mono (ETAT_CLIM_AV D3 b6 = 1 -> mono actif, C_BCM_CLIM_STATUS::MonoZoneProcessing @01655d0c).
# Choix de banc : touche mono = bascule ; mono actif -> consigne D = consigne G ; toucher la consigne D quitte le mono.
f = d / "smeg_bench_ecu.h"
t = f.read_text()
if "SMEG_BENCH_CLIM_MONO" in t:
    print("mono: deja applique")
else:
    old = "    c[0] = (c[0] & ~0x0cu) | (ac << 2);\n"
    if t.count(old) != 1:
        sys.exit("ancrage mono introuvable dans smeg_bench_ecu.h")
    t = t.replace(old, "    /* SMEG_BENCH_CLIM_MONO */\n"
                       "    if (b1 & 0x10) c[3] ^= 0x40;\n"
                       "    if (b0 & 0x30) c[3] &= ~0x40u;\n"
                       "    if (c[3] & 0x40) c[4] = (c[4] & 0xe0) | (c[3] & 0x1f);\n" + old)
    f.write_text(t)
    print("mono: applique")

# Étape 3 : typage AUTO Soft/Normal/Fast. Émission (ETAT_PUSH_TACT::SetClimCommand @012a26ac) : octet1 b1, octet1 b0,
# octet2 b7 ; retour ETAT_CLIM_AV D0 b1-0 = 0/1/2 (C_BCM_CLIM_STATUS::TypingProcessing @01655edc, 3 = invalide).
def patch_once(name, marker, edits):
    f = d / name
    t = f.read_text()
    if marker in t:
        return "deja applique"
    for old, new in edits:
        if t.count(old) != 1:
            sys.exit("ancrage typage introuvable dans %s : %r" % (name, old[:60]))
        t = t.replace(old, new)
    f.write_text(t)
    return "applique"

print("typage peer:", patch_once("smeg_mcu_peer.h", "SMEG_BENCH_CLIM_TYPING", [
    ("uint8_t clim_push_last[2]; uint16_t clim_edges; /* SMEG_BENCH_CLIM_ECU */",
     "uint8_t clim_push_last[2]; uint16_t clim_edges; /* SMEG_BENCH_CLIM_ECU */\n"
     "    uint8_t clim_push_last2, clim_edges2; /* SMEG_BENCH_CLIM_TYPING: ETAT_PUSH_TACT byte 2 */"),
    ("s->clim_push_last[0] = s->clim_push_last[1] = 0; s->clim_edges = 0;",
     "s->clim_push_last[0] = s->clim_push_last[1] = 0; s->clim_edges = 0;\n"
     "        s->clim_push_last2 = s->clim_edges2 = 0;"),
    ("s->clim_push_last[0]=data[0];s->clim_push_last[1]=data[1];",
     "s->clim_push_last[0]=data[0];s->clim_push_last[1]=data[1];\n"
     "            if(len>=3){s->clim_edges2|=data[2]&~s->clim_push_last2&0x80u;s->clim_push_last2=data[2];}"),
]))
print("typage ecu:", patch_once("smeg_bench_ecu.h", "SMEG_BENCH_CLIM_TYPING", [
    ("    unsigned e = peer->clim_edges, b0 = e >> 8, b1 = e & 0xff;\n"
     "    uint8_t before[7];\n"
     "    peer->clim_edges = 0;\n"
     "    if (!e || !valid || !c) return 0;\n",
     "    unsigned e = peer->clim_edges, b0 = e >> 8, b1 = e & 0xff;\n"
     "    unsigned b2 = peer->clim_edges2; /* SMEG_BENCH_CLIM_TYPING */\n"
     "    uint8_t before[7];\n"
     "    peer->clim_edges = 0; peer->clim_edges2 = 0;\n"
     "    if ((!e && !b2) || !valid || !c) return 0;\n"),
    ("    c[0] = (c[0] & ~0x0cu) | (ac << 2);\n",
     "    c[0] = (c[0] & ~0x0cu) | (ac << 2);\n"
     "    if (b1 & 2) c[0] = (c[0] & ~3u) | 0;   /* Soft */\n"
     "    if (b1 & 1) c[0] = (c[0] & ~3u) | 1;   /* Normal */\n"
     "    if (b2 & 0x80) c[0] = (c[0] & ~3u) | 2; /* Fast */\n"),
]))
