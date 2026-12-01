#!/usr/bin/env bash
# Arrête proprement la session interactive (QEMU + façade + scripts d'attente).
R=~/smeg/repo
pkill -f "c4_panel.py|front_panel.py" 2>/dev/null
pkill -f "launch_c4.sh|launch_vehicle.sh" 2>/dev/null
bash /mnt/c/SMEG/emu/wsl/qmon.sh $R/artifacts/phase3/interactive.monitor "quit" >/dev/null 2>&1
for i in $(seq 1 20); do pgrep -f qemu-system >/dev/null || break; sleep 1; done
pgrep -f qemu-system >/dev/null && { pkill -f qemu-system; sleep 2; }
pgrep -af "qemu-system|c4_panel" | grep -v pgrep || echo "arrete"
# Logo de marque écrit pendant cette session (launch_c4.sh) : l'image de référence C4 le reçoit une fois,
# sinon chaque lancement FRESH=1 repartirait d'une NAND sans logo (logo Peugeot par défaut au démarrage).
C=$R/artifacts/c4
if grep -q "logo citroen ecrit" $R/artifacts/phase3/c4_late.log 2>/dev/null && [ ! -e $C/.pristine_logo ] && [ -f $C/nand-c4.raw ]; then
  cp $C/nand-c4.raw $C/nand-c4.pristine.raw && touch $C/.pristine_logo && echo "image de reference C4 mise a jour avec le logo"
fi
