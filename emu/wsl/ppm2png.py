#!/usr/bin/env python3
"""ppm2png.py f.ppm ... : conversion P6 -> PNG sans dépendance (zlib seul)."""
import struct, sys, zlib
def conv(src):
    d = open(src, 'rb').read()
    tok, i = [], 0
    while len(tok) < 4:
        while d[i:i+1].isspace(): i += 1
        if d[i:i+1] == b'#':
            while d[i:i+1] != b'\n': i += 1
            continue
        j = i
        while not d[j:j+1].isspace(): j += 1
        tok.append(d[i:j]); i = j
    w, h = int(tok[1]), int(tok[2]); px = d[i+1:i+1+w*h*3]
    raw = b''.join(b'\0' + px[y*w*3:(y+1)*w*3] for y in range(h))
    ch = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    open(src[:-4] + '.png', 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                                        + ch(b'IDAT', zlib.compress(raw, 6)) + ch(b'IEND', b''))
for f in sys.argv[1:]: conv(f)
