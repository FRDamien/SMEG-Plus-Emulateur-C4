#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
smegemu.py - harnais d'emulation de fonctions isolees du firmware SMEG+ (NAV, f_BigQuick)
PowerPC 32 bits big-endian, vxWorks 6.7, via Unicorn 2.

Carte memoire emulee
  0x00000000-0x00FFFFFF  zone noyau vxWorks : image vxWorks.bin (donnees) chargee a 0x00200000
                         si disponible ; TOUTE execution dans cette zone est interceptee
                         (stub Python si connu, sinon log + r3=0) puis retour a LR.
  0x01000000-0x037FFFFF  f_BigQuick.bin.dec (+ BSS a zero apres la fin du fichier)
  0x0E000000-0x0E0FFFFF  pile (1 Mo)
  0x0F000000             adresse sentinelle (LR initial) -> fin de l'emulation
  0x20000000-0x21FFFFFF  tas (allocateur "bump", 32 Mo)

Usage CLI : voir `py smegemu.py -h` et README.md.
"""
import argparse
import os
import re
import struct
import sys

from unicorn import Uc, UcError, UC_ARCH_PPC, UC_MODE_PPC32, UC_MODE_BIG_ENDIAN, \
    UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED, UC_PROT_ALL
from unicorn.ppc_const import *

try:
    import capstone
except ImportError:  # capstone est facultatif (seulement pour --trace)
    capstone = None

HERE = os.path.dirname(os.path.abspath(__file__))
DEF_BIN = r'C:\SMEG\SMEG_PLUS_UPG\NAV\AppBin\f_BigQuick.bin.dec'
DEF_SYM = r'C:\SMEG\ghidra_scripts\nav_symbols.sym'
DEF_VX = r'C:\SMEG\SMEG_PLUS_UPG\BSP\SMEG_PLUS_512\vxWorks.bin'

APP_BASE = 0x01000000
APP_END = 0x03800000          # couvre le BSS (dernier symbole ~0x0377d624)
KERNEL_END = 0x01000000
VX_BASE = 0x00200000
STACK_BASE, STACK_SIZE = 0x0E000000, 0x00100000
SENTINEL = 0x0F000000
HEAP_BASE, HEAP_SIZE = 0x20000000, 0x02000000
PAGE = 0x1000


def u32(x):
    return x & 0xFFFFFFFF


def s32(x):
    x &= 0xFFFFFFFF
    return x - (1 << 32) if x & 0x80000000 else x


# --------------------------------------------------------------------------
# Symboles
# --------------------------------------------------------------------------
def _parse_name(s, i):
    """Lit <longueur><identifiant> a partir de i ; renvoie (nom, i)."""
    m = re.match(r'(\d+)', s[i:])
    if not m:
        return None, i
    n = int(m.group(1))
    i += len(m.group(1))
    return s[i:i + n], i + n


_CTOR = {'C1': None, 'C2': None, 'C3': None, 'D0': '~', 'D1': '~', 'D2': '~'}


def demangle_name(sym):
    """Mini-demangler Itanium : ne restitue que le nom qualifie (A::B::f), pas les
    parametres. Suffisant pour chercher 'CCRC::GetCRC'. Renvoie sym si non gere."""
    s = sym
    if not s.startswith('_Z'):
        return sym
    i = 2
    if s.startswith('_ZThn', 0) or s.startswith('_ZTh', 0):
        return sym
    if i < len(s) and s[i] == 'N':
        i += 1
        while i < len(s) and s[i] in 'KVr':
            i += 1
        parts = []
        while i < len(s) and s[i] != 'E':
            if s[i].isdigit():
                n, i = _parse_name(s, i)
                parts.append(n)
            elif s[i:i + 2] in _CTOR and parts:
                last = parts[-1]
                parts.append((_CTOR[s[i:i + 2]] or '') + last)
                i += 2
            elif s[i:i + 2] == 'St':
                parts.append('std')
                i += 2
            else:
                return sym
        return '::'.join(parts) if parts else sym
    if i < len(s) and s[i].isdigit():
        n, _ = _parse_name(s, i)
        return n or sym
    return sym


class Symbols:
    def __init__(self):
        self.by_name = {}      # nom mangle -> adresse
        self.entries = []      # (adresse, type, nom, demangle)
        self.by_addr = {}

    def load_nm(self, path):
        with open(path, 'r', encoding='latin-1') as f:
            for line in f:
                p = line.split(None, 2)
                if len(p) != 3:
                    continue
                a = int(p[0], 16)
                name = p[2].strip()
                self.add(a, p[1], name)

    def add(self, a, t, name):
        dem = demangle_name(name)
        self.entries.append((a, t, name, dem))
        self.by_name.setdefault(name, a)
        if t in 'TtWw':
            self.by_addr.setdefault(a, name)

    def search(self, pat):
        """Recherche : nom exact (mangle ou demangle), sinon sous-chaine
        (insensible a la casse) sur le nom mangle et le nom demangle."""
        exact = [e for e in self.entries if e[2] == pat or e[3] == pat]
        if exact:
            return exact
        p = pat.lower()
        return [e for e in self.entries if p in e[2].lower() or p in e[3].lower()]

    def resolve(self, what):
        if re.fullmatch(r'(0x)?[0-9a-fA-F]{6,8}', what):
            return int(what, 16), self.by_addr.get(int(what, 16), what)
        r = [e for e in self.search(what) if e[1] in 'TtWw']
        if not r:
            raise KeyError('symbole introuvable : %s' % what)
        if len(r) > 1:
            exact = [e for e in r if e[2] == what or e[3] == what]
            if len(exact) == 1:
                r = exact
            else:
                lst = '\n'.join('  %08x %s %s' % (e[0], e[1], e[2]) for e in r[:30])
                raise KeyError('symbole ambigu "%s" (%d resultats) :\n%s' % (what, len(r), lst))
        return r[0][0], r[0][2]

    def name_at(self, a):
        return self.by_addr.get(a)


def load_vx_symtab(path):
    """Extrait la table de symboles standalone embarquee dans vxWorks.bin
    (entrees SYMBOL de 20 octets : next, name*, value, group, type).
    Renvoie {adresse: nom} pour les symboles code. Cache dans vx_symbols.sym."""
    cache = os.path.join(HERE, 'vx_symbols.sym')
    syms = {}
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(path):
        with open(cache) as f:
            for line in f:
                a, t, n = line.split()
                syms[int(a, 16)] = (t, n)
        return syms
    d = open(path, 'rb').read()

    def ok(p):
        if p < 0 or p + 20 > len(d):
            return None
        _nx, nm, val, _g, t = struct.unpack('>IIIII', d[p:p + 20])
        if not (VX_BASE <= nm < VX_BASE + len(d)):
            return None
        s = d[nm - VX_BASE:nm - VX_BASE + 128]
        z = s.find(b'\0')
        if z <= 0 or not all(32 < c < 127 for c in s[:z]):
            return None
        return val, t, s[:z].decode()

    # ancre : l'entree dont le nom est "malloc"
    i = d.find(b'\0malloc\0')
    anchor = None
    if i >= 0:
        ptr = struct.pack('>I', VX_BASE + i + 1)
        p = d.find(ptr)
        while p >= 0:
            if p % 4 == 0 and ok(p - 4):
                anchor = p - 4
                break
            p = d.find(ptr, p + 1)
    if anchor is None:
        return syms
    s = anchor
    while ok(s - 20):
        s -= 20
    e = anchor
    while ok(e):
        val, t, n = ok(e)
        syms[val] = ('T' if (t >> 8) & 0xFF in (4, 5) else 'D', n)
        e += 20
    try:
        with open(cache, 'w') as f:
            for a in sorted(syms):
                f.write('%08x %s %s\n' % (a, syms[a][0], syms[a][1]))
    except OSError:
        pass
    return syms


# --------------------------------------------------------------------------
# Emulateur
# --------------------------------------------------------------------------
class StopEmu(Exception):
    pass


class SmegEmu:
    def __init__(self, binpath=DEF_BIN, sympath=DEF_SYM, vxpath=DEF_VX,
                 trace=False, verbose=True, automap=False, load_vx_image=True):
        self.verbose = verbose
        self.trace = trace
        self.automap = automap
        self.syms = Symbols()
        if sympath and os.path.exists(sympath):
            self.syms.load_nm(sympath)
        self.vxsyms = {}
        if vxpath and os.path.exists(vxpath):
            self.vxsyms = load_vx_symtab(vxpath)
            for a, (t, n) in self.vxsyms.items():
                self.syms.add(a, t, n)
        self.calls = []          # journal des appels interceptes
        self.faults = []
        self.user_stubs = {}     # nom -> valeur de retour forcee
        self.icount = 0

        uc = self.uc = Uc(UC_ARCH_PPC, UC_MODE_PPC32 | UC_MODE_BIG_ENDIAN)
        # zone noyau (stubs) + donnees vxWorks
        uc.mem_map(0, KERNEL_END, UC_PROT_ALL)
        if load_vx_image and vxpath and os.path.exists(vxpath):
            uc.mem_write(VX_BASE, open(vxpath, 'rb').read())
        # application + BSS
        data = open(binpath, 'rb').read()
        self.app_file_end = APP_BASE + len(data)
        uc.mem_map(APP_BASE, APP_END - APP_BASE, UC_PROT_ALL)
        uc.mem_write(APP_BASE, data)
        # pile, sentinelle, tas
        uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        uc.mem_map(SENTINEL, PAGE, UC_PROT_ALL)
        uc.mem_write(SENTINEL, b'\x4e\x80\x00\x20')   # blr (jamais execute)
        uc.mem_map(HEAP_BASE, HEAP_SIZE, UC_PROT_ALL)
        self.heap_ptr = HEAP_BASE
        self.heap_sizes = {}

        # FPU active (MSR[FP]) pour les fonctions flottantes
        try:
            uc.reg_write(UC_PPC_REG_MSR, uc.reg_read(UC_PPC_REG_MSR) | 0x2000)
        except Exception:
            pass

        uc.hook_add(UC_HOOK_CODE, self._hook_kernel, begin=0, end=KERNEL_END - 1)
        uc.hook_add(UC_HOOK_MEM_UNMAPPED, self._hook_unmapped)
        self._stub_addrs = {}     # adresse app -> nom pour --stub sur fonctions de l'app
        if trace:
            if capstone is None:
                print('[!] capstone absent : --trace desactive')
            else:
                self.md = capstone.Cs(capstone.CS_ARCH_PPC,
                                      capstone.CS_MODE_32 | capstone.CS_MODE_BIG_ENDIAN)
        uc.hook_add(UC_HOOK_CODE, self._hook_app, begin=APP_BASE, end=APP_END - 1)

        self.builtin_stubs = {
            'malloc': self._s_malloc, 'calloc': self._s_calloc, 'realloc': self._s_realloc,
            'free': self._s_free, 'cfree': self._s_free,
            '_Znwj': self._s_malloc, '_Znaj': self._s_malloc,
            '_ZdlPv': self._s_free, '_ZdaPv': self._s_free,
            'memcpy': self._s_memmove, 'memmove': self._s_memmove, 'bcopy': self._s_bcopy,
            'memset': self._s_memset, 'bzero': self._s_bzero, 'memcmp': self._s_memcmp,
            'strlen': self._s_strlen, 'strcpy': self._s_strcpy, 'strncpy': self._s_strncpy,
            'strcmp': self._s_strcmp, 'strncmp': self._s_strncmp,
            'printf': self._s_printf, 'logMsg': self._s_printf,
            'sprintf': self._s_sprintf, 'snprintf': self._s_snprintf,
        }

    # ---------------- memoire utilitaire ----------------
    def r(self, n):
        return self.uc.reg_read(UC_PPC_REG_0 + n)

    def w(self, n, v):
        self.uc.reg_write(UC_PPC_REG_0 + n, u32(v))

    def read(self, a, n):
        return bytes(self.uc.mem_read(a, n))

    def write(self, a, data):
        self.uc.mem_write(a, bytes(data))

    def read_u32(self, a):
        return struct.unpack('>I', self.read(a, 4))[0]

    def read_cstr(self, a, maxlen=4096):
        out = bytearray()
        while len(out) < maxlen:
            b = self.read(a + len(out), 1)[0]
            if b == 0:
                break
            out.append(b)
        return bytes(out)

    def alloc(self, size, align=16):
        size = max(int(size), 1)
        a = (self.heap_ptr + align - 1) & ~(align - 1)
        if a + size > HEAP_BASE + HEAP_SIZE:
            raise MemoryError('tas emule epuise')
        self.heap_ptr = a + size
        self.heap_sizes[a] = size
        self.write(a, b'\0' * size)
        return a

    def alloc_bytes(self, data):
        a = self.alloc(len(data) + 1)
        self.write(a, data)
        return a

    # ---------------- stubs ----------------
    def _s_malloc(self):
        return self.alloc(self.r(3))

    def _s_calloc(self):
        return self.alloc(self.r(3) * self.r(4))

    def _s_realloc(self):
        old, n = self.r(3), self.r(4)
        a = self.alloc(n)
        if old:
            self.write(a, self.read(old, min(n, self.heap_sizes.get(old, n))))
        return a

    def _s_free(self):
        return 0

    def _s_memmove(self):
        d, s, n = self.r(3), self.r(4), self.r(5)
        if n:
            self.write(d, self.read(s, n))
        return d

    def _s_bcopy(self):
        s, d, n = self.r(3), self.r(4), self.r(5)
        if n:
            self.write(d, self.read(s, n))
        return 0

    def _s_memset(self):
        d, c, n = self.r(3), self.r(4), self.r(5)
        if n:
            self.write(d, bytes([c & 0xFF]) * n)
        return d

    def _s_bzero(self):
        d, n = self.r(3), self.r(4)
        if n:
            self.write(d, b'\0' * n)
        return 0

    def _s_memcmp(self):
        a, b = self.read(self.r(3), self.r(5)), self.read(self.r(4), self.r(5))
        return 0 if a == b else (-1 if a < b else 1)

    def _s_strlen(self):
        return len(self.read_cstr(self.r(3), 1 << 20))

    def _s_strcpy(self):
        d = self.r(3)
        self.write(d, self.read_cstr(self.r(4), 1 << 20) + b'\0')
        return d

    def _s_strncpy(self):
        d, n = self.r(3), self.r(5)
        s = self.read_cstr(self.r(4), n)[:n]
        self.write(d, s + b'\0' * (n - len(s)))
        return d

    def _s_strcmp(self):
        a, b = self.read_cstr(self.r(3), 1 << 20), self.read_cstr(self.r(4), 1 << 20)
        return 0 if a == b else (-1 if a < b else 1)

    def _s_strncmp(self):
        n = self.r(5)
        a, b = self.read_cstr(self.r(3), n)[:n], self.read_cstr(self.r(4), n)[:n]
        return 0 if a == b else (-1 if a < b else 1)

    def _format(self, fmt, first_reg):
        """printf minimal : %d %i %u %x %X %c %s %p %% (args entiers r4..r10)."""
        regs = iter(range(first_reg, 11))
        out = []

        def nxt():
            try:
                return self.r(next(regs))
            except StopIteration:
                return 0

        def rep(m):
            spec = m.group(0)
            conv = spec[-1]
            if conv == '%':
                return '%'
            v = nxt()
            flags = re.sub(r'[hlLqjzt]', '', spec[1:-1])
            if conv == 's':
                return ('%' + flags + 's') % self.read_cstr(v).decode('latin-1')
            if conv == 'c':
                return chr(v & 0xFF)
            if conv in 'di':
                return ('%' + flags + 'd') % s32(v)
            if conv == 'p':
                return '0x%08x' % v
            if conv in 'uxXo':
                return ('%' + flags + conv) % v
            return spec
        txt = fmt.decode('latin-1')
        out = re.sub(r'%[-+ #0]*\d*(?:\.\d+)?[hlLqjzt]*[diouxXcsp%]', rep, txt)
        return out

    def _s_printf(self):
        s = self._format(self.read_cstr(self.r(3)), 4)
        print('[printf] ' + s.rstrip('\n'))
        return len(s)

    def _s_sprintf(self):
        s = self._format(self.read_cstr(self.r(4)), 5).encode('latin-1')
        self.write(self.r(3), s + b'\0')
        return len(s)

    def _s_snprintf(self):
        n = self.r(4)
        s = self._format(self.read_cstr(self.r(5)), 6).encode('latin-1')
        if n:
            self.write(self.r(3), s[:n - 1] + b'\0')
        return len(s)

    def stub(self, name, ret=0):
        """Force une fonction (noyau OU application) a renvoyer `ret` sans l'executer."""
        self.user_stubs[name] = ret
        if name in self.syms.by_name:
            a = self.syms.by_name[name]
            if a >= APP_BASE:
                self._stub_addrs[a] = name

    # ---------------- hooks ----------------
    def _do_stub(self, uc, addr, name):
        lr = uc.reg_read(UC_PPC_REG_LR)
        args = [self.r(i) for i in range(3, 9)]
        if name in self.user_stubs:
            ret, kind = self.user_stubs[name], 'stub-utilisateur'
        elif name in self.builtin_stubs:
            ret, kind = self.builtin_stubs[name](), 'stub'
        else:
            ret, kind = 0, 'NON GERE -> 0'
        self.calls.append((addr, name, args, ret, lr))
        if self.verbose:
            print('  [appel %08x %-20s] args=%s -> 0x%x (%s) retour vers %08x' % (
                addr, name or '?', ' '.join('%x' % a for a in args[:4]), u32(ret), kind, lr))
        self.w(3, ret)
        uc.reg_write(UC_PPC_REG_PC, lr)

    def _hook_kernel(self, uc, addr, size, _):
        self.icount += 1
        if addr == 0:
            print('[!] saut a l\'adresse 0 (pointeur de fonction nul ?) LR=%08x'
                  % uc.reg_read(UC_PPC_REG_LR))
            self.faults.append(('null-call', 0))
            uc.emu_stop()
            return
        name = self.vxsyms.get(addr, (None, None))[1]
        self._do_stub(uc, addr, name or ('vx_%08x' % addr))

    def _hook_app(self, uc, addr, size, _):
        self.icount += 1
        if addr in self._stub_addrs:
            self._do_stub(uc, addr, self._stub_addrs[addr])
            return
        if self.trace and capstone is not None:
            code = self.read(addr, 4)
            ins = next(self.md.disasm(code, addr), None)
            sym = self.syms.name_at(addr)
            if sym:
                print('%s:' % sym)
            txt = '%s %s' % (ins.mnemonic, ins.op_str) if ins else '.long 0x%s' % code.hex()
            print('  %08x  %s  %-32s r3=%08x r4=%08x r5=%08x r9=%08x lr=%08x' % (
                addr, code.hex(), txt, self.r(3), self.r(4), self.r(5), self.r(9),
                uc.reg_read(UC_PPC_REG_LR)))

    def _hook_unmapped(self, uc, access, addr, size, value, _):
        pc = uc.reg_read(UC_PPC_REG_PC)
        kinds = {19: 'lecture', 20: 'ecriture', 21: 'execution'}
        k = kinds.get(access, str(access))
        print('[!] acces memoire non mappe (%s) a %08x taille %d, PC=%08x' % (k, addr, size, pc))
        self.faults.append((k, addr, pc))
        if self.automap:
            base = addr & ~(PAGE - 1)
            try:
                uc.mem_map(base, PAGE, UC_PROT_ALL)
                print('    -> page %08x mappee a zero (--automap)' % base)
                return True
            except UcError:
                return False
        return False

    # ---------------- appel ----------------
    def call(self, func, args=(), limit=2_000_000, sp=None, abi_check=False):
        """Appelle `func` (nom ou adresse) avec args entiers (ABI SysV PPC : r3-r10).
        Renvoie r3 (u32). Leve StopEmu si l'emulation n'atteint pas la sentinelle."""
        if isinstance(func, int):
            addr, name = func, self.syms.name_at(func) or hex(func)
        else:
            addr, name = self.syms.resolve(func)
        if len(args) > 8:
            raise ValueError('plus de 8 arguments non gere (pile)')
        uc = self.uc
        for i in range(32):
            self.w(i, 0)
        canaries = {}
        if abi_check:
            # registres non volatils (ABI SysV PPC) : valeurs témoins à retrouver au retour
            for i in range(14, 32):
                canaries[i] = 0xC0DE0000 | i
                self.w(i, canaries[i])
        for i, a in enumerate(args):
            self.w(3 + i, a)
        top = (sp or (STACK_BASE + STACK_SIZE - 0x100)) & ~0xF
        self.write(top, b'\0' * 16)            # back-chain nul
        self.w(1, top)
        uc.reg_write(UC_PPC_REG_LR, SENTINEL)
        uc.reg_write(UC_PPC_REG_CTR, 0)
        self.icount = 0
        self.faults = []
        self.calls = []
        self.last_name = name
        err = None
        try:
            uc.emu_start(addr, SENTINEL, count=limit)
        except UcError as e:
            err = e
        pc = uc.reg_read(UC_PPC_REG_PC)
        if pc != SENTINEL:
            raise StopEmu('arret a PC=%08x apres ~%d instructions (%s)' % (
                pc, self.icount, err or 'limite d\'instructions ou arret'))
        self.abi_violations = []
        if abi_check:
            if self.r(1) != top:
                self.abi_violations.append('r1 (pile) = %08x au retour, attendu %08x' % (self.r(1), top))
            for i, v in canaries.items():
                if self.r(i) != v:
                    self.abi_violations.append('r%d non restauré (%08x au lieu de %08x)' % (i, self.r(i), v))
        return self.r(3)

    def dump_regs(self):
        uc = self.uc
        g = [self.r(i) for i in range(32)]
        for i in range(0, 32, 4):
            print('  ' + '  '.join('r%-2d=%08x' % (j, g[j]) for j in range(i, i + 4)))
        print('  pc=%08x lr=%08x ctr=%08x cr=%08x xer=%08x' % (
            uc.reg_read(UC_PPC_REG_PC), uc.reg_read(UC_PPC_REG_LR),
            uc.reg_read(UC_PPC_REG_CTR), uc.reg_read(UC_PPC_REG_CR),
            uc.reg_read(UC_PPC_REG_XER)))


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def parse_arg(emu, s, bufs):
    """int (dec/0x..) | str:texte | hex:0102 | buf:N | file:chemin
    Les pointeurs alloues sont memorises dans bufs pour --dump."""
    if s.startswith('str:'):
        data = s[4:].encode('latin-1')
    elif s.startswith('hex:'):
        data = bytes.fromhex(s[4:])
    elif s.startswith('buf:'):
        a = emu.alloc(int(s[4:], 0))
        bufs.append((a, int(s[4:], 0)))
        return a
    elif s.startswith('file:'):
        data = open(s[5:], 'rb').read()
    else:
        return u32(int(s, 0))
    a = emu.alloc_bytes(data)
    bufs.append((a, len(data)))
    return a


