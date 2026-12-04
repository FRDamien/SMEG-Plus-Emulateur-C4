"""Touches : Internet au relâchement court + appui long comodo -> notice mirror (comme Internet long).
Construit C:\\SMEG\\emu\\patches\\c4_complet_2026-12-04b.json (= c4_complet_2026-12-04.json + 3 patchs),
contrôle octets d'origine / chevauchements, puis émule en unicorn le dispatcher KIM sur l'image patchée."""
import json, struct, re, sys
import keystone, capstone, unicorn
from unicorn import ppc_const as P

B = 0x01000000
DEC = r'C:\SMEG\SMEG_PLUS_UPG\NAV\AppBin\f_BigQuick.bin.dec'
SRC = r'C:\SMEG\emu\patches\c4_complet_2026-12-04.json'
OUT = r'C:\SMEG\emu\patches\c4_complet_2026-12-04b.json'
d = open(DEC, 'rb').read()

KIM6, KIM15, DISP = 0x014dc1e0, 0x014dcc58, 0x014dd0ac
SENDKEY, DARKWAKE = 0x014da78c, 0x014da89c
FCT6, FCT9, FCT8 = 0x014db228, 0x014db11c, 0x014db1a4
TAB6, TAB15 = 0x02f478c0, 0x02f47ab0
STUB = 0x02497b0c            # 4 mots libres (do_test_engg_cheat_code, entre KIM-stub 0x02497b00 et le pad 0x02497b1c)
STUB_INTERNET_LONG = 0x02497b00  # existant : li r4,0x64d1 ; li r5,0x48 ; b 0x014dcd74

ks = keystone.Ks(keystone.KS_ARCH_PPC, keystone.KS_MODE_PPC32 | keystone.KS_MODE_BIG_ENDIAN)
md = capstone.Cs(capstone.CS_ARCH_PPC, capstone.CS_MODE_32 | capstone.CS_MODE_BIG_ENDIAN)
asm = lambda s, a: bytes(ks.asm(re.sub(r'(?<![\w])(?:r|cr)(\d+)', r'\1', s), a)[0])
rd = lambda a, n: d[a - B:a - B + n]
w32 = lambda a: struct.unpack('>I', rd(a, 4))[0]

# --- 1. Internet au relâchement : échange des entrées 0x3fd (état 1) et 0x3fe (état 2) de la table KIM_15
e3fd, e3fe = TAB15 + (0x3fd - 0x3d5) * 4, TAB15 + (0x3fe - 0x3d5) * 4
assert (e3fd, e3fe) == (0x02f47b50, 0x02f47b54)
assert (w32(e3fd) + TAB15) & 0xffffffff == 0x014dcf00      # code Internet ('F' -> bureau)
assert (w32(e3fe) + TAB15) & 0xffffffff == 0x014dcd1c      # default (rien)
p_inet = {'addr': hex(e3fd), 'orig': rd(e3fd, 8).hex(), 'new': (rd(e3fe, 4) + rd(e3fd, 4)).hex(),
          'comment': "KIM_15 : Internet au RELÂCHEMENT court (0x3fe, état 2) au lieu de l'APPUI (0x3fd, état 1) ; "
                     "0x3fd -> default. Comme Réglages (0x336). Appui long (1 puis 4) n'ouvre plus Internet. repack/touches_plan.md"}

# --- 2. Comodo long (0x1bb, état 3) -> même envoi que Internet long
STUB_SRC = f"""
 stwu r1, -0x10(r1)
 lwz r30, 0x18(r1)
 stw r28, 0x10(r1)
 b {STUB_INTERNET_LONG:#x}
"""
stub = asm(STUB_SRC, STUB)
assert len(stub) == 16
assert STUB + 16 <= 0x02497b1c
e1bb = TAB6 + (0x1bb - 0x17e) * 4
assert e1bb == 0x02f479b4 and (w32(e1bb) + TAB6) & 0xffffffff == 0x014dc284   # 'I'|0x4000000 -> Drive (ResetTrip)
new_e1bb = struct.pack('>I', (STUB - TAB6) & 0xffffffff)
p_stub = {'addr': hex(STUB), 'orig': rd(STUB, 16).hex(), 'new': stub.hex(),
          'comment': "COMODO-LONG : convertit le cadre KIM_6 (0x10, r30@8 r31@0xc) en cadre KIM_15 (0x20, r28@0x10 r31@0x1c) "
                     "puis b 0x02497b00 (li r4,0x64d1 ; li r5,0x48 ; b 0x014dcd74 = SendKeyEventNoAutoRepeat(kim,0x64d1,0x48,0) ; "
                     "épilogue KIM_15). L'appel se fait donc depuis KIM_15 (FDE exact). repack/touches_plan.md"}
