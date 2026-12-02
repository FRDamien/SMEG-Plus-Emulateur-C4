# Comodo : bouton d'ordinateur de bord → page principale suivante

Firmware SMEG 5.43.A.R2, NAV, `f_BigQuick.bin` **flux 1** inflaté = `SMEG_PLUS_UPG\NAV\AppBin\f_BigQuick.bin.dec`
(39 863 376 o, chargé à **0x01000000** ⇒ offset fichier = adresse − 0x01000000).

Statut : chaîne trouvée côté SMEG (preuves ci-dessous), patch écrit (`repack\patch_comodo.py`) et vérifié
**hors ligne** (octets d'origine + émulation unicorn origine/patché). **Pas encore testé dans QEMU ni dans la voiture.**
Point non prouvé : que le bouton du comodo arrive bien au processeur principal sous la forme « touche 0x30 »
(voir §1 et §7, test n°1).

Demande (précisée) : le défilement conso 1 / conso 2 / instantanée par ce bouton n'est pas utilisé ⇒ on le
**remplace entièrement** par « page principale suivante ».

---

## 1. Chaîne d'origine (preuves)

| Étape | Où | Preuve |
|---|---|---|
| Le bouton n'est **pas** traité comme un signal CAN par le processeur principal. La trame BSI d'ordinateur de bord **0x221 INFOS_GEN_ODB** (NET local 4, 7 o) ne sert qu'aux valeurs : l'octet 0 (où se trouvent les bits d'appui) est ignoré | `C_BCM_CAN_MSG_INFOS_GEN_ODB::IsInstantaneousTripDataChanged` @012986e4 ne compare que les octets 1..6 ; `GetInstantaneousTripData` @012a03c0 ne lit que 1..6 ; le constructeur @012b53b0 met `octet0 &= 0xf6` (bits 0 et 3 forcés à 0) | décompilation `decomp\NAV\C_BCM_CAN_MSG_INFOS_GEN_ODB.c` |
| Il arrive par le **micro de façade/réseau** (Renesas) comme une touche : (code, état) | `C_BCM_FP_KBD_PRESENTATION::UpdateData` @0128c680 : code < 0x45 → `C_KEYBOARD::UpdateKeyCommand(code, état)` — seul appelant | — |
| Commande = base(code) + (état − 1) | `UpdateKeyCommand` @0128e588 ; `GetKeyOffsetCommand` @0128dd54 (état 1..10 → 0..9) | — |
| base(0x30) = **0x1b9** | `C_KEYBOARD_FMUX::C_KEYBOARD_FMUX` @0128ea54 : `this+0xc4 = 0x1b9` (table principale this+4, index 0x30) et `this+0x564 = 0x1b9` (table alternative this+0x4a4, index 0x30). `UpdateEnumTabKeyKnob` @0128f5b4 ne réécrit que les index 0..0x2b ⇒ 0x30 n'est **pas** touché par le blob FMUX de `up_config.sqlite`. 0x1b9 n'apparaît dans aucune autre table | — |
| 0x1ba (état 2, relâchement court) → touche virtuelle **'I' 0x49 + 0x2000000** vers **0x64cf** ; 0x1bb (état 3) → 'I' + 0x4000000 | `C_BCM_KIM::HandleKbdEvent_NotDiag_NotEC` @014dd0ac (0x17e..0x1bd → _6) ; `HandleKbdEvent_NotDiag_NotEC_6` @014dc1e0 : `case 0x1ba: SendKeyEventNoAutoRepeat(this,0x64cf,0x49,0x2000000)` ; `case 0x1bb: …0x4000000` | seul émetteur de 0x49 dans KIM |
| 0x64cf = destination n°5 = **appli Drive** (Voiture) | `C_BCM_KIM::RegisterAsDestination` @014da590 (5 → 0x64cf) ; `C_HMI_DRIVE_APP_BASE` (Body/InitApp) : `C_BCM_HMI_KIM_CLIENT::RegisterAsDestination(kim,5,…)` | la touche arrive à l'appli Drive **quelle que soit la page affichée** |
| Appli Drive (thread propre) → popup Drive | `C_HMI_DRIVE_APP_BASE::Body` @024fdb48 → `HandleKeyboardMessage` @0251cf3c → `C_HMI_DRIVE_POPUP::HandleKeyboardMessage` @02521c94 : `0x2000049` → `C_HMI_DRIVE_APP_BASE::SwitchTrip(app)` ; `0x4000049` → `ResetTrip(app)` (puis `C_HMI_DRIVE_F1::HandleDriveTripStatusChanged`, simple rafraîchissement) | journaux « Switch Trip Message received » / « Reset Trip Message received » |
| `SwitchTrip` → gestionnaire d'ordinateur de bord | `C_HMI_DRIVE_APP_BASE::SwitchTrip` @024f9fd4 → `C_HMI_DRIVE_TripManagement::SwitchTrip(this+0x50edc)` @0253e5e8 → état courant (`C_HMI_TRIP_STATE_POPUP_Z0` ou `_Z0_TAB`) | — |
| Affichage conso 1 → 2 → instantanée | `C_HMI_TRIP_STATE_POPUP_Z0::ExecuteState` @0253e438 → `DisplayPopup` @0253e024 : si popup active, `HideTripPopup` + `SwitchTripPopup` (@0253cee8, compteur 0→1→2→0) puis `ActivatePopup(GetTripPopupId())` ; `GetTripPopupId` @0253d0c8 : 0 → **0x4e27** (`C_HMI_DRIVE_POPUP_TripInstant_FBK_Z2`), 1 → **0x4e28** (trajet 1), 2 → **0x4e29** (trajet 2) | — |

Conclusion : **le seul chemin** qui fait défiler les popups d'ordinateur de bord est « touche 0x30 état 2 ».
`C_HMI_DRIVE_APP_BASE::SwitchTrip` n'a qu'un appelant (`lis/addi` @0x02521d6c/70 dans
`C_HMI_DRIVE_POPUP::HandleKeyboardMessage`) ; seule autre référence : son FDE `.eh_frame` @0x03464734
(pc_begin 0x024f9fd4, pc_range 0x50).

**Hypothèse non prouvée** : c'est le micro Renesas (`RENESAS/FPComSMEG.mot`, non analysé) qui lit l'appui
(bit d'appui de la trame 0x221, ou trame du comodo) et le transmet comme touche 0x30. C'est cohérent avec le
fait que le processeur principal n'en lit rien, mais le test n°1 (§7) et la voiture doivent le confirmer.

## 2. Page active et ordre des pages

Les pages principales sont gérées par le **bureau** (`C_BCM_DesktopServices`, table `current_carrousel`
de `Data_base/sqlite/desktopServices.sqlite`, chargée en mémoire). La page active = **position courante du
carrousel** : `C_BCM_DesktopServicesCarrousel` (= `C_BCM_DesktopServices` + 0x7c), champ `+4` (u16).
Les touches de façade la mettent à jour (`C_BCM_DesktopServicesCarrousel::ProcessKey` @01502338 :
`this+6 = ancienne, this+4 = position de la touche`, puis `ChangeApplication`).

Le bureau sait déjà « passer à la suivante » : `C_BCM_DesktopServicesCarrousel::RequestNextApplication`
@01502f54 : position+1 (retour de max à min), `ShowApplication` (@01502c68, requête
`SELECT application_ID, display_mode, priority FROM current_carrousel WHERE position = %u AND is_visible = 1
AND is_present = 1 ORDER BY priority ASC;` @0x02fce2f8) ; si aucune appli présente et visible à cette
position, on continue ; arrêt si on revient au départ. Bornes : `Init` lit
`SELECT position FROM current_carrousel ORDER BY position ASC;` (min forcé à 1 si 0) ⇒ **1..8**.
Accès IHM existant mais **jamais appelé** par l'IHM d'origine :
`C_BCM_HMI_DESKTOP_SERVICE_CLIENT::RequestNextApplication` @026053e0 → `com_MM_Services_proxy::RequestNextApplication`
@02607d78 → serveur (vtable @0x030764f4, entrée +0x14 = thunk @018fa73c) →
`C_BCM_DesktopServices::RequestNextApplication` @014fe064 (sous le verrou `this+0x120`, comme `ProcessKey`).

Ordre obtenu (positions du carrousel, `desktopServices.sqlite`) :

| Position | Appli (ID) | Page | Touche façade équivalente |
|---|---|---|---|
| 1 | Radio 10 / Media 3 / Vidéo 12 (priorité la plus basse visible) | Audio | 0x15 'A' |
| 2 | NAV 1 | Navigation | 0x16 'B' |
| 3 | — (aucune ligne : sautée) | | |
| 4 | Internet 8 (`SW_OPTION_INTERNET`) | Internet | 0x1b 'F' |
| 5 | Drive 20 (AVR 20, priorité 1, display_mode 6 = caméra de recul) | Voiture | 0x1a 'K' |
| 6 | Climate 21 | Ventilation | 0x18 'X' |
| 7 | Config 22 | Réglages | 0x17 'C' |
| 8 | BT/Téléphone 6 (`SETUP_FLAG_BT_ACTIVATED`) | Téléphone | 0x14 'J' |

⇒ Audio → Navigation → Internet → Voiture → Ventilation → Réglages → Téléphone → Audio …
**À confirmer par l'utilisateur** : est-ce l'ordre de ses touches de façade ? (sinon voir §6).

## 3. Patch (script `repack\patch_comodo.py`)

On remplace le **corps** de `C_HMI_DRIVE_APP_BASE::SwitchTrip` (exécutée dans le thread de l'appli Drive, le
même qui appelle déjà `C_BCM_HMI_DESKTOP_SERVICE_CLIENT::ProcessCommand` dans `HandleKeyboardMessage`) :
prologue (0x024f9fd4..e4) et épilogue (0x024fa00c..20) d'origine gardés ⇒ FDE `.eh_frame` toujours exact.

| # | Adresse | Offset .dec | Avant | Après |
|---|---|---|---|---|
| P1 | 0x024f9fe8 | 0x14f9fe8 | `907f0008 813f0008 3d290005 38090edc 7c030378 3d200254 3929e5e8 7d2903a6 4e800421` | `4800395d 2f830000 419e001c 4810b3ed 48000014 60000000 60000000 60000000 60000000` |
| P2 (option `--sans-raz`) | 0x02521dc8 | 0x1521dc8 | `4e800421` (bctrl → `ResetTrip`) | `60000000` (nop) |

P1 désassemblé :
```
024f9fe8  bl   0x024fd944        ; C_HMI_DRIVE_APP_BASE::GetDesktopClientPointer() = C_DBUS_Client_Factory::GetClient(0x14,600)
024f9fec  cmpwi cr7,r3,0
024f9ff0  beq  cr7,0x024fa00c    ; pas de client : rien
024f9ff4  bl   0x026053e0        ; C_BCM_HMI_DESKTOP_SERVICE_CLIENT::RequestNextApplication(client)
024f9ff8  b    0x024fa00c        ; épilogue d'origine (blr)
024f9ffc..024fa008  nop ×4
```
Zones des autres patches non touchées (BT 0x01826638/0x0182664c ; easter egg 0x02497a78..0x02497c00,
0x02f47b5c, 0x0249f2d4) : le script le vérifie. Fusion : ajouter l'entrée du JSON produit à la liste
`patches` des JSON BT + easter egg.

```
py -I repack\patch_comodo.py --emuler                                   (contrôle + émulation, rien d'écrit)
py -I repack\patch_comodo.py <SORTIE>.dec --json repack\out\comodo.json [--sans-raz]
py repack\repack_smeg.py <json fusionné> repack\out\SMEG_PLUS_UPG_xxx.zip
py repack\slim_c4.py repack\out\SMEG_PLUS_UPG_xxx.zip repack\out\SMEG_PLUS_UPG_C4_xxx.zip
```

Vérifié hors ligne (`--emuler`, unicorn, appel réel de `C_HMI_DRIVE_POPUP::HandleKeyboardMessage` avec
`GetVKeyReleasedData`, `Log_msg`, `GetClient`, `RequestNextApplication`, `TripManagement::SwitchTrip` et
`ResetTrip` remplacés par des bouchons) :
- origine : 0x2000049 → `TripManagement::SwitchTrip(app+0x50edc)` ; 0x4000049 → `ResetTrip(app)` ;
- patché : 0x2000049 → `GetClient(0x14,600)` puis `RequestNextApplication(client)` ; client NULL → rien ;
  0x4000049 → `ResetTrip` (ou rien avec `--sans-raz`) ; autre touche → rien ;
- retour à l'appelant, r1 et r31 restaurés dans tous les cas.
Non émulé : l'intérieur du bureau (`RequestNextApplication` du carrousel dépend de la base en mémoire).

## 4. Ordinateur de bord : reste-t-il accessible ?

Oui, sur la **page Voiture** : ses onglets tactiles passent par `C_HMI_DRIVE_F1_Z0_WithPushAndOdbManager`
→ `C_HMI_DRIVE_APP_BASE::SetTripState` @024fa07c → `C_HMI_DRIVE_TripManagement::SetTabState` →
`TripManagement::SwitchTrip` (non patchés ; le patch ne touche que `C_HMI_DRIVE_APP_BASE::SwitchTrip`).
Seules les **popups** d'ordinateur de bord (0x4e27/28/29) par-dessus les autres pages disparaissent.
Le combiné (tableau de bord) n'est pas concerné.

## 5. Effets de bord

- **Appui long** (état 3 → 0x1bb → 0x4000049 → `ResetTrip`) : sans popup active, `C_HMI_TRIP_STATE_POPUP_Z0::ResetTrip`
  (@0253d7f8) ne fait rien ; mais **sur la page Voiture** (état `Z0_TAB`), il remet à zéro le trajet affiché
  — comportement d'origine conservé. `--sans-raz` le supprime (la RAZ reste possible depuis la page Voiture).
- **Appels téléphoniques, navigation** : on change seulement la page de fond, comme une touche de façade ; les
  popups (appel entrant, consignes de guidage) sont gérées à part par le bureau (`C_BCM_DesktopServicesPopup`)
  et restent au-dessus. La communication/le guidage continuent (ils ne dépendent pas de la page affichée).
- **Moteur coupé / écran éteint** : rien n'est ajouté. Le cas d'origine 0x1ba n'appelle pas `SendDarkWakeUP`
  (contrairement à Internet 0x3fd) ; s'il arrive une touche écran éteint, la page change sans réveiller
  l'écran. Si le Renesas n'envoie rien contact coupé, rien ne se passe.
- **Diagnostic** : en mode diag, KIM n'aiguille pas (`HandleMessage` → `HandleKbdEvent_Diag_NotEC`) : inchangé.
- **Pages sans option** : `RequestNextApplication` ne passe pas par le contrôle `is_user`/`is_user_attribute`
  (`ApplicationNotReadyFromProcessKey` @0150091c) qu'utilise une touche de façade. Si Internet
  (`SW_OPTION_INTERNET`) ou le téléphone (`SETUP_FLAG_BT_ACTIVATED`) est indisponible mais que l'appli est
  « présente et visible », le bouton affichera sa page au lieu de la popup « non disponible ».
  À observer (test n°3) ; sinon, Internet/Téléphone peuvent simplement apparaître dans la boucle.
- **Caméra de recul (AVR, position 5, display_mode 6)** : elle est affichée comme popup (`RequestPopUp`) ;
  changer de page dessous ne devrait pas la masquer — à vérifier marche arrière engagée.
- Pas d'auto-répétition (`SendKeyEventNoAutoRepeat`) : un appui = une page.

## 6. Risques / incertitudes

1. **Touche 0x30 = bouton du comodo** (non prouvé, §1). Si le bouton arrivait autrement, le patch ne ferait
   rien de nuisible (il ne s'exécute que sur ce chemin) et l'ancien défilement disparaîtrait seulement si
   c'était bien ce chemin. Test n°1 indispensable.
2. **Ordre** = ordre du carrousel, pas forcément celui des touches de façade. Le changer demanderait soit de
   modifier `position` dans `desktopServices.sqlite` (fichier `system.bin`, touche aussi la barre d'état et
   les sauvegardes de position), soit un code plus long (table « page → touche suivante » et
   `SendKeyEventNoAutoRepeat(0x64ca, touche)` depuis KIM). Non fait tant que l'ordre voulu n'est pas connu.
3. `RequestNextApplication` n'est appelée par aucun code d'origine : elle existe et est câblée de bout en
   bout (client → proxy → vtable serveur → carrousel, vérifié dans le binaire), mais n'a jamais servi en
   série. Test n°2 dans l'émulateur.
4. Page de départ : si la page a changé autrement que par le carrousel (ex. menu interne), « suivante » se
   calcule depuis la dernière position connue du carrousel (`this+4`).

## 7. Tests dans l'émulateur (quand QEMU sera libre)

Le bouton n'est **pas** une trame `bench-can` : il s'injecte comme une touche de façade 0x30.
1. **Image d'origine** : `presskey.sh 0x30 comodo_orig` (ou `ui_control.py --key 0x30 1` puis `--key 0x30 2`).
   Attendu : popup d'ordinateur de bord (0x4e27 instantané), puis 0x4e28, 0x4e29 aux appuis suivants
   (selon la config `drive` : `IsTripPopupEnable` = élément 2 de `GetDrivePanelConfiguration`).
   Pour avoir des valeurs : `qmp_set.py … bench-can "04:00<conso 2o><autonomie 2o><km 2o>"` (NET local 4 =
   INFOS_GEN_ODB, **seulement si le banc QEMU accepte l'identifiant 0x04**, comme 0x0f et 0x28 ; sinon ignorer).
2. **Image patchée** : depuis Ventilation (`presskey.sh 0x18`), appuyer 0x30 plusieurs fois.
   Attendu : Réglages → Téléphone → Audio → Navigation → (Internet) → Voiture → Ventilation…
   Journal série : « RequestNextApplication new current … » (`LogSpy` @0x02fce3c4) si le spy bureau est actif.
3. Vérifier : Internet/Téléphone sans option, appui long 0x30 (état 3) sur la page Voiture, la page Voiture
   affiche toujours ses onglets conso.

## 8. Questions pour l'utilisateur

1. Quel est l'**ordre** des touches de la façade de ta C4 (de gauche à droite / haut en bas) ? L'ordre proposé
   est Audio → Navigation → Internet → Voiture → Ventilation → Réglages → Téléphone.
2. La touche **Internet** ouvre-t-elle une page ou la popup « non disponible » ? Et le Bluetooth est-il actif
   (sinon la page Téléphone apparaîtra dans la boucle) ?
3. Un **appui long** sur ce bouton fait-il aujourd'hui une remise à zéro du trajet ? Veux-tu la garder
   (défaut) ou la supprimer (`--sans-raz`) ?
4. Le bouton marche-t-il **contact coupé** (popup conso visible) ? Sert à savoir quand le Renesas l'envoie.