def main(argv=None):
    ap = argparse.ArgumentParser(description='Emulation de fonctions isolees SMEG+ (PPC32 BE)')
    ap.add_argument('--bin', default=DEF_BIN)
    ap.add_argument('--sym', default=DEF_SYM)
    ap.add_argument('--vx', default=DEF_VX, help='vxWorks.bin (symboles noyau) ; "" pour ignorer')
    sub = ap.add_subparsers(dest='cmd', required=True)

    s = sub.add_parser('sym', help='chercher un symbole')
    s.add_argument('pattern')
    s.add_argument('-n', type=int, default=40)

    c = sub.add_parser('call', help='appeler une fonction')
    c.add_argument('func', help='nom (mangle, A::B ou sous-chaine) ou adresse hex')
    c.add_argument('args', nargs='*', help='int | str:txt | hex:0102 | buf:N | file:chemin')
    c.add_argument('--trace', action='store_true', help='desassemblage instruction par instruction')
    c.add_argument('--limit', type=int, default=2_000_000, help='nb max d\'instructions')
    c.add_argument('--regs', action='store_true', help='dump des registres a la fin')
    c.add_argument('--dump', action='store_true', help='dump hex des buffers passes en argument')
    c.add_argument('--stub', action='append', default=[], metavar='NOM[=RET]',
                   help='forcer une fonction a renvoyer RET (defaut 0) sans l\'executer')
    c.add_argument('--automap', action='store_true', help='mapper a zero les pages non mappees')
    c.add_argument('-q', '--quiet', action='store_true', help='ne pas loguer les appels stubbes')

    sub.add_parser('demo', help='demonstration CRC32/Adler32 vs zlib')

    a = ap.parse_args(argv)
    if a.cmd == 'sym':
        st = Symbols()
        st.load_nm(a.sym)
        if a.vx and os.path.exists(a.vx):
            for ad, (t, n) in load_vx_symtab(a.vx).items():
                st.add(ad, t, n)
        r = st.search(a.pattern)
        for e in r[:a.n]:
            print('%08x %s %-50s %s' % (e[0], e[1], e[3], e[2] if e[2] != e[3] else ''))
        if len(r) > a.n:
            print('... %d resultats au total' % len(r))
        return 0
    if a.cmd == 'demo':
        import demo
        return demo.main()

    emu = SmegEmu(a.bin, a.sym, a.vx, trace=a.trace, verbose=not a.quiet, automap=a.automap)
    for st in a.stub:
        n, _, v = st.partition('=')
        emu.stub(n, int(v, 0) if v else 0)
    bufs = []
    args = [parse_arg(emu, x, bufs) for x in a.args]
    try:
        addr, name = emu.syms.resolve(a.func)
    except KeyError as e:
        print('[!] ' + e.args[0])
        return 2
    print('appel %s @ %08x (%s)' % (name, addr, demangle_name(name)))
    print('args : ' + ' '.join('0x%x' % x for x in args))
    rc = 0
    try:
        ret = emu.call(addr, args, limit=a.limit)
        print('retour r3 = 0x%08x (%d)  [%d instructions]' % (ret, s32(ret), emu.icount))
    except StopEmu as e:
        print('[!] ' + str(e))
        rc = 1
    if emu.calls:
        print('%d appel(s) intercepte(s)' % len(emu.calls))
    if a.regs:
        emu.dump_regs()
    if a.dump:
        for p, n in bufs:
            print('buffer %08x (%d) : %s' % (p, n, emu.read(p, min(n, 256)).hex()))
    return rc


if __name__ == '__main__':
    sys.exit(main())
