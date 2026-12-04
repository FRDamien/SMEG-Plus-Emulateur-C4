#!/usr/bin/env py
# -*- coding: utf-8 -*-
"""patchlab -- prévisualiser un patch SMEG+ dans l'émulateur avant de l'injecter.

    py patchlab.py patches/exemple.json            # vérifie + exécute + rapport HTML
    py patchlab.py patches/exemple.json --open     # idem, ouvre le rapport
    py patchlab.py patches/exemple.json --trace    # trace instruction par instruction

Le patch (JSON) décrit :
  - "patches"   : modifications d'octets (adresse, octets d'origine attendus, nouveaux
                  octets en hexa "new" OU en assembleur "asm") ;
  - "scenarios" : appels de fonctions à exécuter AVANT et APRÈS patch, avec l'état
                  mémoire à préparer (objets, valeurs) et des stubs éventuels.

Rien n'est écrit dans le firmware : le patch n'est appliqué qu'en mémoire émulée.
Ce n'est PAS une garantie du comportement dans la voiture (pas d'OS, pas de matériel).
"""
import argparse
import bisect
import datetime
import html
import json
import os
import re
import sys
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import smegemu as se  # noqa: E402

try:
    import capstone
except ImportError:
    capstone = None
try:
    import keystone
except ImportError:
    keystone = None


# ---------------------------------------------------------------- assemblage
def assemble(src, addr):
    """Assemble du PPC32 BE à `addr`. Accepte r3/cr7 ou 3/7 ; séparateurs ';' ou retour ligne."""
    if keystone is None:
        raise RuntimeError('keystone absent : py -m pip install keystone-engine, ou utiliser "new" (hexa)')
    if isinstance(src, list):
        src = '\n'.join(src)
    src = re.sub(r'\b[rf](\d{1,2})\b', r'\1', src)          # r3 -> 3, f1 -> 1
    src = re.sub(r'\bcr(\d)\b', r'\1', src)                  # cr7 -> 7
    ks = keystone.Ks(keystone.KS_ARCH_PPC, keystone.KS_MODE_PPC32 | keystone.KS_MODE_BIG_ENDIAN)
    enc, _ = ks.asm(src.replace(';', '\n'), addr)
    if not enc:
        raise ValueError('assemblage vide : %r' % src)
    return bytes(enc)


def hexbytes(s):
    return bytes.fromhex(re.sub(r'[\s:_]', '', s))


# ---------------------------------------------------------------- contexte firmware
class Firmware:
    def __init__(self, binpath=se.DEF_BIN, sympath=se.DEF_SYM):
        self.binpath = binpath
        self.data = open(binpath, 'rb').read()
        self.syms = se.Symbols()
        self.syms.load_nm(sympath)
        self.func_starts = sorted(a for a in self.syms.by_addr if a >= se.APP_BASE)
        self.md = None
        if capstone:
            self.md = capstone.Cs(capstone.CS_ARCH_PPC,
                                  capstone.CS_MODE_32 | capstone.CS_MODE_BIG_ENDIAN)

    def file_bytes(self, addr, n):
        off = addr - se.APP_BASE
        if off < 0 or off + n > len(self.data):
            return None
        return self.data[off:off + n]

    def func_containing(self, addr):
        i = bisect.bisect_right(self.func_starts, addr) - 1
        if i < 0:
            return None, None, None
        start = self.func_starts[i]
        end = self.func_starts[i + 1] if i + 1 < len(self.func_starts) else None
        return start, end, self.syms.by_addr[start]

    def demangled(self, name):
        return se.demangle_name(name) if name else '?'

    def disasm(self, code, addr):
        """Liste (addr, hex, texte, valide)."""
        out = []
        for i in range(0, len(code) - len(code) % 4, 4):
            w = code[i:i + 4]
            ins = next(self.md.disasm(w, addr + i), None) if self.md else None
            if ins:
                out.append((addr + i, w.hex(), '%s %s' % (ins.mnemonic, ins.op_str), True))
            else:
                out.append((addr + i, w.hex(), '.long 0x%s' % w.hex(), False))
        return out


