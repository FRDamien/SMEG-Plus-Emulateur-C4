#!/usr/bin/env bash
# Contournement émulateur : pendant la mise à jour, la tâche d'affichage tUpgDisp (prio 100) boucle sur
# vxTimeBaseGet et affame les tâches d'écriture (UpgTarWrtTask 155, FTCMP FlashFX 255) -> mise à jour figée
# (constaté 2026-12-02, débloqué immédiatement par taskPrioritySet). Ce guetteur baisse sa priorité à 250
# à chaque démarrage tant qu'une mise à jour tourne. Arrêt : quand upg_cycle.sh n'est plus là.
cd ~/smeg/repo; S=artifacts/phase3/interactive.serial.sock
while pgrep -f "bash /mnt/c/SMEG/emu/wsl/upg_(cycle|full|finish|continue|run).sh" >/dev/null; do
  if [ -S $S ] && tr -cd '\11\12\15\40-\176' < artifacts/phase3/interactive.serial.log 2>/dev/null | grep -aq "StaticUpgradeDisplayTask"; then
    python3 /mnt/c/SMEG/emu/wsl/vxsh.py $S 15 'taskPrioritySet(taskNameToId("tUpgDisp"),250)' 2>/dev/null | tr -cd '\11\12\15\40-\176' | grep -aq "value = 0 = 0x0" \
      && { echo "$(date +%T) tUpgDisp -> 250"; while [ -S $S ] && pgrep -f qemu-system >/dev/null; do sleep 5; done; }
  fi
  sleep 15
done
