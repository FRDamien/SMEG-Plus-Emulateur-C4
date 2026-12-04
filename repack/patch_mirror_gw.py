# -*- coding: utf-8 -*-
"""Mirror : URL construite à l'appui long avec l'IP DNS primaire DHCP (= passerelle du partage BT Android).
Lecture seule : part du .dec d'origine + JSON existants (bt_agressif_mirror_comodo, croix_mirror), vérifie les octets
d'origine, assemble HOOK v3 + BUILD, contrôle les chevauchements, émule en unicorn (assign RÉEL du firmware).
    py -I mirror_gw.py [--json SORTIE.json]
"""
import json, struct, sys, argparse
sys.path.insert(0, r'C:\SMEG\repack')
import patch_mirror as pm  # encodeurs + constantes (lecture seule)

B = 0x01000000
SRC = r'C:\SMEG\SMEG_PLUS_UPG\NAV\AppBin\f_BigQuick.bin.dec'
JSONS = [r'C:\SMEG\emu\patches\bt_agressif_mirror_comodo.json', r'C:\SMEG\emu\patches\croix_mirror.json']
EXTRA_USED = [(0x027fedf4, 4, 'internet auto (futur)'), (0x028899e4, 0x160, 'URL (zone réservée 175 car.)')]

HOOK, HOOK_END = 0x02889f5c, 0x0288a038          # do_test_TFT_available (FDE sans LSDA, CFA r31+0x30)
BUILD, BUILD_END = 0x02889e00, 0x02889f5c        # do_test_Rosace_init (mort, libre)
SYSVAR_GET = 0x003255d8                          # ipcom_sysvar_get(name, buf, &size) (BSP, noyau plat)
GW_FRAME = 0x50                                  # cadre ajouté dans HOOK : tampon wchar_t[32] en r1+8

H = lambda v: pm.hi_lo(v)
def lbz(rd, d, ra): return (34 << 26) | (rd << 21) | (ra << 16) | (d & 0xffff)
def sth(rs, d, ra): return (44 << 26) | (rs << 21) | (ra << 16) | (d & 0xffff)
def bc(bo, bi, src, dst):
    disp = dst - src; assert -0x8000 <= disp < 0x8000 and disp % 4 == 0
    return (16 << 26) | (bo << 21) | (bi << 16) | (disp & 0xfffc)
COND = {'beq': (12, 30), 'bne': (4, 30), 'blt': (12, 28), 'bgt': (12, 29), 'bge': (4, 28)}   # cr7
BEQLR_CR7 = (19 << 26) | (12 << 21) | (30 << 16) | (16 << 1)


def asm(prog, base):
    labels, flat = {}, []
    for it in prog:
        if isinstance(it, tuple) and it[0] == 'label':
            labels[it[1]] = base + 4 * len(flat)
        elif isinstance(it, (bytes, bytearray)):
            assert len(it) % 4 == 0
            flat += [struct.unpack('>I', it[i:i + 4])[0] for i in range(0, len(it), 4)]
        else:
            flat.append(it)
    out = []
    for i, it in enumerate(flat):
        a = base + 4 * i
        if isinstance(it, tuple):
            k, t = it
            dst = labels[t] if isinstance(t, str) else t
            if k == 'b': out.append(pm.b(a, dst))
            elif k == 'bl': out.append(pm.b(a, dst, link=True))
            elif k == 'addr_hi': out.append(pm.lis(t[1], H(labels[t[0]])[0]))
            else: out.append(bc(*COND[k], a, dst))
        else:
            out.append(it)
    return pm.words(out), labels


