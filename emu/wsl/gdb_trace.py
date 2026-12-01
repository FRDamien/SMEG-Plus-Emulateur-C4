# Script Python GDB : attend que l'appli soit en mémoire (arrêts sur taskSpawn),
# puis pose des points d'arrêt journalisés (lecture seule, l'émulé continue).
# Usage dans gdb : source gdb_trace.py ; les cibles sont dans TARGETS.
import gdb

TARGETS = {
    0x0161d794: ("LANG StartUp", ""),
    0x0161d0cc: ("LANG ManageLanguage", "flag18={b:r3+0x18} lang1c={w:r3+0x1c} lang38={w:r3+0x38}"),
    0x0161c71c: ("LANG SetSystemLanguage", "lang={w:r4} bool={r5}"),
    0x0161c2b4: ("LANG SetLanguageInProgress", "flag18={b:r3+0x18}"),
    0x0161c320: ("LANG SetLanguageFinished", ""),
    0x0161c38c: ("LANG ManageLanguageLoaded", "flag18={b:r3+0x18}"),
    0x0161d4e4: ("LANG HandlePrivateMessage", "msg={r4}"),
    0x0161ba3c: ("LANG StartFilteringWatchdog", ""),
    0x0203deb0: ("GUI LoadLanguage", "arg={r4}"),
    0x0205284c: ("GUI changeLanguage", "arg={r4}"),
}
import json
import os
if os.environ.get("GDB_TARGETS"):
    # Fichier JSON : {"0xADR": ["nom", "format"], ...} ; remplace la liste par défaut.
    TARGETS = {int(k, 0): tuple(v) for k, v in json.load(open(os.environ["GDB_TARGETS"])).items()}
MAX_HITS = int(os.environ.get("GDB_MAX_HITS", "40"))
hits = {}


def backtrace(depth=6):
    """Pile d'appels PPC : chaînage r1 -> (sp précédent, LR sauvegardé à +4)."""
    inf = gdb.selected_inferior()
    out, sp = [], reg("r1")
    for _ in range(depth):
        try:
            sp = int.from_bytes(inf.read_memory(sp, 4).tobytes(), "big")
            if not sp:
                break
            out.append("%08x" % int.from_bytes(inf.read_memory(sp + 4, 4).tobytes(), "big"))
        except Exception:
            break
    return " ".join(out)


def reg(n):
    return int(gdb.parse_and_eval("$" + n)) & 0xffffffff


def fmt(s):
    out = s
    import re
    for m in re.findall(r"\{([^}]+)\}", s):
        try:
            if m.startswith("b:") or m.startswith("w:"):
                r, off = m[2:].split("+")
                addr = reg(r) + int(off, 0)
                size = 1 if m[0] == "b" else 4
                v = int.from_bytes(gdb.selected_inferior().read_memory(addr, size).tobytes(), "big")
            else:
                v = reg(m)
            out = out.replace("{" + m + "}", "%x" % v)
        except Exception as e:
            out = out.replace("{" + m + "}", "?")
    return out


class LogBP(gdb.Breakpoint):
    def __init__(self, addr, name, f):
        super().__init__("*0x%x" % addr, internal=False)
        self.name, self.f = name, f

    def stop(self):
        n = hits.get(self.name, 0) + 1
        hits[self.name] = n
        if n <= MAX_HITS:
            f = self.f.replace("{bt}", "bt=[" + backtrace() + "]") if "{bt}" in self.f else self.f
            print("[TRACE] %s LR=%08x %s" % (self.name, reg("lr"), fmt(f)), flush=True)
        return False


class Waiter(gdb.Breakpoint):
    armed = False

    def stop(self):
        if Waiter.armed:
            return False
        try:
            gdb.selected_inferior().read_memory(0x0161d794, 4)
            word = int.from_bytes(gdb.selected_inferior().read_memory(0x0161d794, 4).tobytes(), "big")
        except Exception:
            return False
        if word == 0 or word == 0xffffffff:
            return False
        Waiter.armed = True
        print("[TRACE] application chargée (mot=%08x), pose des points d'arrêt" % word, flush=True)
        return True  # s'arrêter pour poser les points d'arrêt hors du callback


if os.environ.get("GDB_LIVE"):
    # Session déjà démarrée : l'appli est en mémoire, on pose directement les points d'arrêt.
    Waiter.armed = True
else:
    Waiter("*0x005887bc")
    gdb.execute("continue")
if Waiter.armed:
    for a, (n, f) in TARGETS.items():
        LogBP(a, n, f)
    gdb.execute("continue")
