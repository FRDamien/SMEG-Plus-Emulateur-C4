#!/usr/bin/env python3
"""Lit dans la RAM de l'émulateur (QMP pmemsave) la position de la fenêtre 8/62 dans la table des fenêtres de l'IHM
(C_GUI_Manager = *0x036d3880 ; +0x10 thème chargé ; +0x20 tête de la std::map<appli, std::map<fenêtre, position>>)."""
import os, struct, subprocess
Q = os.path.expanduser('~/smeg/repo/artifacts/phase3/interactive.qmp')
os.chdir(os.path.expanduser('~/smeg/repo'))
subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_cmd.py', Q, 'human-monitor-command',
                '{"command-line":"pmemsave 0 0x20000000 ramdump.bin"}'], capture_output=True)
b = open('ramdump.bin', 'rb').read()
u = lambda a: struct.unpack('>I', b[a:a + 4])[0]
def cherche(tete, k):
    p = u(tete + 4)
    for _ in range(64):
        if p == tete: return None
        c = u(p + 0xc)
        if c == k: return p
        p = u(p + 8) if c < k else u(p)
M = u(0x036d3880); tb = u(M + 0x10)
o = cherche(u(M + 0x20), 8); i = cherche(u(o + 0x14), 62)
v = u(i + 0x10); fen = (tb + v) & 0xffffffff
print('thème %#x (signature %08x) ; 8/62 position %#x -> fenêtre @%#x %s' % (tb, u(tb), v, fen,
      '(dans le thème)' if v < 0x1000000 else '(HORS thème : installée par tSmegCp)'))
print('début de la fenêtre :', b[fen:fen + 16].hex())
