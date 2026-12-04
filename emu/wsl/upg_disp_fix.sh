#!/usr/bin/env bash
# Contournement émulateur : pendant la mise à jour, la tâche d'affichage tUpgDisp (prio 100) attend en boucle le
# mot « image terminée » du GPU (WaitForPreviousFrame -> PollForValue, non écrit par le modèle PowerVR) et affame
# les tâches d'écriture (UpgTarWrtTask 155, FTCMP FlashFX 255) -> mise à jour figée. On baisse sa priorité à 250.
# Déclencheur : on n'attend aucun message du journal (VxWorks en perd) ; tant qu'un script de mise à jour tourne,
# Si le pont GL automatique (patch_pvr_frame_done, SMEG_UPGRADE_GL_AUTO=1) est actif, l'écran bleu s'affiche
# et ce contournement est inutile : on ne fait rien. Sinon, après 4 min de démarrage, on essaie toutes les 60 s sur l'émulateur courant ; une fois réussi, on attend le démarrage suivant (nouveau PID).
cd ~/smeg/repo; S=artifacts/phase3/interactive.serial.sock; DONE=""
while pgrep -f "bash /mnt/c/SMEG/emu/wsl/upg_(cycle|full|finish|continue|run).sh" >/dev/null; do
  Q=$(pgrep -f "qemu-system-ppc" | head -1)
  if [ -n "$Q" ] && [ "$Q" != "$DONE" ] && grep -aq "updater GL bridge bound" $HOME/smeg/repo/artifacts/phase3/interactive.window.log 2>/dev/null; then
    echo "$(date +%T) qemu $Q : pont GL de upgrade.out actif (SMEG_UPGRADE_GL_AUTO) -> pas de contournement"; DONE=$Q
  elif [ -n "$Q" ] && [ "$Q" != "$DONE" ] && [ -S $S ] && [ $(ps -o etimes= -p $Q) -gt 240 ]; then
    if python3 /mnt/c/SMEG/emu/wsl/vxsh.py $S 10 'taskPrioritySet(taskNameToId("tUpgDisp"),250)' 2>/dev/null \
         | tr -cd '\11\12\15\40-\176' | grep -aq "value = 0 = 0x0"; then
      echo "$(date +%T) qemu $Q : tUpgDisp -> 250"; DONE=$Q
    fi
  fi
  sleep 60
done
