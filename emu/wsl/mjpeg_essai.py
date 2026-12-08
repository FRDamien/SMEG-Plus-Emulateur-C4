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
