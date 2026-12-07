#!/usr/bin/env bash
# Branche à chaud un « téléphone USB » CDC-EEM (périphérique QEMU usb-eem) sur une instance SMEG DÉJÀ lancée,
# via QMP. NE MARCHE QU'AVEC le binaire du build séparé ~/smeg/qemu-eem-build/qemu-system-ppc (slirp + usb-eem) :
# le binaire actuel ~/smeg/repo/build/qemu/qemu-system-ppc n'a ni usb-eem ni slirp (configure --disable-slirp).
#
#   brancher_eem.sh            branche (retire d'abord la clé USB si elle occupe l'unique port EHCI)
#   brancher_eem.sh --etat     affiche info usb / info network
#   brancher_eem.sh --retirer  débranche usb-eem et supprime le netdev
#
# Variables :
#   SOCK=...          prise QMP (défaut ~/smeg/repo/artifacts/phase3/interactive.qmp)
#   MODE=smeg         (défaut) réseau 192.168.0.0/24, hôte WSL = 192.168.0.2 : c'est l'adresse que l'appli NAV attend
#                     (D_Connect : ifconfig "cdc0 192.168.0.1 netmask 255.255.255.252 up", pare-feu sur 192.168.0.2:8080)
#   MODE=slirp        réseau QEMU classique 10.0.2.0/24, hôte WSL = 10.0.2.2 (DHCP de slirp ; le SMEG ne lance pas de DHCP sur cdc0)
#   GARDER_CLE=1      ne pas retirer la clé USB (benchusb) ; échouera si le port unique est occupé
#   HOSTFWD="tcp:127.0.0.1:2323-:23"   redirections hôte->SMEG (telnet ipcom sur 23 ; liste séparée par des espaces)
#   GUESTFWD="tcp:10.0.2.4:8080-cmd:nc 172.23.192.1 8080"   règle guestfwd brute facultative (MODE=slirp seulement :
#                     en MODE=smeg le SMEG est en /30 et ne voit que 192.168.0.2). Serveur sous WINDOWS : préférer un relais
#                     dans WSL 127.0.0.1:8080 -> <passerelle WSL>:8080 (adb forward n'écoute que sur 127.0.0.1 côté Windows).
#   DEBUG=1           trace EEM du périphérique sur la sortie d'erreur de QEMU (journal du lanceur)
#
# Le serveur HTTP (SmegMirror TestServer, python -m http.server 8080...) doit écouter dans WSL sur 127.0.0.1:8080 ou 0.0.0.0:8080 :
# slirp renvoie les connexions du SMEG vers l'adresse « hôte » (192.168.0.2 ou 10.0.2.2) sur la boucle locale de WSL.
set -euo pipefail
SOCK=${SOCK:-$HOME/smeg/repo/artifacts/phase3/interactive.qmp}
MODE=${MODE:-smeg}
HOSTFWD=${HOSTFWD:-tcp:127.0.0.1:2323-:23}
ACTION=${1:-brancher}

case "$MODE" in
  smeg)  NETOPTS='{"net":"192.168.0.0/24","host":"192.168.0.2","dns":"192.168.0.3","dhcpstart":"192.168.0.10"}'
         HOTE=192.168.0.2 ;;
  slirp) NETOPTS='{"net":"10.0.2.0/24","host":"10.0.2.2","dns":"10.0.2.3"}'
         HOTE=10.0.2.2 ;;
  *) echo "MODE inconnu : $MODE" >&2; exit 2 ;;
esac
GUESTFWD=${GUESTFWD:-}

[ -S "$SOCK" ] || { echo "Prise QMP absente : $SOCK (instance non lancée ?)" >&2; exit 1; }

python3 - "$SOCK" "$ACTION" "$NETOPTS" "$HOSTFWD" "$GUESTFWD" "${GARDER_CLE:-0}" "${DEBUG:-0}" <<'EOF'
import json, socket, sys, time
sock, action, netopts, hostfwd, guestfwd, garder_cle, debug = sys.argv[1:8]
s = socket.socket(socket.AF_UNIX); s.connect(sock); f = s.makefile("rw")
f.readline()
def qmp(cmd, **args):
    m = {"execute": cmd}
    if args: m["arguments"] = args
    f.write(json.dumps(m) + "\n"); f.flush()
    while True:
        r = json.loads(f.readline())
        if "return" in r or "error" in r:
            return r
def hmp(line):
    return qmp("human-monitor-command", **{"command-line": line}).get("return", "")
qmp("qmp_capabilities")
if action == "--etat":
    print(hmp("info usb")); print(hmp("info network")); sys.exit(0)
if action == "--retirer":
    print("device_del eem0dev :", qmp("device_del", id="eem0dev"))
    time.sleep(1)
    print("netdev_del eem0 :", qmp("netdev_del", id="eem0")); sys.exit(0)
# 1. le binaire connaît-il usb-eem ?
r = qmp("device-list-properties", typename="usb-eem")
if "error" in r:
    sys.exit("ERREUR : ce QEMU n'a pas usb-eem (lancer avec ~/smeg/qemu-eem-build/qemu-system-ppc) : %s" % r["error"]["desc"])
print("USB avant :\n" + hmp("info usb"))
# 2. le contrôleur EHCI du SMEG n'a qu'UN port : libérer la clé si besoin
if garder_cle != "1" and "benchusb" in hmp("info qtree"):
    print("Retrait de la clé USB (benchusb) :", qmp("device_del", id="benchusb"))
    time.sleep(2)
# 3. netdev user (slirp)
args = dict(type="user", id="eem0", **json.loads(netopts))
if hostfwd.strip():
    args["hostfwd"] = [{"str": h} for h in hostfwd.split()]
if guestfwd.strip():
    args["guestfwd"] = [{"str": guestfwd}]
r = qmp("netdev_add", **args)
print("netdev_add :", r)
if "error" in r and "Duplicate" not in r["error"]["desc"]:
    sys.exit("ERREUR netdev_add (QEMU compilé sans slirp ?)")
# 4. le périphérique EEM (même bus que la clé : bus USB par défaut de la machine)
dev = {"driver": "usb-eem", "id": "eem0dev", "netdev": "eem0"}
if debug == "1":
    dev["debug"] = True
r = qmp("device_add", **dev)
print("device_add usb-eem :", r)
time.sleep(1)
print("USB après :\n" + hmp("info usb"))
print(hmp("info network"))
if "error" in r:
    sys.exit(1)
EOF

[ "$ACTION" = brancher ] || exit 0
cat <<EOF

Branché. Côté SMEG (shell VxWorks, emu/wsl/vxsh.py), si l'appli n'a pas déjà configuré cdc0 :
  usb2CdcEemDebug = 2                      (traces EEM, facultatif)
  ifconfig "cdc0 192.168.0.1 netmask 255.255.255.252 up"     (MODE=smeg ; MODE=slirp : "cdc0 10.0.2.15 netmask 255.255.255.0 up")
  ping "$HOTE"
  ipcom_sysvar_set "ipdnsc.primaryns", "$HOTE", 1            (URL du mirror = http://$HOTE:8080/)
Serveur côté WSL : un serveur sur le port 8080 de WSL est vu par le SMEG en http://$HOTE:8080/
EOF
