#!/usr/bin/env bash
# Image NAND "Citroën C4 Picasso" : thèmes G7 (B78), skin GRAPHIC 101, Vehicle_Brand=2 (citroen).
set -euo pipefail
cd ~/smeg/repo
SKIN=${SKIN:-101}; W=artifacts/c4; rm -rf $W; mkdir -p $W
# 1) seed_harmony avec la table G7 au lieu de A9 (copie modifiée, l'original n'est pas touché)
sed -e "s|HARMONY/A9.bigharmony.ini|HARMONY/G7.bigharmony.ini|" \
    -e "s|list_name = 'LIST_AUDIO_BT' if args.profile == 'audio256' else 'LIST_NAV'|list_name = 'LIST'|" \
    -e "s|'scope': 'A9 '|'scope': 'G7 '|" emulation/seed_harmony.py > $W/seed_harmony_g7.py
grep -q "G7.bigharmony.ini" $W/seed_harmony_g7.py && grep -q "list_name = 'LIST'" $W/seed_harmony_g7.py
# 2) fichiers des volumes (bases d'usine copiées dans USER_DATA)
python3 emulation/prepare_payloads.py --output $W/payloads > $W/prepare.json
# 3) marque Citroën dans la copie de up_config.sqlite
python3 - $W/payloads/USER_DATA/user_data/sqlite/up_config.sqlite ${BRAND:-2} <<'PY'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1])
before=c.execute("SELECT IntValue FROM UP_Keys WHERE Section='diag' AND Name='Vehicle_Brand' AND Idx=0").fetchall()
n=c.execute("UPDATE UP_Keys SET IntValue=?  WHERE Section='diag' AND Name='Vehicle_Brand' AND Idx=0",(int(sys.argv[2]),)).rowcount
assert n==1, n; c.commit()
assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
print('Vehicle_Brand', before, '->', c.execute("SELECT IntValue FROM UP_Keys WHERE Section='diag' AND Name='Vehicle_Brand'").fetchall())
PY
# 3b) Écran LCD de combiné présent (C4 Picasso II : la clim s'affiche sur l'écran panoramique, constat utilisateur).
#     C_HMI_CLIMATE_APP_BASE lit "configuration/display/LCD_Display" (GetDiagOptionLCDDisplay @024d5970) ;
#     si vrai, la clim ne s'affiche plus dans la barre d'état du SMEG (HandleSystemMessage, cmd 2/3).
python3 - $W/payloads/USER_DATA/user_data/sqlite/up_config.sqlite <<'PY'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1])
n=c.execute("UPDATE UP_Keys SET IntValue=1 WHERE Section='display' AND Name='LCD_Display' AND Idx=0").rowcount
assert n==1, n; c.commit()
assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
print('LCD_Display ->', c.execute("SELECT IntValue FROM UP_Keys WHERE Section='display' AND Name='LCD_Display'").fetchall())
PY
# 3c) Bouton recyclage (présent sur la voiture, photo 2026-11-24) : C_BCM_CLIM_CONFIG::IsAirRecyclingAllowed
#     @016505d4 renvoie vrai si la clé Air_conditioning/air_recycling_present vaut 0 (valeur d'usine : 1).
python3 - $W/payloads/USER_DATA/user_data/sqlite/up_config.sqlite <<'PY2'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1])
n=c.execute("UPDATE UP_Keys SET IntValue=0 WHERE Section='Air_conditioning' AND Name='air_recycling_present' AND Idx=0").rowcount
assert n==1, n; c.commit()
assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
print('air_recycling_present ->', c.execute("SELECT IntValue FROM UP_Keys WHERE Section='Air_conditioning' AND Name='air_recycling_present'").fetchall())
PY2
# 3d) Antivol : VIN mémorisé d'usine = "VF3" + 0xFE (VIS « livraison ») -> C_BCM_ANTITHEFT::SetState attend le VIN
#     réseau, absent du banc -> panique WAITING_VIN_TIMEOUT => Jammed mode (constat 2026-12-01 12:19).
#     VIS (idx 9..16) = 0xFF : IsManufacturedVIS @015aa6c4 vrai -> état 6, pas de contrôle. Émulateur uniquement.
python3 - $W/payloads/USER_DATA/user_data/sqlite/up_config.sqlite <<'PY3'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1])
n=c.execute("UPDATE UP_Keys SET IntValue=-1 WHERE Section='supervisor' AND Name='VIN' AND Idx BETWEEN 9 AND 16").rowcount
assert n==8, n
# WMI « VF3 » (Peugeot) -> « VF7 » (Citroën) : le portail Internet choisit la marque d'après le VIN
# (internet_default/portal/index.html, getTrademark : VF7 -> AC Citroën, sinon Peugeot). Idx 2 = '7'.
assert c.execute("UPDATE UP_Keys SET IntValue=55 WHERE Section='supervisor' AND Name='VIN' AND Idx=2").rowcount==1
c.commit()
assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
print('VIN ->', [r[0] for r in c.execute("SELECT IntValue FROM UP_Keys WHERE Section='supervisor' AND Name='VIN' ORDER BY Idx")])
PY3
# 3e) Page « Voiture » = conso + boutons (dont Check), constat utilisateur 2026-12-01. C_HMI_DRIVE_CONFIGURATION_MANAGEMENT::CheckZ0
#     @02509624 : Trip(1)=1 + Push(3)=1 + Hybride=0 -> Z0 0 (WithPushAndOdb) ; Trip=0 -> 0x26 (PushAlone, page Paramétrage).
#     Trip = trip_computer/Trip_page_activation (C_BCM_DRIVE_CONFIG::StartUp @016143e0), usine 0.
python3 - $W/payloads/USER_DATA/user_data/sqlite/up_config.sqlite <<'PY4'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1])
n=c.execute("UPDATE UP_Keys SET IntValue=1 WHERE Section='trip_computer' AND Name='Trip_page_activation' AND Idx=0").rowcount
assert n==1, n; c.commit()
assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
print('Trip_page_activation ->', c.execute("SELECT IntValue FROM UP_Keys WHERE Section='trip_computer' AND Name='Trip_page_activation'").fetchall())
PY4
# 3f) Boutons de la page Voiture : drive/<nom>_push_present (C_BCM_DRIVE_CONFIG::StartUp, 13 clés). Usine : presque tous à 1
#     -> boutons empilés. Photos utilisateur 2026-12-01 13 h 36 : page = CHECK + Aide au stationnement (aas) ; menu de gauche
#     « VEHICULE » = Paramétrage véhicule (perso), Initialisation sous-gonflage (dsg), Réglages vitesses (rlvv/xvv).
#     *_push_family : 1-2 = page principale, 3-4 = menu secondaire (C_BCM_DRIVE_CONFIG::ComputePushConfig @0160e1cc).
#     PUSH = boutons présents, PUSH_SEC = familles mises à 3.
python3 - $W/payloads/USER_DATA/user_data/sqlite/up_config.sqlite "${PUSH-check aas perso dsg rlvv}" "${SPEED_LIM-1}" "${PUSH_SEC-perso dsg xvv}" <<'PY5'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1]); keep=set(sys.argv[2].split()); sec=set(sys.argv[4].split())
names=[r[0] for r in c.execute("SELECT Name FROM UP_Keys WHERE Section='drive' AND Name LIKE '%\\_push\\_present' ESCAPE '\\'")]
for n in names:
    c.execute("UPDATE UP_Keys SET IntValue=? WHERE Section='drive' AND Name=? AND Idx=0",(1 if n[:-len('_push_present')] in keep else 0,n))
