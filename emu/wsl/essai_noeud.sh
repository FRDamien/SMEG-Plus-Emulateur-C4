#!/usr/bin/env bash
# NB : noms de variables du shell UNIQUES (smeg…) : « tw », « b »… sont des fonctions du noyau (une affectation écrit
# dans leur code !).
# Fenêtre du mirror installée EN RAM via la table des fenêtres de l'IHM (nœud de map : [gauche][droite][parent]
# [clé fenêtre = 62][position dans le fichier = base 0x186c + décalage]) : valeur remplacée par (bloc - thème).
W=/mnt/c/SMEG/emu/wsl
pgrep -f "python3 $W/[a]limente_nfs.py" | xargs -r kill
mkdir -p /tmp/nfs; rm -f /tmp/nfs/f*.raw /tmp/nfs/n; cp /mnt/c/SMEG/pi/video/fen_*.bin /tmp/nfs/; chmod 755 /tmp/nfs; chmod 644 /tmp/nfs/*
echo "/tmp/nfs (ro,no_root_squash,insecure)" > /tmp/exports
pkill -x unfsd 2>/dev/null; sleep 1; /usr/local/sbin/unfsd -e /tmp/exports >/dev/null 2>&1 </dev/null
FENETRE=0 HOOK=/mnt/c/SMEG/emu/bandeau/hook_ELLIPTIC_video.json bash $W/essai_video.sh demarrer
cd ~/smeg/repo
N=$(python3 - <<'PY'
import subprocess, struct
subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_cmd.py', '/home/' + __import__('os').environ['USER'] + '/smeg/repo/artifacts/phase3/interactive.qmp',
                'human-monitor-command', '{"command-line":"pmemsave 0 0x20000000 ramdump.bin"}'], capture_output=True)
b = open('ramdump.bin', 'rb').read()
m = struct.pack('>II', 0x3e, 0x186c + 0x1bb7b0); i = b.find(m); r = []
while i != -1:
    if i % 4 == 0: r.append('%#x' % (i + 4))
    i = b.find(m, i + 1)
print(' '.join(r))
PY
)
echo "nœud(s) : $N"
A=$(echo $N | cut -d' ' -f1)
D=2 bash $W/shell_smeg.sh 'smegtb=*(*0x036d3880+0x10)' "*$A" 'smegfenb=memalign(16,8864)' 'smegfenb' 'smegfenf=open("/pi/fen_0130b050.bin",0,0)' 'smegfenl=read(smegfenf,smegfenb,8864)' 'close(smegfenf)' \
  '*smegfenb' '*(smegfenb+8860)'
python3 -c "import struct;d=open('/tmp/nfs/fen_0130b050.bin','rb').read();print('fichier : %08x %08x' % (struct.unpack('>I',d[:4])[0], struct.unpack('>I',d[8860:8864])[0]))"
[ -n "$SEC" ] && exit 0
D=2 bash $W/shell_smeg.sh "*$A=smegfenb-smegtb" "*$A" "smegtb+*$A" "smegfenb"
bash $W/essai_video.sh ouvrir noeud_apres
cd /tmp; python3 $W/alimente_nfs.py 5 15 /mnt/c/SMEG/pi/test_video/img/f0.raw /mnt/c/SMEG/pi/test_video/img/f1.raw >/dev/null 2>&1
bash $W/essai_video.sh ouvrir noeud_video