BRANCH_RE = re.compile(r'^(b|bl|ba|bla|b[a-z]*)\s.*?(0x[0-9a-f]+)$')


# ---------------------------------------------------------------- vérifications statiques
def load_patch(path, fw):
    spec = json.load(open(path, encoding='utf-8'))
    items = []
    for i, p in enumerate(spec.get('patches', [])):
        addr = p['addr'] if isinstance(p['addr'], int) else None
        if addr is None:
            try:
                addr = int(p['addr'], 16)
            except ValueError:
                addr = fw.syms.resolve(p['addr'])[0]
        addr += int(str(p.get('offset', 0)), 0)
        if 'asm' in p:
            new = assemble(p['asm'], addr)
        else:
            new = hexbytes(p['new'])
        orig = hexbytes(p['orig']) if p.get('orig') else None
        items.append({'idx': i, 'addr': addr, 'new': new, 'orig': orig,
                      'comment': p.get('comment', ''), 'src': p.get('asm') or p.get('new')})
    return spec, items


def check_patches(fw, items):
    """Renvoie (liste de constats, ok_global). Constat = (niveau, patch_idx|None, message)."""
    res = []
    for it in items:
        a, new, orig, k = it['addr'], it['new'], it['orig'], it['idx']
        cur = fw.file_bytes(a, len(new))
        it['cur'] = cur
        if a % 4:
            res.append(('ERREUR', k, 'adresse 0x%08x non alignée sur 4 octets' % a))
        if len(new) % 4:
            res.append(('ERREUR', k, 'longueur %d non multiple de 4' % len(new)))
        if cur is None:
            res.append(('ERREUR', k, 'hors du fichier f_BigQuick (zone BSS ou hors binaire)'))
            continue
        if orig is None:
            res.append(('AVERTISSEMENT', k, 'pas d\'octets "orig" : impossible de vérifier la version '
                        'du firmware (actuels : %s)' % cur.hex()))
        elif len(orig) != len(new):
            res.append(('ERREUR', k, '"orig" (%d o) et "new" (%d o) de tailles différentes'
                        % (len(orig), len(new))))
        elif orig != cur:
            res.append(('ERREUR', k, 'octets d\'origine différents : attendu %s, trouvé %s -> mauvaise '
                        'version de firmware ou mauvaise adresse' % (orig.hex(), cur.hex())))
        else:
            res.append(('OK', k, 'octets d\'origine conformes (%s)' % orig.hex()))
        if cur == new:
            res.append(('AVERTISSEMENT', k, 'le patch ne change rien (octets déjà identiques)'))
        start, end, name = fw.func_containing(a)
        it['func'] = (start, end, name)
        if name:
            res.append(('INFO', k, 'dans %s +0x%x (offset fichier 0x%07x)'
                        % (fw.demangled(name), a - start, a - se.APP_BASE)))
            if end and a + len(new) > end:
                res.append(('ERREUR', k, 'déborde sur la fonction suivante (%s @ %08x)'
                            % (fw.demangled(fw.syms.by_addr[end]), end)))
        for (ia, _h, txt, valid) in fw.disasm(new, a):
            if not valid:
                res.append(('ERREUR', k, 'instruction invalide à %08x : %s' % (ia, txt)))
                continue
            m = BRANCH_RE.match(txt)
            if m and txt.split()[0] not in ('blr', 'bctr', 'bctrl', 'blrl'):
                tgt = int(m.group(2), 16)
                if not (se.APP_BASE <= tgt < fw.func_starts[-1] + 0x100000) and tgt >= se.KERNEL_END:
                    res.append(('ERREUR', k, 'branchement %08x vers %08x hors de l\'application' % (ia, tgt)))
                elif tgt in fw.syms.by_addr:
                    res.append(('INFO', k, 'branchement %08x -> %s' % (ia, fw.demangled(fw.syms.by_addr[tgt]))))
                elif name and start <= tgt < (end or tgt + 1):
                    res.append(('INFO', k, 'branchement %08x -> interne à la fonction (+0x%x)' % (ia, tgt - start)))
                else:
                    res.append(('AVERTISSEMENT', k, 'branchement %08x vers %08x : ni début de fonction ni '
                                'interne' % (ia, tgt)))
    spans = sorted((it['addr'], it['addr'] + len(it['new']), it['idx']) for it in items)
    for (a1, e1, k1), (a2, _e2, k2) in zip(spans, spans[1:]):
        if a2 < e1:
            res.append(('ERREUR', None, 'patchs %d et %d se chevauchent' % (k1, k2)))
    ok = not any(lv == 'ERREUR' for lv, _, _ in res)
    return res, ok