fams=[r[0] for r in c.execute("SELECT Name FROM UP_Keys WHERE Section='drive' AND Name LIKE '%\\_push\\_family' ESCAPE '\\'")]
for n in fams:
    c.execute("UPDATE UP_Keys SET IntValue=? WHERE Section='drive' AND Name=? AND Idx=0",(3 if n[:-len('_push_family')] in sec else 1,n))
c.commit(); assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
print('push_present ->', [r for r in c.execute("SELECT Name,IntValue FROM UP_Keys WHERE Section='drive' AND Name LIKE '%push_present' AND IntValue=1")])
print('push_family=3 ->', [r for r in c.execute("SELECT Name FROM UP_Keys WHERE Section='drive' AND Name LIKE '%push_family' AND IntValue=3")])
# Ordre des boutons (*_push_priority, usine tous à 1 -> boutons superposés) : ordre des photos.
for name,prio in (('check',1),('aas',2),('perso',1),('dsg',2),('xvv',3)):
    assert c.execute("UPDATE UP_Keys SET IntValue=? WHERE Section='drive' AND Name=? AND Idx=0",(prio,name+'_push_priority')).rowcount==1,name
c.commit()
print('push_priority ->', [r for r in c.execute("SELECT Name,IntValue FROM UP_Keys WHERE Section='drive' AND Name LIKE '%push_priority' AND IntValue>1")])
# Speed_limiter_conf (fonction xvv) : si présente sans bouton rlvv, C_BCM_DRIVE_PERSO::ManageMenu @01630c90 attend une
# donnée réseau RLvvSpeedParamDispo (non simulée) et grise Paramétrage véhicule. La voiture a les Réglages vitesses :
# usine (1) + bouton rlvv présent.
n=c.execute("UPDATE UP_Keys SET IntValue=? WHERE Section='vehicle_configuration' AND Name='Speed_limiter_conf' AND Idx=0",(int(sys.argv[3]),)).rowcount
assert n==1, n; c.commit()
print('Speed_limiter_conf ->', c.execute("SELECT IntValue FROM UP_Keys WHERE Section='vehicle_configuration' AND Name='Speed_limiter_conf'").fetchall())
PY5
# 3g) Menu secondaire clim (onglet gauche de la page Ventilation). C_HMI_CLIMATE_F1_Z0::InvokeSecondaryMenu @024e1248 :
#     bizone (type_clim 3 + bizone_mix 1) n'accepte que 6 combinaisons typage/AQS/mono/arrière ; l'usine (AQS1 mono0 arrière1)
#     n'en fait pas partie -> pas de menu. CLIM_OPTS="typage AQS mono arriere", défaut "1 0 1 0" (menu 0x520b), hypothèse C4.
python3 - $W/payloads/USER_DATA/user_data/sqlite/up_config.sqlite ${CLIM_OPTS-1 0 1 0} <<'PY6'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1]); v=[int(x) for x in sys.argv[2:6]]
for k,val in zip(('typing_mode_present','AQS_present','mono_present','rear_clim_present'),v):
    assert c.execute("UPDATE UP_Keys SET IntValue=? WHERE Section='Air_conditioning' AND Name=? AND Idx=0",(val,k)).rowcount==1,k