p_tab6 = {'addr': hex(e1bb), 'orig': rd(e1bb, 4).hex(), 'new': new_e1bb.hex(),
          'comment': "KIM_6 : cas 0x1bb (comodo 0x30, état 3 = appui long ; était 'I'|0x4000000 -> Drive/ResetTrip) -> COMODO-LONG 0x02497b0c"}

src = json.load(open(SRC, encoding='utf-8'))
patches = list(src['patches']) + [p_inet, p_tab6, p_stub]

# --- contrôles (comme fusion.py)
spans = []
for p in patches:
    a = int(p['addr'], 16)
    n = len(bytes.fromhex(p['orig']))
    assert rd(a, n).hex() == p['orig'].lower(), ('orig', p['addr'])
    if 'new' in p:
        assert len(bytes.fromhex(p['new'])) == n, ('taille', p['addr'])
    spans.append((a, a + n, p['addr']))
spans.sort()
for (a1, b1, n1), (a2, b2, n2) in zip(spans, spans[1:]):
    assert b1 <= a2, ('chevauchement', n1, n2)
# zone réservée URL de repli (175 car. max) : rien de neuf dedans
for a in (e3fd, e1bb, STUB):
    assert not (0x028899e4 <= a < 0x02889b44)
print(len(patches), "patchs : octets d'origine OK, aucun chevauchement")

# image patchée (pour l'émulation)
img = bytearray(d)
for p in patches:
    a = int(p['addr'], 16) - B
    if 'new' in p:
        nb = bytes.fromhex(p['new'])
    else:
        nb = asm(p['asm'], int(p['addr'], 16))
    img[a:a + len(nb)] = nb

print('\nCOMODO-LONG @%08x' % STUB)
for i in md.disasm(stub, STUB):
    print('  %08x  %s  %s %s' % (i.address, i.bytes.hex(), i.mnemonic, i.op_str))
for i in md.disasm(bytes(img[STUB_INTERNET_LONG - B:STUB_INTERNET_LONG - B + 12]), STUB_INTERNET_LONG):
    print('  %08x  %s  %s %s' % (i.address, i.bytes.hex(), i.mnemonic, i.op_str))
for i in md.disasm(bytes(img[0x014dcd74 - B:0x014dcd8c - B]), 0x014dcd74):
    print('  %08x  %s  %s %s' % (i.address, i.bytes.hex(), i.mnemonic, i.op_str))

# --- émulation
STOP, THIS, SP = 0x10008000, 0x10005000, 0x1000f000
SENT = {28: 0x28282828, 29: 0x29292929, 30: 0x30303030, 31: 0x31313131}