# ---------------------------------------------------------------- exécution
SET_RE = re.compile(r'^(?:(\w+)\s*\+\s*)?(0x[0-9a-fA-F]+|\d+)$')


def run_scenario(fw, sc, items, patched, trace=False):
    emu = se.SmegEmu(trace=trace, verbose=False, automap=sc.get('automap', True))
    if patched:
        for it in items:
            emu.write(it['addr'], it['new'])
    objs, bufs = {}, []

    def arg(s):
        if isinstance(s, int):
            return se.u32(s)
        if s.startswith('obj:'):
            _, nm, size = s.split(':')
            a = emu.alloc(int(size, 0))
            emu.write(a, b'\0' * int(size, 0))
            objs[nm] = a
            return a
        return se.parse_arg(emu, s, bufs)

    args = [arg(s) for s in sc.get('args', [])]
    for key, val in sc.get('set', {}).items():
        m = SET_RE.match(key.replace(' ', ''))
        if not m:
            raise ValueError('clé "set" invalide : %s (format nom+0xOFF ou 0xADRESSE)' % key)
        base = objs[m.group(1)] if m.group(1) else 0
        a = base + int(m.group(2), 0)
        kind, _, v = val.partition(':') if ':' in str(val) else ('u32', '', str(val))
        if kind == 'hex':
            emu.write(a, hexbytes(v))
        elif kind == 'str':
            emu.write(a, v.encode('latin-1') + b'\0')
        else:
            n = {'u8': 1, 'u16': 2, 'u32': 4}[kind]
            emu.write(a, (int(v, 0) & ((1 << 8 * n) - 1)).to_bytes(n, 'big'))
    for nm, ret in sc.get('stubs', {}).items():
        try:
            nm = fw.syms.resolve(nm)[1]
        except KeyError:
            pass
        emu.stub(nm, int(str(ret), 0))

    # chemin d'exécution (entrées de fonctions) + passages sur les zones patchées
    path, hits = [], {it['idx']: 0 for it in items}
    starts = fw.syms.by_addr
    patched_addrs = {}
    for it in items:
        for o in range(0, len(it['new']), 4):
            patched_addrs[it['addr'] + o] = it['idx']

    def hook(uc, addr, size, _):
        if addr in starts and len(path) < 400:
            nm = fw.demangled(starts[addr])
            if not path or path[-1][0] != nm:
                path.append([nm, 1])
            else:
                path[-1][1] += 1
        k = patched_addrs.get(addr)
        if k is not None:
            hits[k] += 1
    emu.uc.hook_add(se.UC_HOOK_CODE, hook, begin=se.APP_BASE, end=se.APP_END - 1)

    func = sc['call']
    out = {'ret': None, 'ok': False, 'error': None}
    try:
        out['ret'] = emu.call(func, args, limit=int(sc.get('limit', 2_000_000)), abi_check=True)
        out['ok'] = True
    except (se.StopEmu, KeyError, ValueError) as e:
        out['error'] = str(e)
    out.update({
        'icount': emu.icount,
        'calls': [(n or '?', [se.u32(x) for x in a[:4]], se.u32(r)) for (_ad, n, a, r, _lr) in emu.calls],
        'faults': [str(f) for f in emu.faults],
        'path': path,
        'abi': list(getattr(emu, 'abi_violations', [])),
        'hits': hits,
        'objs': {k: emu.read(v, 0x40).hex() for k, v in objs.items()},
    })
    return out


