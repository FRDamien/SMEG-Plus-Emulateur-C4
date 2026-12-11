#!/usr/bin/env python3
"""Copie la RAM physique de l'émulateur (QMP pmemsave) et y cherche des motifs du thème.
Usage : cherche_theme_ram.py <hex_motif> [<hex_motif> ...]  -> adresses physiques trouvées."""
import sys, os, subprocess
Q = os.path.expanduser('~/smeg/repo/artifacts/phase3/interactive.qmp')
OUT = os.path.expanduser('~/smeg/repo/ramdump.bin')
SIZE = int(os.environ.get('RAM_SIZE', '0x20000000'), 16)
if os.environ.get('REUSE') != '1' or not os.path.exists(OUT):
    cmd = '{"command-line":"pmemsave 0 %#x ramdump.bin"}' % SIZE
    print(subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_cmd.py', Q, 'human-monitor-command', cmd],
                         capture_output=True, text=True).stdout.strip()[:200])
b = open(OUT, 'rb').read(); print('RAM copiée :', hex(len(b)))
for h in sys.argv[1:]:
    m = bytes.fromhex(h); i = b.find(m); n = 0
    while i != -1 and n < 10:
        print(h[:24], '... @ %#010x' % i); n += 1; i = b.find(m, i + 1)
    if n == 0: print(h[:24], '... introuvable')