def build_build():
    """BUILD(r3 = tampon wchar_t[32]) -> r4 = URL à donner à operator= (tampon rempli, ou URL fixe de repli)."""
    sh, sl = H(SYSVAR_GET)
    uh, ul = H(pm.URL_ADDR)
    # adresses des constantes : connues après une 1re passe
    def prog(cst):
        nh, nl = H(cst['NAME']); ph, pl = H(cst['PFX']); xh, xl = H(cst['SFX'])
        return [
            0x9421ffd0, pm.MFLR_R0, 0x90010034, 0x93e1002c,           # stwu r1,-0x30 ; mflr ; stw r0,0x34 ; stw r31,0x2c
            pm.mr(31, 3),                                             # r31 = tampon wchar_t
            pm.li(0, 16), pm.stw(0, 0x18, 1),                         # taille = 16 (ASCII en r1+8..r1+0x17)
            pm.lis(3, nh), pm.addi(3, 3, nl), pm.addi(4, 1, 8), pm.addi(5, 1, 0x18),
            pm.lis(9, sh), pm.addi(9, 9, sl), pm.mtctr(9), pm.BCTRL,  # ipcom_sysvar_get("ipdnsc.primaryns", buf, &16)
            pm.cmpwi(7, 3, 0), ('beq', 'repli'),                      # absente ou >= 16 car. -> repli
            pm.addi(10, 1, 8), pm.li(11, 0), pm.li(12, 0),            # p, points, longueur
            ('label', 'v'),
            lbz(9, 0, 10), pm.cmpwi(7, 9, 0), ('beq', 'vfin'),
            pm.addi(10, 10, 1), pm.addi(12, 12, 1),
            pm.cmpwi(7, 9, 0x2e), ('bne', 'chiffre'),
            pm.addi(11, 11, 1), ('b', 'v'),
            ('label', 'chiffre'),
            pm.addi(9, 9, -0x30), pm.cmplwi(7, 9, 9), ('bgt', 'repli'), ('b', 'v'),   # (r0 interdit : addi rA=0 = li)
            ('label', 'vfin'),
            pm.cmpwi(7, 11, 3), ('bne', 'repli'), pm.cmpwi(7, 12, 7), ('blt', 'repli'),
            pm.mr(9, 31),
            pm.lis(10, ph), pm.addi(10, 10, pl), ('bl', 'w'),         # L"http://"
            pm.addi(10, 1, 8), ('bl', 'w'),                           # L"a.b.c.d"
            pm.lis(10, xh), pm.addi(10, 10, xl), ('bl', 'w'),         # L":8080/"
            pm.li(0, 0), sth(0, 0, 9),                                # NUL
            pm.mr(4, 31), ('b', 'fin'),
            ('label', 'repli'),
            pm.lis(4, uh), pm.addi(4, 4, ul),                         # URL fixe actuelle (0x028899e4)
            ('label', 'fin'),
            pm.lwz(11, 0, 1), pm.lwz(0, 4, 11), pm.MTLR_R0, pm.lwz(31, -4, 11), pm.mr(1, 11), 0x4e800020,
            ('label', 'w'),                                           # w : ASCII r10 -> UTF-16BE r9 (sans NUL)
            lbz(0, 0, 10), pm.cmpwi(7, 0, 0), BEQLR_CR7,
            sth(0, 0, 9), pm.addi(10, 10, 1), pm.addi(9, 9, 2), ('b', 'w'),
            ('label', 'NAME'), b'ipdnsc.primaryns\0\0\0\0',
            ('label', 'PFX'), b'http://\0',
            ('label', 'SFX'), b':8080/\0\0',
        ]
    _, lab = asm(prog({'NAME': 0, 'PFX': 0, 'SFX': 0}), BUILD)
    code, lab2 = asm(prog(lab), BUILD)
    assert lab2 == lab and BUILD + len(code) <= BUILD_END
    return code, lab