def compare(o, p, expect=None):
    """Verdict lisible d'une paire (origine, patché)."""
    notes = []
    if p['ok'] and p['abi'] and not o['abi']:
        verdict = ('danger', "CONVENTION D'APPEL VIOLÉE par le patch (pile/registres) : l'appelant plantera")
        notes.extend(p['abi'][:4])
    elif o['ok'] and not p['ok']:
        verdict = ('danger', 'PLANTAGE INTRODUIT par le patch')
    elif not o['ok'] and not p['ok']:
        verdict = ('warn', 'échec avant ET après patch (scénario à compléter : stubs, objets)')
    elif not o['ok'] and p['ok']:
        verdict = ('warn', 'l\'origine échoue, le patché aboutit : vérifier le scénario')
    elif o['ret'] != p['ret']:
        verdict = ('change', 'résultat modifié : 0x%x -> 0x%x' % (o['ret'], p['ret']))
    elif [c[0] for c in o['calls']] != [c[0] for c in p['calls']] or o['path'] != p['path']:
        verdict = ('change', 'même résultat, chemin d\'exécution différent')
    else:
        verdict = ('same', 'aucune différence observable')
    if p['ok'] and sum(p['hits'].values()) == 0:
        notes.append('le code patché n\'a PAS été exécuté dans ce scénario')
    if expect is not None and p['ok']:
        exp = int(str(expect), 0)
        if se.u32(exp) == p['ret']:
            notes.append('attendu 0x%x : OK' % exp)
        else:
            notes.append('attendu 0x%x, obtenu 0x%x : ÉCART' % (exp, p['ret']))
            if verdict[0] != 'danger':
                verdict = ('danger', verdict[1] + " — ne correspond pas à l'attendu")
    return verdict, notes


# ---------------------------------------------------------------- rapport HTML
CSS = """
:root{--bg:#f6f7f9;--card:#fff;--ink:#1b1f24;--mute:#5b6470;--line:#dde1e6;--code:#f0f2f5;
--ok:#1f7a3d;--okbg:#e6f4ea;--warn:#8a5a00;--warnbg:#fff4d6;--bad:#b42318;--badbg:#fde8e6;
--chg:#1d4ed8;--chgbg:#e7efff;--del:#fde8e6;--add:#e6f4ea}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#0f1216;--card:#171b21;--ink:#e6e9ed;
--mute:#9aa4b0;--line:#2a313a;--code:#1e242c;--ok:#5cc97f;--okbg:#14301f;--warn:#e0b04a;--warnbg:#33290f;
--bad:#ff7b6e;--badbg:#3a1714;--chg:#7aa7ff;--chgbg:#16233f;--del:#3a1714;--add:#14301f}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1180px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:32px 0 10px}h3{font-size:15px;margin:0 0 8px}
.sub{color:var(--mute);font-size:13px}
.banner{border:1px solid var(--warn);background:var(--warnbg);color:var(--ink);border-radius:8px;
padding:10px 14px;margin:16px 0;font-size:13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:10px 0}
.pill{display:inline-block;border-radius:99px;padding:2px 10px;font-size:12px;font-weight:600}
.OK,.same{color:var(--ok);background:var(--okbg)}.INFO{color:var(--mute);background:var(--code)}
.AVERTISSEMENT,.warn{color:var(--warn);background:var(--warnbg)}
.ERREUR,.danger{color:var(--bad);background:var(--badbg)}.change{color:var(--chg);background:var(--chgbg)}
table{border-collapse:collapse;width:100%;font-size:13px}td,th{text-align:left;padding:4px 8px;
border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--mute);font-weight:600}
code,.mono{font:12.5px/1.45 ui-monospace,Consolas,"Cascadia Mono",monospace}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media (max-width:760px){.grid2{grid-template-columns:1fr}}
.dis{background:var(--code);border-radius:8px;padding:8px;overflow-x:auto}
.dis div{white-space:pre}.dis .d{background:var(--del)}.dis .a{background:var(--add)}
.kv{display:grid;grid-template-columns:max-content 1fr;gap:2px 12px;font-size:13px}
.kv b{color:var(--mute);font-weight:600}
.path{font-size:12.5px;max-height:220px;overflow:auto;background:var(--code);border-radius:8px;padding:8px}
details summary{cursor:pointer;color:var(--mute);font-size:13px;margin-top:8px}
.big{font-size:20px;font-weight:700}
"""


