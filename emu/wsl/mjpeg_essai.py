#!/usr/bin/env python3
"""Essai MJPEG dans le navigateur du SMEG émulé (QtWebKit 4.5.2) : le <img> MJPEG ne s'affiche pas ;
d'autres façons de servir le même flux le peuvent-elles ?

Serveur dans WSL, 127.0.0.1:8080 (= 192.168.0.2:8080 vu du SMEG par slirp). Variante choisie par le
fichier /tmp/mjpeg_mode (relu à chaque requête « / ») :
  img     <img src=/stream.mjpg>                         (témoin : ne doit pas marcher)
  iframe  <iframe src=/stream.mjpg>                      (flux = document du cadre)
  object  <object data=/stream.mjpg type=image/jpeg>
  top     « / » lui-même en multipart/x-mixed-replace    (flux = page entière)
  jpeg    une image fixe (témoin positif)
Images 800x480 numérotées (gros chiffre + couleur qui change) : deux captures espacées montrent si ça avance.
Journal : une ligne par connexion (chemin, images envoyées, durée, motif de fin).
"""
import io, os, socket, sys, threading, time

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
FPS = 8
B = b'smegessai'
# Images numérotées 000..119 préparées sous Windows (PIL absent de WSL) : logs/mjpeg_frames/NNN.jpg
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'logs', 'mjpeg_frames')
FRAMES = [open(os.path.join(DIR, '%03d.jpg' % i), 'rb').read() for i in range(120)]


def frame(n):
    return FRAMES[n % len(FRAMES)]


def mode():
    try: return open('/tmp/mjpeg_mode').read().strip() or 'iframe'
    except OSError: return 'iframe'


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


PAGE = {
    'img': '<img src="/stream.mjpg" width="800" height="480">',
    'iframe': '<iframe src="/stream.mjpg" width="800" height="480" frameborder="0" scrolling="no"></iframe>',
    'object': '<object data="/stream.mjpg" type="image/jpeg" width="800" height="480"></object>',
    'jpeg': '<img src="/snapshot.jpg" width="800" height="480">',
    # Capacités du navigateur : canvas, getImageData/putImageData, drawImage partiel, XHR ; vitesses mesurées
    # dans le SMEG puis renvoyées par new Image().src = /report?... (journal du serveur).
    'canvas': """<canvas id="c" width="800" height="480"></canvas><script>
function rep(k,v){new Image().src='/report?'+k+'='+encodeURIComponent(v)+'&r='+Math.random();}
var c=document.getElementById('c'),x=null;
try{x=c.getContext('2d');rep('ctx2d',x?'oui':'non');}catch(e){rep('ctx2d','erreur '+e);}
rep('xhr',typeof XMLHttpRequest);
if(x){
 var t=new Date().getTime(),i,j;
 for(i=0;i<80;i++)for(j=0;j<48;j++){x.fillStyle='rgb('+(i*3)+','+(j*5)+',90)';x.fillRect(i*10,j*10,10,10);}
 rep('fillRect_3840_ms',new Date().getTime()-t);
 try{t=new Date().getTime();var d=x.getImageData(0,0,800,480);rep('getImageData_ms',new Date().getTime()-t);
  t=new Date().getTime();var a=d.data,n=a.length;for(i=0;i<n;i+=4){a[i]=i&255;a[i+1]=128;a[i+2]=(i>>8)&255;}
  rep('boucle_pixels_ms',new Date().getTime()-t);
  t=new Date().getTime();x.putImageData(d,0,0);rep('putImageData_ms',new Date().getTime()-t);}
 catch(e){rep('imagedata','erreur '+e);}
 var im=new Image();im.onload=function(){try{var t=new Date().getTime(),k;
   for(k=0;k<20;k++)x.drawImage(im,(k%5)*160,Math.floor(k/5)*120,160,120,(k%5)*160,Math.floor(k/5)*120,160,120);
   rep('drawImage_20tuiles_ms',new Date().getTime()-t);}catch(e){rep('drawImage','erreur '+e);}
   try{var r=new XMLHttpRequest();var t2=new Date().getTime();r.open('GET','/snapshot.jpg?xhr=1',true);
    r.onreadystatechange=function(){if(r.readyState==4)rep('xhr_ms_status',(new Date().getTime()-t2)+'/'+r.status+'/'+(r.responseText?r.responseText.length:0));};r.send(null);}
   catch(e){rep('xhr','erreur '+e);}};
 im.src='/snapshot.jpg?c=1';
}
</script>""",
}


def stream(c, path, ctype_part=b'image/jpeg'):
    t0 = time.time(); n = 0; why = 'fin'
    try:
        c.sendall(b'HTTP/1.0 200 OK\r\nContent-Type: multipart/x-mixed-replace; boundary=' + B +
                  b'\r\nCache-Control: no-cache\r\nConnection: close\r\n\r\n')
        while True:
            j = frame(n)
            c.sendall(b'--' + B + b'\r\nContent-Type: ' + ctype_part + b'\r\nContent-Length: %d\r\n\r\n' % len(j) + j + b'\r\n')
            n += 1
            time.sleep(1.0 / FPS)
    except OSError as e:
        why = e.__class__.__name__
    log('flux', path, '%d images en %.1f s (%s)' % (n, time.time() - t0, why))


def handle(c, a):
    try:
        req = b''
        while b'\r\n\r\n' not in req:
            d = c.recv(4096)
            if not d: return
            req += d
        line = req.split(b'\r\n')[0].decode('latin1')
        path = line.split(' ')[1] if ' ' in line else '/'
        ua = [h for h in req.split(b'\r\n') if h.lower().startswith(b'user-agent')]
        log(a[0], line, ua[0].decode('latin1')[:60] if ua else '')
        if path.startswith('/stream.mjpg'):
            stream(c, path)
        elif path.startswith('/report'):
            log('RAPPORT', path)
            c.sendall(b'HTTP/1.0 204 No Content' + bytes([13, 10]) + b'Content-Length: 0' + bytes([13, 10, 13, 10]))
        elif path.startswith('/snapshot.jpg'):
            j = frame(int(time.time()) % 1000)
            c.sendall(b'HTTP/1.0 200 OK\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n' % len(j) + j)
        elif path == '/' or path.startswith('/?'):
            m = mode()
            log('page en mode', m)
            if m == 'top':
                stream(c, '/ (top)')
            else:
                body = ('<html><body style="margin:0;background:#000">%s</body></html>' % PAGE.get(m, PAGE['iframe'])).encode()
                c.sendall(b'HTTP/1.0 200 OK\r\nContent-Type: text/html\r\nContent-Length: %d\r\n\r\n' % len(body) + body)
        else:
            c.sendall(b'HTTP/1.0 404 Not Found\r\nContent-Length: 0\r\n\r\n')
    except OSError:
        pass
    finally:
        c.close()


srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(('127.0.0.1', PORT)); srv.listen(16)
log('serveur d\'essai MJPEG sur', PORT, 'mode', mode())
while True:
    c, a = srv.accept()
    threading.Thread(target=handle, args=(c, a), daemon=True).start()
