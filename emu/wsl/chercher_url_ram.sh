#!/usr/bin/env bash
# Copie la RAM du système émulé (256 Mo à partir de 0) et y cherche les URL en UTF-16 BE : google (patch mirror) et qrc:/UserGuide (notice).
Q=$HOME/smeg/repo/artifacts/phase3/interactive.qmp
rm -f /tmp/ram.bin
python3 /mnt/c/SMEG/emu/wsl/qmp_cmd.py $Q pmemsave "{\"val\":0,\"size\":536870912,\"filename\":\"/tmp/ram.bin\"}"
sleep 5; ls -la /tmp/ram.bin
python3 - <<'PY'
d=open('/tmp/ram.bin','rb').read()
for t in ('http://www.google.fr','qrc:/UserGuide','www.google'):
    for enc in ('utf-16-be','latin-1'):
        p=t.encode(enc); i=d.find(p); hits=[]
        while i!=-1 and len(hits)<12: hits.append(i); i=d.find(p,i+1)
        print(f"{t!r} {enc}: {len(hits)} -> {[hex(h) for h in hits]}")
        for h in hits[:12]:
            if enc=='utf-16-be':
                s=d[h:h+160].decode('utf-16-be','replace').split('\x00')[0]; print('   ',hex(h),s[:70])
PY