def e(s):
    return html.escape(str(s))


def dis_block(fw, items, it, cls):
    a, n = it['addr'], len(it['new'])
    start, end, _ = it.get('func') or (None, None, None)
    lo = max(start or a - 32, a - 32)
    hi = a + n + 32
    if end:
        hi = min(hi, end)
    before = fw.file_bytes(lo, hi - lo) or b''
    after = bytearray(before)
    after[a - lo:a - lo + n] = it['new']
    rows = []
    src = before if cls == 'd' else bytes(after)
    for (ia, h, txt, _v) in fw.disasm(src, lo):
        mark = cls if a <= ia < a + n else ''
        sym = fw.syms.by_addr.get(ia)
        if sym:
            rows.append('<div class="sub">%s:</div>' % e(fw.demangled(sym)))
        rows.append('<div class="%s">%08x  %s  %s</div>' % (mark, ia, h, e(txt)))
    return '<div class="dis mono">%s</div>' % ''.join(rows)


def run_card(title, r):
    status = ('<span class="pill OK">terminé</span>' if r['ok']
              else '<span class="pill ERREUR">échec</span>')
    ret = '0x%x (%d)' % (r['ret'], se.s32(r['ret'])) if r['ret'] is not None else '—'
    calls = ''.join('<tr><td class="mono">%s</td><td class="mono">%s</td><td class="mono">0x%x</td></tr>'
                    % (e(n), ' '.join('%x' % x for x in a), rv) for n, a, rv in r['calls'][:60])
    path = ' → '.join('%s%s' % (e(n), ' ×%d' % c if c > 1 else '') for n, c in r['path'])
    hits = sum(r['hits'].values())
    return f"""<div class="card"><h3>{e(title)} {status}</h3>
<div class="kv"><b>retour r3</b><span class="mono big">{ret}</span>
<b>instructions</b><span>{r['icount']:,}</span>
<b>code patché exécuté</b><span>{hits} fois</span>
<b>appels système</b><span>{len(r['calls'])}</span>
{'<b>convention d’appel</b><span class="mono" style="color:var(--bad)">%s</span>' % e('; '.join(r['abi'][:4])) if r.get('abi') else ''}
{'<b>erreur</b><span class="mono">%s</span>' % e(r['error']) if r['error'] else ''}
{'<b>défauts mémoire</b><span class="mono">%s</span>' % e('; '.join(r['faults'][:5])) if r['faults'] else ''}
</div>
<details><summary>chemin d'exécution ({len(r['path'])} fonctions)</summary><div class="path mono">{path or '—'}</div></details>
<details><summary>appels vxWorks interceptés</summary><table><tr><th>fonction</th><th>args</th><th>retour</th></tr>{calls or '<tr><td>—</td></tr>'}</table></details>
</div>"""