def build_hook():
    fh, fl = H(pm.FLAG)
    prog = [0x9421ffd0, pm.MFLR_R0, 0x90010034, 0x93e1002c, 0x7c3f0b78,      # = prologue du FDE de la zone
            pm.stw(3, 8, 31), pm.stw(4, 0xc, 31),
            pm.lis(9, fh), pm.lwz(0, fl, 9), pm.lis(11, pm.MAGIC >> 16), pm.ori(11, 11, pm.MAGIC & 0xffff),
            pm.cmpw(7, 0, 11), ('bne', 'out'),
            pm.lwz(0, 0x18, 4), pm.cmplwi(7, 0, 8), pm.addi(9, 4, 4), ('blt', 'court'), pm.lwz(9, 4, 4),
            ('label', 'court'),
            pm.lwz(0, 0, 9), pm.lis(11, 0x0071), pm.ori(11, 11, 0x0072), pm.cmpw(7, 0, 11), ('bne', 'out'),
            pm.lwz(0, 4, 9), pm.lis(11, 0x0063), pm.ori(11, 11, 0x003a), pm.cmpw(7, 0, 11), ('bne', 'out'),
            pm.stwu(1, -GW_FRAME, 1), pm.addi(3, 1, 8), ('bl', BUILD),      # r4 = URL (tampon ou repli)
            pm.lwz(3, 0xc, 31)] + pm.call(pm.WSTR_ASSIGN) + [              # operator=(url, r4)
            pm.addi(1, 1, GW_FRAME),
            ('label', 'out'),
            pm.lwz(3, 8, 31), pm.lwz(4, 0xc, 31),
            pm.lwz(11, 0, 1), pm.lwz(0, 4, 11), pm.MTLR_R0, pm.lwz(31, -4, 11), pm.mr(1, 11),
            0x9421ffe0, ('b', pm.LOADURL + 4)]
    code, _ = asm(prog, HOOK)
    assert HOOK + len(code) <= HOOK_END
    return code


