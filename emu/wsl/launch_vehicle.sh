#!/usr/bin/env bash
# UI native + touches façade + véhicule simulé + SD vide (sans cartes) + panneau de boutons.
cd ~/smeg/repo
export SMEG_NAND=${SMEG_NAND:-$PWD/artifacts/phase3/nand-interactive.raw}
export SMEG_BENCH_KEY_PROFILE=1 SMEG_BENCH_VEHICLE=1 SMEG_BENCH_ECU=1 SMEG_BENCH_BODY_CONFIG=1 SMEG_BENCH_ECO_OFF=1
export SMEG_SD_MEDIA=${SMEG_SD_MEDIA:-$PWD/artifacts/phase4/sd-mapless.raw}
export SMEG_SD_WORKING_MEDIA=${SMEG_SD_WORKING_MEDIA:-$PWD/artifacts/phase4/sd-card.raw}
export TZ=Europe/Paris
rm -f artifacts/phase3/interactive.serial.log
# Langue vehicule simulee (BSI_INF_PROFILS 0x260 -> NET0f), envoyee des le demarrage :
# octet0 = 0x80 (langue disponible) | code<<2 ; octet1 = 0x04 (fonctions disponibles).
if [ -n "${SMEG_VEH_LANG:-}" ]; then
  B0=$(printf %02x $(( 0x80 | (SMEG_VEH_LANG << 2) )))
  python3 /mnt/c/SMEG/emu/wsl/qmp_set.py artifacts/phase3/interactive.qmp bench-can "0f:${B0}040000000000" > artifacts/phase3/veh_lang.log 2>&1 &
fi
# Façade virtuelle : C4 (PANEL=c4, défaut) ou celle de l auteur (PANEL=orig) ; une seule fenêtre à la fois
pkill -f "c4_panel.py|front_panel.py" 2>/dev/null
# Pendant une mise à jour par clé USB (SMEG_USB_MEDIA défini), pas de façade : rien ne doit être pressé pendant le flash.
[ -n "${SMEG_USB_MEDIA:-}" ] && PANEL=${PANEL:-none}
if [ "${PANEL:-c4}" = none ]; then
  :
elif [ "${PANEL:-c4}" = c4 ]; then
  ( sleep 8; python3 /mnt/c/SMEG/emu/wsl/c4_panel.py --socket artifacts/phase3/interactive.qmp > artifacts/phase3/front-panel.log 2>&1 ) &
else
  ( sleep 8; python3 emulation/front_panel.py --socket artifacts/phase3/interactive.qmp > artifacts/phase3/front-panel.log 2>&1 ) &
fi
# Console série interactive (shell VxWorks via emu/wsl/vxsh.py) ET journalisée dans interactive.serial.log
P=$PWD/artifacts/phase3
rm -f $P/interactive.serial.sock
export SMEG_SERIAL=chardev:ser0
exec bash emulation/launch_ui.sh -name "${SMEG_TITLE:-SMEG+ 5.43.A.R2 (vehicule simule)}" -rtc base=localtime,clock=host \
  -chardev socket,id=ser0,path=$P/interactive.serial.sock,server=on,wait=off,logfile=$P/interactive.serial.log
