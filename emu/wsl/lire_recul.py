#!/usr/bin/env python3
# Lit un journal diag_recul_*.txt (lignes horodatées « HH:MM:SS <ligne shell> ») rapatrié de la carte du Pi,
# extrait la valeur du carrousel (ushort à P+0x80, P = *(0x036776e4)) à chaque passe, et liste les CHANGEMENTS.
# But : repérer le moment où le carrousel passe à 4 (retour au mirror après marche arrière, patch B2a).
# Usage : python3 lire_recul.py diag_recul_XXXX.txt
import re, sys

def parse(path):
    P=None; cur_time=None; dump={}; samples=[]
    # On reconstitue passe par passe : chaque « d 0x036776e4,1,4 » fixe P, le dump suivant donne la struct.
    for raw in open(path, encoding="latin1"):
        line=raw.rstrip("\n")
        mt=re.match(r"(\d\d:\d\d:\d\d)\s+(.*)", line)
        t = mt.group(1) if mt else cur_time
        body = mt.group(2) if mt else line
        cur_time=t
        # pointeur : ligne contenant 0x036776e0: ... <P>
        mp=re.search(r"0x036776e0:\s+([0-9a-f]{8})", body)
        if mp: P=int(mp.group(1),16); continue
        # lignes de dump mémoire
        md=re.match(r".*?(0x[0-9a-f]+):\s+(.*)", body)
        if md and P:
            addr=int(md.group(1),16)
            words=re.findall(r"[0-9a-f]{8}", md.group(2))
            tgt=P+0x80
            if words and addr<=tgt<addr+4*len(words):
                idx=(tgt-addr)//4
                if idx<len(words):
                    caro=int(words[idx][:4],16)   # ushort haut (big-endian)
                    samples.append((t,caro,hex(P)))
    return samples

def main():
    if len(sys.argv)<2: print("usage: lire_recul.py <journal>"); return
    s=parse(sys.argv[1])
    if not s: print("aucune valeur de carrousel lue (format ?)"); return
    print("échantillons :", len(s), " de", s[0][0], "à", s[-1][0])
    print("\n--- CHANGEMENTS du carrousel ---")
    prev=None
    for t,c,P in s:
        if c!=prev:
            flag = "  <<< = 4 (retour mirror après marche arrière)" if c==4 else ""
            print(f"{t}  carrousel = {c}  (P={P}){flag}")
            prev=c
    vals=sorted(set(c for _,c,_ in s))
    print("\nvaleurs vues :", vals)

main()