c.commit(); assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
print('Air_conditioning ->', c.execute("SELECT Name,IntValue FROM UP_Keys WHERE Section='Air_conditioning' ORDER BY Name").fetchall())
PY6
# 3h) Pas de DAB sur la voiture (photo Radio : RDS / TA / TXT). C_HMI_TUNER_APP_BASE::CheckDABEnableStatus lit
#     config/tuner_DAB/DAB (usine 3). DAB=0 par défaut.
python3 - $W/payloads/USER_DATA/user_data/sqlite/up_config.sqlite ${DAB-0} <<'PY7'
import sqlite3,sys
c=sqlite3.connect(sys.argv[1])
assert c.execute("UPDATE UP_Keys SET IntValue=? WHERE Section='tuner_DAB' AND Name='DAB' AND Idx=0",(int(sys.argv[2]),)).rowcount==1
c.commit(); assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
print('tuner_DAB/DAB ->', c.execute("SELECT IntValue FROM UP_Keys WHERE Section='tuner_DAB' AND Name='DAB'").fetchall())
PY7
# 4) thèmes G7 + HARMONY.INI
python3 $W/seed_harmony_g7.py --input artifacts/phase3/nand-formatted-ok.raw --output $W/reserved.raw \
  --ini $W/payloads/SYSTEM_DATA/HARMONY.INI --skin $SKIN
python3 -c "import json;r=json.load(open('$W/reserved.raw.harmony.json'));print('mapping',r['mapping'],[(x['slot'],x['group'],x['allocated_slots']) for x in r['regions']])"
# 5) application + volumes FAT
python3 emulation/inject_reserved.py --image $W/reserved.raw | tail -1
cur=$W/reserved.raw
for v in SYSTEM_DATA:91776 SYSTEM:92992 SYSTEM_TMP_DATA:149760 USER_DATA:220032; do
  n=${v%%:*}; b=${v##*:}; out=$W/$n.raw; [ $n = USER_DATA ] && out=$W/nand-c4.raw
  python3 emulation/inject_volume.py --input $cur --output $out --base-page $b --source $W/payloads/$n | tail -1
  [ $cur != $W/reserved.raw ] && rm -f $cur; cur=$out
done
rm -f $W/reserved.raw
cp $W/nand-c4.raw $W/nand-c4.pristine.raw
xxd $W/payloads/SYSTEM_DATA/HARMONY.INI; ls -l $W/*.raw