def run(image, cmd):
    mu = unicorn.Uc(unicorn.UC_ARCH_PPC, unicorn.UC_MODE_PPC32 | unicorn.UC_MODE_BIG_ENDIAN)
    size = (len(image) + 0xfffff) & ~0xfffff
    mu.mem_map(B, size)
    mu.mem_write(B, bytes(image))
    mu.mem_map(0x10000000, 0x10000)
    mu.mem_write(STOP, b'\x48\x00\x00\x00')
    ret0 = asm('li r3, 0\n blr', 0)
    for f in (SENDKEY, DARKWAKE, FCT6, FCT9, FCT8):
        mu.mem_write(f, ret0)
    for r, v in SENT.items():
        mu.reg_write(getattr(P, 'UC_PPC_REG_%d' % r), v)
    mu.reg_write(P.UC_PPC_REG_1, SP)
    mu.mem_write(SP, struct.pack('>I', SP + 0x40))    # back-chain de l'appelant
    mu.reg_write(P.UC_PPC_REG_3, THIS)
    mu.reg_write(P.UC_PPC_REG_4, cmd)
    mu.reg_write(P.UC_PPC_REG_LR, STOP)
    calls = []

    def hk(uc, addr, size, ud):
        if addr == SENDKEY:
            r = lambda n: uc.reg_read(getattr(P, 'UC_PPC_REG_%d' % n))
            r1 = r(1); lr = uc.reg_read(P.UC_PPC_REG_LR)
            info = dict(this=r(3) == THIS, dest=hex(r(4)), key=hex(r(5)), flags=hex(r(6)), lr=hex(lr))
            # cohérence du cadre vu par le déroulement (FDE de la fonction qui contient lr)
            if KIM15 <= lr < DISP:   # appel depuis KIM_15 : CFA=r1+0x20, r28@-0x10, r31@-4, LR@+4
                cfa = r1 + 0x20
                rw = lambda a: struct.unpack('>I', uc.mem_read(a, 4))[0]
                info["cadre_KIM15"] = (cfa == SP - 0x10 and rw(cfa - 0x10) == SENT[28] and rw(cfa - 4) == SENT[31]
                                       and rw(cfa + 4) == DISP_RET)
            calls.append(info)
        elif addr in (FCT6, FCT9, FCT8):
            calls.append({'FctCondition': hex(addr)})
        elif addr == DARKWAKE:
            calls.append({'SendDarkWakeUP': True})
    mu.hook_add(unicorn.UC_HOOK_CODE, hk)
    mu.emu_start(DISP, STOP, count=5000)
    ok = (mu.reg_read(P.UC_PPC_REG_PC) == STOP and mu.reg_read(P.UC_PPC_REG_1) == SP and
          all(mu.reg_read(getattr(P, 'UC_PPC_REG_%d' % r)) == v for r, v in SENT.items()))
    return ok, calls


DISP_RET = None
# adresse de retour attendue dans l'appelant du gestionnaire (= après le bctrl du dispatcher) : lue dynamiquement
def find_ret(cmd):
    return 0x014dd180 if 0x17e <= cmd <= 0x1bd else 0x014dd16c


fails = 0
for label, image in (('ORIGINE', d), ('PATCHÉ', img)):
    print('\n==', label)
    for cmd, what in [(0x1b9, 'comodo état1'), (0x1ba, 'comodo état2 (court)'), (0x1bb, 'comodo état3 (long)'),
                      (0x1bc, 'comodo état4'),
                      (0x3fd, 'Internet état1'), (0x3fe, 'Internet état2'), (0x3ff, 'Internet état3'),
                      (0x400, 'Internet état4 (long)'), (0x401, 'Internet état5'),
                      (0x336, 'Réglages état2'), (0x338, 'Réglages état4')]:
        DISP_RET = find_ret(cmd)
        ok, calls = run(image, cmd)
        print('  %-24s %#05x  retour/registres %s  %s' % (what, cmd, 'OK' if ok else 'ÉCHEC', calls))
        fails += not ok
        if label == 'PATCHÉ':
            sk = [c for c in calls if 'dest' in c]
            exp = {0x1ba: [('0x64cf', '0x49', '0x2000000')], 0x1bb: [('0x64d1', '0x48', '0x0')], 0x1bc: [], 0x1b9: [],
                   0x3fd: [], 0x3fe: [('0x64ca', '0x46', '0x0')], 0x3ff: [], 0x400: [('0x64d1', '0x48', '0x0')],
                   0x401: [], 0x336: [('0x64ca', '0x43', '0x0')], 0x338: [('0x64ca', '0x48', '0x0')]}[cmd]
            got = [(c['dest'], c['key'], c['flags']) for c in sk]
            good = got == exp and all(c['this'] for c in sk) and all(c.get('cadre_KIM15', True) for c in sk)
            if not good:
                print('     !!! attendu', exp); fails += 1

print('\nÉCHECS :', fails)
if fails:
    sys.exit(1)
out = {'name': 'C4 complet 2026-12-04b : 2026-12-04 + Internet au relâchement + comodo long -> notice mirror',
       'description': src.get('description', '') + ' ; Internet court au relâchement (appui long = notice seule) ; '
                      'appui long comodo (0x30 état 3) = appui long Internet (drapeau MIRR + notice mirror).',
       'firmware': src.get('firmware'), 'patches': patches}
if '--ecrire' in sys.argv:
    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('écrit ->', OUT)
