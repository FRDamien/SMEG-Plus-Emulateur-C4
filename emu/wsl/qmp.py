#!/usr/bin/env python3
import json,socket,sys
s=socket.socket(socket.AF_UNIX);s.connect(sys.argv[1]);f=s.makefile('rw')
f.readline();f.write('{"execute":"qmp_capabilities"}\n');f.flush();f.readline()
for prop in sys.argv[2:]:
    f.write(json.dumps({"execute":"qom-get","arguments":{"path":"/machine","property":prop}})+"\n");f.flush()
    print(prop,f.readline().strip())
