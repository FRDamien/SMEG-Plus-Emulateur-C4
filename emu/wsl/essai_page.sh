#!/usr/bin/env bash
# Git Bash (Windows) : réinstalle app-debug.apk sur le téléphone, relance le mode Waze, puis N réouvertures du
# mirror dans le SMEG émulé (Audio -> Internet court) avec la sonde début/fin de chargement (flux 2).
# Usage : essai_page.sh préfixe N   -> captures logs/screens/<préfixe>_<i>.png, sonde logs/sonde_<préfixe>.log
export MSYS_NO_PATHCONV=1
PRE=${1:-pg}; N=${2:-4}
ADB=${ADB:-"$LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe"}
$ADB shell am broadcast -n fr.smeg.mirror/.TestReceiver -a fr.smeg.mirror.TEST_WAZE --ez on false >/dev/null
$ADB install -r C:/SMEG/android/SmegMirror/app-debug.apk | tail -1
$ADB shell am broadcast -n fr.smeg.mirror/.TestReceiver -a fr.smeg.mirror.TEST_WAZE >/dev/null
$ADB forward tcp:8081 tcp:8080 >/dev/null
sleep 8
(wsl -e python3 /mnt/c/SMEG/emu/wsl/sonde_chargement.py $((N * 34 + 10)) > /c/SMEG/logs/sonde_$PRE.log 2>&1 &)
sleep 3
for i in $(seq 1 $N); do wsl -e bash /mnt/c/SMEG/emu/wsl/rouvre_mirror.sh 25 ${PRE}_$i >/dev/null; done
sleep 15
cat /c/SMEG/logs/sonde_$PRE.log
py -c "
from PIL import Image
for i in range(1, $N + 1):
    im = Image.open(r'C:/SMEG/logs/screens/${PRE}_%d.png' % i).convert('L'); h = im.histogram()
    print('${PRE}_%d' % i, 'noir %.0f%%' % (100 * sum(h[:10]) / sum(h)))"
$ADB shell cat /sdcard/Android/data/fr.smeg.mirror/files/journal.txt | grep bilan | tail -3
