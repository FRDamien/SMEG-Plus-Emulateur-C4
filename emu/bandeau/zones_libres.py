"""Cherche dans la .bss de NAV des plages de >= 1 Ko qu'aucune instruction lis/addi|lwz|stw... ne vise."""
import struct, sys
b = open('SMEG_PLUS_UPG/NAV/AppBin/f_BigQuick.bin.dec', 'rb').read()
n = len(b) // 4; W = struct.unpack('>%dI' % n, b[:n * 4])
ref = set()
for i, w in enumerate(W):
    if w >> 26 == 15 and (w >> 16) & 31 == 0:          # lis rD, hi
        d = (w >> 21) & 31; hi = (w & 0xffff) << 16
        for j in range(i + 1, min(i + 16, n)):
            x = W[j]
            if x >> 26 in (14, 24, 32, 34, 36, 38, 40, 42, 44, 46, 47, 48, 50, 52, 54) and (x >> 16) & 31 == d:
                lo = x & 0xffff
                if x >> 26 != 24 and lo & 0x8000: lo -= 0x10000
                ref.add((hi + lo) & 0xffffffff)
            if (x >> 21) & 31 == d and x >> 26 not in (36, 38, 44, 47): break
lo_, hi_ = int(sys.argv[1], 16), int(sys.argv[2], 16)
r = sorted(a for a in ref if lo_ <= a < hi_)
r = [lo_] + r + [hi_]
g = sorted(((r[i + 1] - r[i], r[i]) for i in range(len(r) - 1)), reverse=True)[:15]
for s, a in g: print(hex(a), s)
