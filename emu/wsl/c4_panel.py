#!/usr/bin/env python3
"""Façade virtuelle Citroën C4 Picasso II pour l'émulateur SMEG+ (QEMU uniquement, aucune E/S véhicule).

Disposition calquée sur la voiture (photos 2026-11-24) :
  gauche : Ventilation, Voiture, Audio, Navigation      droite : Réglages, Internet, Téléphone
Codes de touches relevés par trace du firmware (C_BCM_KIM::HandleKbdEvent_NotDiag_NotEC) :
  0x18 clim 'X', 0x1a voiture 'K', 0x15 audio 'A', 0x16 nav 'B', 0x17 réglages 'C',
  0x1b internet 'F', 0x14 téléphone 'J', 0x3e source 'O'.
Usage : c4_panel.py [--socket artifacts/phase3/interactive.qmp]
"""
import argparse
import json
import socket
import threading
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

LEFT = [("Ventilation", 0x18), ("Voiture", 0x1A), ("Audio", 0x15), ("Navigation", 0x16)]
RIGHT = [("Réglages", 0x17), ("Internet", 0x1B), ("Téléphone", 0x14)]
BOTTOM = [("Source", 0x3E)]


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

    def key(self, code):
        prop = {"path": "/machine", "property": "frontpanel-key-variant", "value": 0}
        self.cmd("qom-set", prop)
        for status in (1, 2):  # appui puis relâchement
            r = self.cmd("qom-set", {"path": "/machine", "property": "frontpanel-event",
                                     "value": (code << 8) | status})
            if "error" in r:
                return r["error"].get("desc", "erreur")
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
        self.status = Gtk.Label(label="Attendre l'écran SMEG avant d'appuyer.")
        grid.attach(self.status, 0, 6, 2, 1)
        self.connect("destroy", Gtk.main_quit)

    def button(self, name, code):
        b = Gtk.Button(label=name)
        b.set_size_request(150, 44)
        b.connect("clicked", lambda _b: self.press(name, code))
        return b

    def press(self, name, code):
        self.status.set_text("%s…" % name)

        def work():
            try:
                err = self.qmp.key(code)
            except OSError as e:
                err = str(e)
            GLib.idle_add(self.status.set_text, "%s : %s" % (name, err or "envoyé"))
        threading.Thread(target=work, daemon=True).start()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--socket", default="artifacts/phase3/interactive.qmp")
    a = p.parse_args()
    Panel(Qmp(a.socket)).show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
