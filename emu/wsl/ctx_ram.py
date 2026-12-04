import sys
d=open('/tmp/ram.bin','rb').read()
for a in sys.argv[1:]:
    a=int(a,16); print(hex(a), d[a-60:a+80].decode('latin-1').replace('\x00','.'))
