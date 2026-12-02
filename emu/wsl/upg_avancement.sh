#!/usr/bin/env bash
# Pseudo-avancement de la mise à jour native en cours dans l'émulateur (estimation d'après le journal série).
#   upg_avancement.sh            (une ligne)
# Repères mesurés sur une passe complète (2026-12-02) : thème = blocs 10624 -> 42480, application = 851 fichiers.
P=$HOME/smeg/repo/artifacts/phase3; LOG=$P/interactive.serial.log
pgrep -f qemu-system >/dev/null || { echo "émulateur arrêté (redémarrage entre deux passes ?)"; tail -2 $(ls -t /tmp/upg_full_mirror.log /tmp/upg_full_final.log /tmp/upg_full.log /tmp/upg_run.log 2>/dev/null | head -1) 2>/dev/null; exit 0; }
T=$(tr -cd '\11\12\15\40-\176' < "$LOG")
pct=1; ph="démarrage"; det=""
grep -q "UpgradeStart" <<<"$T" && { pct=3; ph="contrôles de la clé USB"; }
grep -q "Renesas Upgrade" <<<"$T" && { pct=8; ph="noyau et micro de façade"; }
b=$(grep -o "leggo un Blocco [0-9]*" <<<"$T" | tail -1 | grep -o "[0-9]*$")
if [ -n "$b" ]; then pct=$(( 10 + 15 * (b - 10624) / (42480 - 10624) )); ph="écriture du thème Citroën"; det="bloc $b/42480"; fi
n=$(grep -c "(UntarBlock)" <<<"$T")
if [ "$n" -gt 0 ]; then
  pct=$(( 26 + 62 * n / 851 )); ph="copie de l'application"; det="$n/851 fichiers, dernier : $(grep -o '(UntarBlock): [^ ]*' <<<"$T" | tail -1 | sed 's/(UntarBlock): //' | sed 's#.*/\(.*/.*\)$#\1#')"
fi
grep -q "BIG_SKIN\|UpgradeOneSkin" <<<"$T" && { pct=90; ph="thèmes de l'interface"; det=""; }
grep -q "End Untar" <<<"$T" && grep -q "BIG_SKIN" <<<"$T" && { pct=93; ph="configuration, carte SD, voix, notices"; det="(peu de détail dans le journal)"; }
grep -q "End of upgrade" <<<"$T" && { pct=99; ph="fin de passe, redémarrage"; det=""; }
grep -q "DownloadAllSymbol(.*abs_symbols_nav" <<<"$T" && { pct=100; ph="APPLICATION DÉMARRÉE"; det=""; }
[ $pct -gt 100 ] && pct=100; [ $pct -lt 0 ] && pct=0
bar=$(printf '%*s' $((pct / 4)) '' | tr ' ' '#')$(printf '%*s' $((25 - pct / 4)) '' | tr ' ' '-')
pid=$(pgrep -f qemu-system | head -1); el=$(( $(ps -o etimes= -p $pid) / 60 ))
R=$(ls -t /tmp/upg_full_mirror.log /tmp/upg_full_final.log /tmp/upg_full.log /tmp/upg_run.log 2>/dev/null | head -1); passe=$(( $(grep -c "boot [1-9][0-9]* :" $R 2>/dev/null) + 1 ))
echo "[$bar] $pct %  passe $passe, $el min  |  $ph${det:+  —  $det}"