def load_json_patches():
    out = []
    for j in JSONS:
        for p in json.load(open(j, encoding='utf-8'))['patches']:
            a = int(p['addr'], 16)
            if 'new' in p:
                out.append((a, bytes.fromhex(p['orig']), bytes.fromhex(p['new']), j))
            else:   # entrées 'asm' du paquet BT
                import keystone
                ks = keystone.Ks(keystone.KS_ARCH_PPC, keystone.KS_MODE_PPC32 | keystone.KS_MODE_BIG_ENDIAN)
                enc, _ = ks.asm(p['asm'].replace('r9', '9').replace('r0', '0'), a)
                out.append((a, bytes.fromhex(p['orig']), bytes(enc), j))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--json'); a = ap.parse_args()
    orig = open(SRC, 'rb').read()
    assert len(orig) == pm.SRC_SIZE
    base = load_json_patches()
    img = bytearray(orig)
    ok = True
    for addr, o, n, j in base:
        cur = orig[addr - B:addr - B + len(o)]
        if cur != o:
            print('ERREUR orig JSON 0x%08x' % addr); ok = False
        img[addr - B:addr - B + len(n)] = n
    hook = build_hook()
    build, lab = build_build()
    new = [(HOOK, hook, 'HOOK v3 : si drapeau et "qrc:" -> BUILD -> operator=(url, r4)'),
           (BUILD, build, 'BUILD : ipcom_sysvar_get("ipdnsc.primaryns") -> L"http://a.b.c.d:8080/" ; sinon URL fixe')]
    # octets d'origine (dans le .dec d'ORIGINE) + chevauchements
    spec = []
    for addr, code, why in new:
        o = orig[addr - B:addr - B + len(code)]
        # HOOK remplace l'ancien HOOK du JSON mirror : l'orig de référence est celle du .dec d'origine
        print('0x%08x : %d o, orig %s...' % (addr, len(code), o[:16].hex()))
        spec.append({'addr': '0x%08x' % addr, 'orig': o.hex(), 'new': code.hex(), 'comment': why})
    assert orig[HOOK - B:HOOK - B + len(pm.ORIG[pm.HOOK])] == pm.ORIG[pm.HOOK], 'orig HOOK'
    assert orig[BUILD - B:BUILD - B + 4] == bytes.fromhex('9421feb0'), 'prologue Rosace_init'
    used = [(a, a + len(n), j) for a, o, n, j in base if a != HOOK] + [(a, a + l, w) for a, l, w in EXTRA_USED]
    for addr, code, why in new:
        for u, v, w in used:
            if addr < v and u < addr + len(code):
                print('ERREUR chevauchement 0x%08x avec 0x%08x (%s)' % (addr, u, w)); ok = False
    # ancien HOOK (JSON mirror) remplacé entièrement : vérifier qu'il ne dépasse pas le nouveau
    old = [n for a, o, n, j in base if a == HOOK][0]
    print('ancien HOOK %d o, nouveau %d o (reste de l\'ancien recouvert : %s)' % (len(old), len(hook), len(hook) >= len(old)))
    for addr, code, _ in new:
        img[addr - B:addr - B + len(code)] = code
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_PPC, capstone.CS_MODE_32 | capstone.CS_MODE_BIG_ENDIAN)
    for addr, code, why in new:
        print('-- 0x%08x %s' % (addr, why))
        lim = lab['NAME'] - BUILD if addr == BUILD else len(code)
        for i in range(0, lim, 4):
            ins = next(md.disasm(code[i:i + 4], addr + i), None)
            print('   %08x  %s  %s' % (addr + i, code[i:i + 4].hex(), (ins.mnemonic + ' ' + ins.op_str) if ins else '??'))
        if addr == BUILD:
            print('   %08x  constantes %s' % (lab['NAME'], code[lim:]))
    ok &= emulate(img)
    print('RÉSULTAT :', 'OK' if ok else 'ÉCHEC')
    if a.json and ok:
        json.dump({'name': 'mirror_gateway', 'description': 'Remplace le HOOK de patch_mirror (0x02889f5c) ; '
                   'ajoute BUILD 0x02889e00. À fusionner APRÈS le JSON mirror (même adresse HOOK : retirer '
                   'l\'entrée HOOK de l\'ancien JSON). Voir repack/mirror_gateway_plan.md',
                   'patches': spec}, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('écrit', a.json)
    return 0 if ok else 1


def emulate(img):
    from unicorn import Uc, UC_ARCH_PPC, UC_MODE_PPC32, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED
    from unicorn import ppc_const as P
    R = lambda n: getattr(P, 'UC_PPC_REG_%d' % n)
    SP, OBJ, HEAP, SENT = 0x10080000, 0x10010000, 0x10040000, 0x0100de00
    fails = []
    rd32 = lambda mu, a: struct.unpack('>I', bytes(mu.mem_read(a, 4)))[0]
    wr32 = lambda mu, a, v: mu.mem_write(a, struct.pack('>I', v & 0xffffffff))
    def cstr(mu, p):
        s = b''
        while True:
            c = bytes(mu.mem_read(p + len(s), 1))
            if c == b'\0': return s
            s += c
    def wstr(mu, p):
        s = b''
        while True:
            c = bytes(mu.mem_read(p + len(s), 2))
            if c == b'\0\0': return s.decode('utf-16-be')
            s += c
    fixed = wstr_from_img(img, pm.URL_ADDR)
    print('[E] URL de repli présente dans l\'image : %r' % fixed)

    def mkws(mu, ws, txt, data_p):
        raw = txt.encode('utf-16-be') + b'\0\0'
        res = 7 if len(txt) < 8 else (len(txt) | 0xf)
        wr32(mu, ws, ws + 4)
        if res >= 8:
            mu.mem_write(data_p, raw); wr32(mu, ws + 4, data_p)
        else:
            mu.mem_write(ws + 4, raw)
        wr32(mu, ws + 0x14, len(txt)); wr32(mu, ws + 0x18, res)
    def rdws(mu, ws):
        return wstr(mu, rd32(mu, ws + 4) if rd32(mu, ws + 0x18) >= 8 else ws + 4)

    cases = [('10.72.26.1', 'http://10.72.26.1:8080/'), ('192.168.44.1', 'http://192.168.44.1:8080/'),
             ('172.16.255.254', 'http://172.16.255.254:8080/'), ('10.72.26.198', 'http://10.72.26.198:8080/'),
             (None, fixed), ('', fixed), ('1.2.3', fixed), ('fe80::1', fixed), ('1234.5678.9012.3456', fixed),
             ('10.0.0.1x', fixed)]
    runs = [(pm.MAGIC, 'qrc:/UserGuide/index_FR.html', v, w) for v, w in cases] + \
           [(pm.MAGIC, 'qrc:/a', '10.72.26.1', 'http://10.72.26.1:8080/'),
            (0, 'qrc:/UserGuide/index_FR.html', '10.72.26.1', 'qrc:/UserGuide/index_FR.html'),
            (pm.MAGIC, 'http://portail/', '10.72.26.1', 'http://portail/')]
    for flag, start, sysv, want in runs:
        mu = Uc(UC_ARCH_PPC, UC_MODE_PPC32 | UC_MODE_BIG_ENDIAN)
        mu.mem_map(B, 0x02800000); mu.mem_write(B, bytes(img))
        mu.mem_map(0x10000000, 0x100000)
        mu.mem_map(0x00200000, 0x00e00000)       # BSP : on attrape les appels
        for n in range(13, 32): mu.reg_write(R(n), 0x13130000 + n)
        wr32(mu, pm.FLAG, flag)
        ws, data_p = HEAP, HEAP + 0x100
        mkws(mu, ws, start, data_p)
        mu.reg_write(R(1), SP); mu.reg_write(R(3), OBJ); mu.reg_write(R(4), ws)
        mu.reg_write(P.UC_PPC_REG_LR, SENT)
        heap = [HEAP + 0x1000]; log = []; unknown = []
        def sysvar_get(u):   # sémantique de ipcom_sysvar_get (désassemblée @0x325330)
            name = cstr(u, u.reg_read(R(3))); buf = u.reg_read(R(4)); szp = u.reg_read(R(5))
            log.append(('sysvar_get', name, rd32(u, szp)))
            if sysv is None or name != b'ipdnsc.primaryns':
                u.reg_write(R(3), 0); return
            v = sysv.encode()
            if rd32(u, szp) >= len(v) + 1:
                u.mem_write(buf, v + b'\0'); wr32(u, szp, len(v)); u.reg_write(R(3), buf)
            else:
                wr32(u, szp, len(v) + 1); u.reg_write(R(3), 0)
        def hk(uc, addr, size, ud):
            if addr == SYSVAR_GET:
                sysvar_get(uc); uc.reg_write(P.UC_PPC_REG_PC, uc.reg_read(P.UC_PPC_REG_LR)); return
            if addr == pm.WSTR_ASSIGN:
                log.append(('assign', uc.reg_read(R(3)), wstr(uc, uc.reg_read(R(4))), uc.reg_read(R(1))))
            if addr < B and addr != SENT:
                # malloc/operator new appelés par l'assign réel : petit allocateur
                if addr in (0x00272f34, 0x0029c088, 0x0029c0a8):   # malloc, new[] nothrow, operator new
                    n = uc.reg_read(R(3)); p = heap[0]; heap[0] += (n + 15) & ~15
                    uc.reg_write(R(3), p); log.append(('alloc', n))
                elif addr in (0x00272bd8, 0x0029b1e8, 0x0029b1c8):
                    log.append(('free',))
                else:
                    unknown.append(hex(addr))
                uc.reg_write(P.UC_PPC_REG_PC, uc.reg_read(P.UC_PPC_REG_LR))
            if addr == pm.LOADURL + 4:
                uc.emu_stop()
        mu.hook_add(UC_HOOK_CODE, hk)
        try:
            mu.emu_start(pm.LOADURL, 0xffffffff, count=20000)
        except Exception as e:
            unknown.append('exception %s pc=%#x' % (e, mu.reg_read(P.UC_PPC_REG_PC)))
        res = rdws(mu, ws)
        frame_ok = (mu.reg_read(P.UC_PPC_REG_PC) == pm.LOADURL + 4 and mu.reg_read(R(1)) == SP - 0x20
                    and rd32(mu, SP - 0x20) == SP and mu.reg_read(R(3)) == OBJ and mu.reg_read(R(4)) == ws
                    and mu.reg_read(P.UC_PPC_REG_LR) == SENT
                    and all(mu.reg_read(R(n)) == 0x13130000 + n for n in range(13, 32)))
        size_ok = rd32(mu, ws + 0x14) == len(res)
        good = res == want and frame_ok and size_ok and not unknown
        print(('  OK    ' if good else '  ÉCHEC ') + 'drapeau=%08x url=%-30s primaryns=%-22r -> %r (taille %d, cap %#x)%s%s'
              % (flag, start, sysv, res, rd32(mu, ws + 0x14), rd32(mu, ws + 0x18),
                 '' if frame_ok else ' CADRE/REGISTRES KO', (' inconnus=%s' % unknown) if unknown else ''))
        if not good: fails.append(start)
    return not fails


def wstr_from_img(img, a):
    s = b''
    while img[a - B + len(s):a - B + len(s) + 2] != b'\0\0':
        s += img[a - B + len(s):a - B + len(s) + 2]
    return s.decode('utf-16-be')


if __name__ == '__main__':
    sys.exit(main())