def render(path_json, spec, fw, items, checks, ok, results):
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    title = spec.get('name', os.path.basename(path_json))
    ck = ''.join('<tr><td><span class="pill %s">%s</span></td><td>%s</td><td>%s</td></tr>'
                 % (lv, lv, '' if k is None else '#%d' % k, e(msg)) for lv, k, msg in checks)
    pats = ''
    for it in items:
        start, _end, name = it.get('func') or (None, None, None)
        where = '%s +0x%x' % (fw.demangled(name), it['addr'] - start) if name else ''
        pats += f"""<div class="card"><h3>Patch #{it['idx']} — <span class="mono">0x{it['addr']:08x}</span>
<span class="sub">{e(where)}</span></h3><p class="sub">{e(it['comment'])}</p>
<div class="kv"><b>source</b><span class="mono">{e(it['src'])}</span>
<b>octets</b><span class="mono">{(it.get('cur') or b'').hex()} → {it['new'].hex()}</span>
<b>offset fichier</b><span class="mono">0x{it['addr'] - se.APP_BASE:07x}</span></div>
<div class="grid2" style="margin-top:10px"><div><div class="sub">avant</div>{dis_block(fw, items, it, 'd')}</div>
<div><div class="sub">après</div>{dis_block(fw, items, it, 'a')}</div></div></div>"""
    scs = ''
    for sc, o, p, (vk, vt), notes in results:
        scs += f"""<h3 style="margin-top:22px">{e(sc.get('name', sc['call']))}
<span class="pill {vk}">{e(vt)}</span></h3>
<p class="sub">appel <span class="mono">{e(sc['call'])}({e(', '.join(map(str, sc.get('args', []))))})</span>
{('— ' + e(sc['description'])) if sc.get('description') else ''}</p>
{''.join('<p class="sub">• %s</p>' % e(n) for n in notes)}
<div class="grid2">{run_card('Firmware d\'origine', o)}{run_card('Firmware patché', p)}</div>"""
    glob = ('<span class="pill OK">vérifications statiques OK</span>' if ok
            else '<span class="pill ERREUR">ERREURS — ne pas injecter</span>')
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Aperçu de patch SMEG+</title>
<style>{CSS}</style></head><body><main>
<h1>{e(title)}</h1><div class="sub">{e(spec.get('description', ''))}</div>
<div class="sub">firmware <span class="mono">{e(os.path.basename(fw.binpath))}</span> · {e(spec.get('firmware', 'SMEG 5.43.A.R2 NAV'))} · généré {now}</div>
<div class="banner">Aperçu en <b>émulation de fonctions isolées</b> : pas d'OS, pas de matériel, objets C++ reconstruits à la main.
Un scénario qui passe ici ne garantit pas le comportement dans la voiture ; un scénario qui plante ici est en revanche un signal d'alarme sérieux.</div>
<h2>Vérifications statiques {glob}</h2><div class="card"><table><tr><th>niveau</th><th>patch</th><th>constat</th></tr>{ck}</table></div>
<h2>Modifications</h2>{pats}
<h2>Scénarios : origine vs patché</h2>{scs or '<p class="sub">aucun scénario défini</p>'}
</main></body></html>"""


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description='Prévisualiser un patch SMEG+ en émulation')
    ap.add_argument('patch', help='fichier JSON du patch')
    ap.add_argument('--html', help='chemin du rapport (défaut : reports/<nom>.html)')
    ap.add_argument('--open', action='store_true', help='ouvrir le rapport dans le navigateur')
    ap.add_argument('--trace', action='store_true', help='trace instruction par instruction (console)')
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

    fw = Firmware()
    spec, items = load_patch(a.patch, fw)
    checks, ok = check_patches(fw, items)
    print('== %s ==' % spec.get('name', a.patch))
    for lv, k, msg in checks:
        print('  [%-13s] %s%s' % (lv, '' if k is None else '#%d ' % k, msg))

    results = []
    for sc in spec.get('scenarios', []):
        label = sc.get('name', sc['call'])
        if a.trace:
            print('\n--- trace origine : %s ---' % label)
        o = run_scenario(fw, sc, items, patched=False, trace=a.trace)
        if a.trace:
            print('\n--- trace patché : %s ---' % label)
        p = run_scenario(fw, sc, items, patched=True, trace=a.trace)
        v, notes = compare(o, p, sc.get('expect'))
        results.append((sc, o, p, v, notes))
        fmt = lambda r: ('0x%x' % r['ret']) if r['ok'] else 'ÉCHEC'
        print('\n  scénario « %s » : origine=%s patché=%s -> %s' % (label, fmt(o), fmt(p), v[1]))
        for n in notes:
            print('    • ' + n)

    out = a.html or os.path.join(HERE, 'reports',
                                 os.path.splitext(os.path.basename(a.patch))[0] + '.html')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write(render(a.patch, spec, fw, items, checks, ok, results))
    print('\nrapport : %s' % out)
    if a.open:
        webbrowser.open('file:///' + out.replace('\\', '/'))
    bad = (not ok) or any(v[0] == 'danger' for _s, _o, _p, v, _n in results)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
