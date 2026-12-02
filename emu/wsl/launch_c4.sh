#!/usr/bin/env bash
# Variante Citroën C4 Picasso (image artifacts/c4/nand-c4.raw construite par populate_c4.sh).
#   FRESH=1      repart de la NAND intacte (et d'une copie neuve de la carte SD)
#   SD_FULL=0    carte SD vide au lieu de la carte complète (langues/voix)
#   CLIM=<hex>   message ETAT_CLIM_AV simulé (vide = aucun) ; TEMP_EXT=<°C> température extérieure
#   TRACE=1      GDB attaché au démarrage (journal artifacts/phase3/boot_trace.log)
R=$HOME/smeg/repo
[ "${FRESH:-0}" = 1 ] && cp $R/artifacts/c4/nand-c4.pristine.raw $R/artifacts/c4/nand-c4.raw
export SMEG_NAND=$R/artifacts/c4/nand-c4.raw
if [ "${SD_FULL:-1}" = 1 ] && [ -f $R/artifacts/phase4/sd-full.raw ]; then
  export SMEG_SD_MEDIA=$R/artifacts/phase4/sd-full.raw SMEG_SD_WORKING_MEDIA=$R/artifacts/c4/sd-c4.raw
  [ "${FRESH:-0}" = 1 ] && rm -f $R/artifacts/c4/sd-c4.raw
fi
# Langue BSI simulée : 0 = français (BSI_INF_PROFILS, envoyée dès le démarrage par launch_vehicle.sh)
export SMEG_VEH_LANG=${SMEG_VEH_LANG-0}
export SMEG_TITLE="SMEG+ 5.43.A.R2 - Citroen C4 Picasso (GRAPHIC)"
# Pas de message clim au démarrage : reçu trop tôt, il fait refuser la touche clim (constat 2026-12-01).
export SMEG_BENCH_CLIM=
# ETAT_CLIM_AV (NET 0x28) envoyé une fois l'IHM prête : D0=03 (typage invalide -> ignoré ; un typage valide
# bascule la page en réglage du typage), D3/D4 consignes G/D, index i -> 15.5 + 0.5*i °C (0x0d = 22.0 °C).
CLIM=${CLIM-0300000d0d0000}
(
  P=$R/artifacts/phase3; sleep 5
  for i in $(seq 1 200); do grep -qa "DownloadAllSymbol(.*abs_symbols_nav" $P/interactive.serial.log 2>/dev/null && break; sleep 3; done
  sleep 60
  cd $R
  python3 emulation/ui_control.py --socket $P/interactive.qmp --vehicle-network healthy --stationary \
    ${TEMP_EXT:+--temperature $TEMP_EXT} > $P/c4_late.log 2>&1
  python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $P/interactive.qmp frontpanel-key-variant 0 >> $P/c4_late.log 2>&1
  [ -n "$CLIM" ] && { sleep 20; python3 /mnt/c/SMEG/emu/wsl/qmp_set.py $P/interactive.qmp bench-can "28:$CLIM" >> $P/c4_late.log 2>&1; }
  # Logo de démarrage : zone NAND vide (« filename [] ») -> image Peugeot par défaut. Écriture du logo de la marque
  # par la fonction native du diagnostic (logo_citroen.sh), une seule fois : la NAND le garde ensuite.
  if tr -cd '\11\12\15\40-\176' < $P/interactive.serial.log | grep -q 'filename \[\]'; then
    bash /mnt/c/SMEG/emu/wsl/logo_citroen.sh >> $P/c4_late.log 2>&1 && echo "logo citroen ecrit" >> $P/c4_late.log
  fi
  echo "etat vehicule envoye" >> $P/c4_late.log
) &
if [ "${TRACE:-0}" = 1 ]; then
  rm -f $R/artifacts/phase3/interactive.gdb
  ( GDB_TARGETS=${GDB_TARGETS:-} bash /mnt/c/SMEG/emu/wsl/trace_boot.sh /mnt/c/SMEG/emu/wsl/gdb_lang_py.gdb 420 $R/artifacts/phase3/boot_trace.log > /dev/null 2>&1 ) &
fi
exec bash /mnt/c/SMEG/emu/wsl/launch_vehicle.sh
