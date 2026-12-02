#!/usr/bin/env bash
# Attend le démarrage de l'appli (journal série neuf) puis N images rendues (pont GL) ; max ~12 min.
N=${1:-6}; P=~/smeg/repo/artifacts/phase3
for i in $(seq 1 120); do grep -qa "DownloadAllSymbol(.*abs_symbols_nav" $P/interactive.serial.log 2>/dev/null && break; sleep 3; done
for i in $(seq 1 120); do n=$(grep -c swap $P/interactive.window.log 2>/dev/null || echo 0); [ "$n" -ge "$N" ] && { echo "IHM prête ($n images)"; exit 0; }; sleep 5; done
echo "délai dépassé ($n images)"; exit 1
