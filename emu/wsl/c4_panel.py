#!/usr/bin/env python3
"""Façade virtuelle Citroën C4 Picasso II pour l'émulateur SMEG+ (QEMU uniquement, aucune E/S véhicule).

Disposition calquée sur la voiture (photos 2026-11-24) :
  gauche : Ventilation, Voiture, Audio, Navigation      droite : Réglages, Internet, Téléphone
Codes de touches relevés par trace du firmware (C_BCM_KIM::HandleKbdEvent_NotDiag_NotEC) :
  0x18 clim 'X', 0x1a voiture 'K', 0x15 audio 'A', 0x16 nav 'B', 0x17 réglages 'C',
  0x1b internet 'F', 0x14 téléphone 'J', 0x3e source 'O' ;
  0x30 = bouton d'ordinateur de bord en bout de manette du comodo (transmis par le micro de façade,
  C_KEYBOARD_FMUX base 0x1b9 ; repack/comodo_plan.md).
Appui court / appui long comme sur la vraie façade : le micro de façade envoie (touche, état)
  état 1 = appui, 2 = relâchement court, 4 = appui long (seuil LONG_S, émis pendant qu'on tient).
  Clic bref -> 1 puis 2 ; bouton maintenu >= LONG_S -> 1 puis 4 (rien au relâchement).
  Clic droit = appui long immédiat (1 puis 4), pratique pour les tests.
Usage : c4_panel.py [--socket artifacts/phase3/interactive.qmp]
"""
import argparse
import json
import socket
import threading
import time

import queue

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

LEFT = [("Ventilation", 0x18), ("Voiture", 0x1A), ("Audio", 0x15), ("Navigation", 0x16)]
RIGHT = [("Réglages", 0x17), ("Internet", 0x1B), ("Téléphone", 0x14)]
BOTTOM = [("Source", 0x3E), ("Comodo (ordi. bord)", 0x30)]
LONG_S = 1.5  # seuil d'appui long (s), valeur de banc : le seuil réel est dans le micro de façade


class Qmp:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()

    def cmd(self, execute, arguments):
        with self.lock:
            s = socket.socket(socket.AF_UNIX)
            s.settimeout(10)
            s.connect(self.path)
            f = s.makefile("rw")
            f.readline()
            f.write('{"execute":"qmp_capabilities"}\n')
            f.flush()
            f.readline()
            f.write(json.dumps({"execute": execute, "arguments": arguments}) + "\n")
            f.flush()
            while True:
                r = json.loads(f.readline())
                if "return" in r or "error" in r:
                    s.close()
                    return r

    def event(self, code, status):
        """Un événement façade (touche, état) : 1 appui, 2 relâchement court, 4 appui long."""
        self.cmd("qom-set", {"path": "/machine", "property": "frontpanel-key-variant", "value": 0})
        r = self.cmd("qom-set", {"path": "/machine", "property": "frontpanel-event",
                                 "value": (code << 8) | status})
        return r["error"].get("desc", "erreur") if "error" in r else None

    def key(self, code, long_press=False):
        for status in ((1, 4) if long_press else (1, 2)):
            err = self.event(code, status)
            if err:
                return err
            time.sleep(0.4)
        return None


class Panel(Gtk.Window):
    def __init__(self, qmp):
        super().__init__(title="Façade C4 Picasso (virtuelle)")
        self.qmp = qmp
        self.set_border_width(10)
        grid = Gtk.Grid(column_spacing=40, row_spacing=6)
        self.add(grid)
        for col, items in ((0, LEFT), (1, RIGHT)):
            for row, (name, code) in enumerate(items):
                grid.attach(self.button(name, code), col, row, 1, 1)
        for i, (name, code) in enumerate(BOTTOM):
            grid.attach(self.button(name, code), i, 5, 1, 1)
        self.held = {}
        self.todo = queue.Queue()
        threading.Thread(target=self.worker, daemon=True).start()
        self.status = Gtk.Label(label="Attendre l'écran SMEG. Tenir %.1f s ou clic droit = appui long." % LONG_S)
        grid.attach(self.status, 0, 6, 2, 1)
        self.connect("destroy", Gtk.main_quit)

    def button(self, name, code):
        b = Gtk.Button(label=name)
        b.set_size_request(150, 44)
        b.connect("button-press-event", lambda _b, ev: self.down(name, code, ev))
        b.connect("button-release-event", lambda _b, ev: self.up(name, code, ev))
        return b

    def send(self, name, code, status, label):
        """Envoi ordonné (file unique) pour garder l'ordre appui -> long/relâchement."""
        self.todo.put((name, code, status, label))

    def worker(self):
        while True:
            name, code, status, label = self.todo.get()
            try:
                err = self.qmp.event(code, status)
            except OSError as e:
                err = str(e)
            GLib.idle_add(self.status.set_text, "%s : %s" % (name, err or label))

    def down(self, name, code, ev):
        if ev.button == 3:  # clic droit : appui long immédiat
            self.send(name, code, 1, "appui")
            self.send(name, code, 4, "APPUI LONG envoyé")
            return True
        if ev.button != 1:
            return False
        self.held[code] = GLib.timeout_add(int(LONG_S * 1000), self.long_fired, name, code)
        self.send(name, code, 1, "appui… (tenir %.1f s = appui long)" % LONG_S)
        return False

    def long_fired(self, name, code):
        self.held[code] = None  # seuil atteint : l'appui long part pendant qu'on tient
        self.send(name, code, 4, "APPUI LONG envoyé")
        return False

    def up(self, name, code, ev):
        if ev.button != 1 or code not in self.held:
            return False
        t = self.held.pop(code)
        if t is not None:  # relâché avant le seuil : appui court
            GLib.source_remove(t)
            self.send(name, code, 2, "appui court envoyé")
        return False


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--socket", default="artifacts/phase3/interactive.qmp")
    a = p.parse_args()
    Panel(Qmp(a.socket)).show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
