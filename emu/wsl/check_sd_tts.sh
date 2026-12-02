#!/usr/bin/env bash
# Après mise à jour : volumes montés, dossier des voix sur la SD et fichier de taille copié par upgrade.out.
cd ~/smeg/repo
python3 /mnt/c/SMEG/emu/wsl/vxsh.py artifacts/phase3/interactive.serial.sock 8 'devs' 'ls "/SDHC_TTS"' 'ls "/SD_DIR_TTS"' 'copy "/SYSTEM/Data_base/SD_DIR_TTS.bin.size"' 2>&1 | tr -cd '\11\12\15\40-\176' | grep -av "No CPU" | grep -a "^ *[0-9]* /\|TTS\|SIZE\|CRC\|ttsconf\|modules\|value\|^ls\|^copy" | grep -av "/i2s\|/sound\|/tyCo\|/Dev\|/spi\|/i2c" | head -60
