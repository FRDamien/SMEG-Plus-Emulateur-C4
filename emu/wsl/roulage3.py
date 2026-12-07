#!/usr/bin/env python3
"""Émulateur seulement, paquet 06 (H1'', B1, B2a/CAVE_E). Usage : roulage3.py nom

Un seul passage sous gdb, vitesse forcée par moments (r9=50 en 0x04c0b5e0 de CheckInstSpeed) :
  A. arrêt : Réglages -> « Aide interactive » avec MIRR posé (vraie page qrc, rendue dans QEMU) ;
     diagnostic tactile À L'ARRÊT : clic au centre, points d'arrêt mousePressEvent (flux 2) et
     C_GUI_BaseWidget::eventFilter (on note this[0xb4] = mustAcceptEvents pour les clics souris) ;
  B. roulage (vitesse forcée) : même clic, mêmes points d'arrêt -> différence arrêt/roulage (B5) ;
  C. toujours en roulant : Audio, puis touche Internet COURTE (B1 = mirror) -> la vue doit être
     montrée par H1'' (pas de « Notice interdite ») ; position carrousel *(0x036776e4)+0x80 = 4 (B2a).
Les points d'arrêt de diagnostic (nombreux passages) ne sont posés que pendant les fenêtres de clic.
"""
import sys, time, socket, subprocess, os, threading
REPO = os.path.expanduser('~/smeg/repo'); sys.path.insert(0, REPO + '/emulation')
from run_usb_probe import RSP
P = REPO + '/artifacts/phase3/'; Q = P + 'interactive.qmp'
S = '/mnt/c/SMEG/logs/screens/'
nom = sys.argv[1] if len(sys.argv) > 1 else 'r06'

SPEED = 0x04c0b5e0
DIAG = {0x04d5a764: 'C_Addon_WebView::mousePressEvent', 0x0209baa0: 'C_GUI_BaseWidget::eventFilter'}
WATCH = {0x02712e90: 'CreateEmbeddedWebView', 0x02889d20: "H1'' entree", 0x02889d7c: "H1'' SHOW",
         0x02497a78: 'EGG2 (mirror)', 0x02889bf0: 'CAVE_E', 0x014dcf00: 'Internet origine'}


def ev(code, state):
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_set.py', Q, 'frontpanel-key-variant', '0'], capture_output=True)
    subprocess.run(['python3', '/mnt/c/SMEG/emu/wsl/qmp_set.py', Q, 'frontpanel-event', str((code << 8) | state)], capture_output=True)


def ui(*a): subprocess.run(['python3', 'emulation/ui_control.py', '--socket', Q, *a], cwd=REPO, capture_output=True)
def shot(n): ui('--screenshot', S + nom + '_' + n + '.ppm'); log('capture ' + n)


T0 = time.time()
def log(m): print('%6.1fs %s' % (time.time() - T0, m), flush=True)


r = RSP(P + 'interactive.gdb'); r.s.settimeout(2)
def mem(a, n=4):
    d = r.req(f'm{a:x},{n:x}'); return b'' if d.startswith('E') else bytes.fromhex(d)
def stop():
    r.s.sendall(b'\x03')
    try: r.recv()
    except Exception: pass


state = {'speed': False, 'diag': False, 'diag_set': False, 'mirr': False, 'end': False, 'n_ef': 0}


def hook(pc):
    """Exécuté dans le fil principal à chaque arrêt."""
    if pc == SPEED:
        if state['speed']: r.req('P9=00000032')
    elif pc == 0x0209baa0:
        t = int.from_bytes(mem(r.reg(5) + 8, 2) or b'\0\0', 'big')       # QEvent::type (Qt4 : +8)
        if t in (2, 3, 4):                                                 # press / release / dblclick
            this = r.reg(3)
            log('  eventFilter souris type %d this=%08x obj=%08x accept[0xb4]=%s' % (t, this, r.reg(4), mem(this + 0xb4, 1).hex()))
        state['n_ef'] += 1
    elif pc == 0x04d5a764:
        log('  >>> mousePressEvent de la vue web ATTEINT (this=%08x)' % r.reg(3))
    elif pc == 0x02712e90:
        log('  CreateEmbeddedWebView r4=%x r5=%x r7=%x' % (r.reg(4), r.reg(5), r.reg(7)))
        if state['mirr'] and r.reg(4) == 0x3e and r.reg(7) == 1:
            log('    -> MIRR ' + r.req('M377d700,4:4d495252'))
    else:
        log('  ' + WATCH.get(pc, hex(pc)) + ' r3=%08x r4=%08x' % (r.reg(3), r.reg(4)))
    sync()


def sync():
    """Pose / retrait des points d'arrêt de diagnostic, lecture du carrousel : toujours depuis ce fil."""
    if state.pop('carr', False): log('  carrousel ' + carrousel())
    if state['diag'] != state['diag_set']:
        for a in DIAG: r.req(('Z0,%x,4' if state['diag'] else 'z0,%x,4') % a)
        state['diag_set'] = state['diag']; log('  diag ' + ('ON' if state['diag'] else 'OFF') + ' (eventFilter vus : %d)' % state['n_ef'])


def carrousel():
    inst = int.from_bytes(mem(0x036776e4), 'big')
    return '%08x -> pos=%s' % (inst, mem(inst + 0x80, 2).hex() if inst else '?')


# --- scénario (minuteries ; les actions QMP ne touchent pas la socket gdb) ---
def at(t, f): threading.Timer(t, f).start()
def setk(k, v): return lambda: state.__setitem__(k, v)


plan = [
    (1, lambda: (ev(0x15, 1), ev(0x15, 2))), (20, lambda: (ev(0x17, 1), ev(0x17, 2))),
    (40, setk('mirr', True)), (41, lambda: ui('--settle', '0', '--click', '620', '150')),   # Aide interactive
    (75, lambda: shot('A_arret')),
    (80, setk('diag', True)), (82, lambda: ui('--settle', '0', '--click', '400', '240')), (92, setk('diag', False)),
    (95, setk('speed', True)), (150, lambda: shot('B_roule')),
    (155, setk('diag', True)), (157, lambda: ui('--settle', '0', '--click', '400', '240')), (167, setk('diag', False)),
    (170, lambda: shot('B_roule_apres_clic')),
    (175, lambda: (ev(0x15, 1), ev(0x15, 2))), (195, lambda: shot('C_audio_roule')),
    (200, lambda: (ev(0x1b, 1), ev(0x1b, 2))),                                              # Internet COURT
    (240, lambda: shot('C_internet_court_roule')), (241, setk('carr', True)),
    (245, setk('speed', False)), (290, lambda: shot('D_arret')), (295, setk('end', True)),
]

stop()
r.req('qSupported'); r.req('?'); r.req('Qqemu.PhyMemMode:1')
log('MIRR=0 ' + r.req('M377d700,4:00000000') + ' ; carrousel ' + carrousel())
for a in list(WATCH) + [SPEED]: r.req(f'Z0,{a:x},4')
for t, f in plan: at(t, f)
while not state['end']:
    r.send('c')
    try: r.recv()
    except socket.timeout:
        stop()
        sync()
        continue
    pc = r.reg(64)
    hook(pc)
    r.req(f'z0,{pc:x},4'); r.send('s'); r.recv(); r.req(f'Z0,{pc:x},4')
stop()
for a in list(WATCH) + list(DIAG) + [SPEED]: r.req(f'z0,{a:x},4')
log('carrousel fin ' + carrousel() + ' ; MIRR ' + mem(0x0377d700).hex())
r.send('c'); log('fin')
