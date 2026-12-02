# Écran bleu de mise à jour et boucle de `tUpgDisp` : analyse et correctif

Préparé le 2026-12-02, pendant une mise à jour en cours. Rien n'a été compilé ni lancé.
Correctif : `emu/wsl/patch_pvr_frame_done.py`. Il est désactivé par défaut et s'active avec `SMEG_UPGRADE_GL_AUTO=1`.

## 1. En bref

- Le mot attendu par `WaitForPreviousFrame` n'est pas écrit par le GPU. C'est l'**état du tampon précédent** de la cible de rendu, que **seule l'ISR du pilote embarqué (`MBXIsr`)** remet à 0, après les interruptions MBX « TA terminé » puis « rendu 3D terminé ».
- Le modèle MBX de QEMU n'exécute ni le TA ni la 3D et ne lève **aucune** interruption. Le mot ne repasse donc jamais à 0 et chaque attente dure 5 s en attente active (`sysUsDelay`).
- L'application normale contient **le même pilote**. Elle s'affiche parce que ses points d'entrée GL sont **détournés vers le GL de l'hôte** (`smeg_soft_gles.c`), si bien que son pilote natif ne lance jamais de rendu.
- Le même détournement existe déjà pour `upgrade.out` (`smeg_gles_upgrade_aliases.inc`, 173 entrées). Il reste **inactif** tant qu'on ne fournit pas l'adresse de chargement du module (`SMEG_UPGRADE_GL_BASE` ou `qom-set updater-gl-base`). Nos scripts ne la fournissent pas.
- Le correctif trouve cette adresse automatiquement et active le détournement. Il ne fabrique pas de faux « rendu terminé ».

Les adresses `upgrade.out` ci-dessous sont celles de la décompilation (`decomp/UPGRADE/upgrade.c`). Ghidra a chargé le `.text` en 0x10000, donc **décalage dans `.text` = adresse − 0x10000**. Exemple : `eglSwapBuffers` est en @00069444 et sa ligne dans `smeg_gles_upgrade_aliases.inc` porte le décalage 0x59444.

## 2. Qui écrit le mot attendu (preuves)

### 2.1 Le mot

`WaitForPreviousFrame` (@0006d7e4) appelle `PollForValue(X + 0x44 + (1 - X[+8])*4, 0, 0xffffffff, 500, 10000)`, avec `X = **(ctx+0x1534)`.

- `ctx+0x1534` est le drawable (`PrepareToDraw` @0006dd78 : `*(ctx+0x1534) = local_48`, renvoyé par `KEGLGetDrawableParameters`).
- `*drawable` est la cible de rendu créée par `PVRSRVAddRenderTarget` (`GLESCreateRenderTarget` @00082494).
- `X+8` est l'indice du tampon courant (0 ou 1). `X+0x30+i*4` est l'adresse du tampon i (`FUN_0006d868` @0006d868 : `*(X + X[+8]*4 + 0x30)`).
- `X+0x44+i*4` est l'**état du tampon i**. Le mot attendu est donc celui du tampon **précédent**.
- `PollForValue` (@000cb420) relit ce mot en boucle avec `HostWaitus(500)` (= `sysUsDelay`, attente active sur la base de temps). Il abandonne après `500*10000` µs = 5 s.

### 2.2 Les transitions de l'état

| Valeur | Écrite par | Preuve |
|---|---|---|
| 1 (TA acquis) | `FUN_000c7704` (côté noyau de `PVRSRVAcquireTA`) | `if (X[0x44]==0) { X[8]=0; X[0x44]=1; }` sinon tampon 1 avec `X[0x48]` |
| 3 (TA terminé) | `MBXIsr` @000d97f4, bit **0x10** | `*(X + X[8]*4 + 0x44) = 3; PVRSRVProcessQueues();` |
| lancement 3D | `ProcessRender` @000d9370 | exige l'état 3 (ou 2 avec SPM), puis `WriteHWRegsKM(...)` et `regs+0x6ec = adresse du tampon` |
| **0 (image terminée)** | `MBXIsr`, bits **0x04 et 0x40** tous deux vus | `*(puVar2[4]*4 + rt + 0x44) = 0;` puis rappel de fin de commande |
| 0 (abandon) | `ProcessRender`, branche scène abandonnée | `*(param_3[4]*4 + iVar2 + 0x44) = 0` |

`MBXIsr` lit l'état en `regs+0x12c`, le masque en `regs+0x130` et acquitte en `regs+0x134`. L'ISR est installée par `SysInstallISR` (@000d2ba4) via `HostInstallISR(0x42, …)`, et `param_1[7] = MBXIsr` (ligne 109890 de `upgrade.c`).

**Conclusion** : ce n'est ni une écriture du GPU en mémoire ni un registre relu, c'est l'**ISR logicielle sur interruption MBX** qui écrit le mot. Il faut donc que le matériel exécute le TA, lève l'interruption avec le bit 0x10, exécute la 3D, puis lève les bits 0x04 et 0x40.

### 2.3 Pourquoi le modèle ne le fait pas

Dans `sources/qemu/hw/ppc/smeg_diu.h` (identique à `emulation/smeg_diu.h`) :

- `smeg_mbx_write` stocke les registres, sauf `0x134` qui efface des bits de `0x12c`. Il ne traite que la commande `0x6d8 = 0x09000000` (création de la mémoire de paramètres), qui met le bit `0x40` de `0x12c`. Le commentaire final dit « Command submission is deliberately not acknowledged as rendered ».
- Aucun appel d'interruption n'existe pour le MBX : seul le DIU signale la fin de balayage (`smeg_diu_vblank`). Le message du modèle le dit aussi : « rendering unsupported ».

### 2.4 Pourquoi l'application normale s'affiche quand même

- La NAV contient le même pilote : `WaitForPreviousFrame` @01fcc154, `PollForValue` @0201d938, `MBXIsr` @02028d2c (`decomp/NAV/index.tsv`).
- L'émulateur est lancé avec `SMEG_SOFT_GLES=1` : c'est dans `/proc/<pid>/environ` du QEMU actuel, et `emulation/launch.sh` le met par défaut. `smeg_soft_gles.c` intercepte alors les entrées GL de l'appli (`smeg_gles_symbols.inc`, par exemple `eglSwapBuffers` @01fc83d4) et dessine avec Mesa. `swap()` recopie l'image 800×480 dans le tampon du DIU. Le chemin natif `FlushHW → PrepareToDraw → GLESAcquireTA → PVRSRVQueueRender` n'est donc jamais emprunté.

### 2.5 Pourquoi `upgrade.out` n'est pas détourné aujourd'hui

- `upgrade.out` est un ELF relogeable (ET_REL, `.text` de 0x159e0c octets) chargé à une adresse variable. `lookup_upgrade()` dans `smeg_soft_gles.c` ne s'active que si `upgrade_base != 0`.
- Cette base vient de `SMEG_UPGRADE_GL_BASE` ou de la propriété QOM `updater-gl-base`. Le script d'origine `emulation/bind_native_updater_renderer.py` la règle, mais seulement pour `upgrade_256.out` sur BSP 256 (chemin `/tmp/smeg-p8-*`).
- Le QEMU en cours n'a **ni** `SMEG_UPGRADE_GL_BASE` **ni** `SMEG_BSP_VARIANT` (BSP 512) dans son environnement, et aucun de nos scripts `emu/wsl` ne règle la base.
- Le journal de la fenêtre de ce démarrage (`artifacts/phase3/interactive.window.log`) ne contient aucune ligne « SMEG host GL » ni « SMEG updater GL ». Le pont n'a donc jamais été appelé.

### 2.6 Adresse de chargement observée sur ce démarrage

`artifacts/phase3/interactive.qemu.log` contient `SMEG MBX W pc=0912fb18 off=06d8 value=09000000`. L'écriture 0x6d8 = 0x09000000 vient de la liste préparée par `PVRSRVCreateParameterBufferKM` (@000d73a8) et appliquée par `WriteHWRegsKM` (@000ceb00).

Dans l'ELF, le décalage `.text` 0xbeb18 (= `WriteHWRegsKM` + 0x18) contient bien `7c03492e`, soit `stwx r0,r3,r9`, la boucle d'écriture des registres. La base `.text` de `upgrade.out` est donc **0x09071000** sur ce démarrage. Cela montre aussi que les accès MBX viennent bien du code de `upgrade.out`.

## 3. Le correctif (`patch_pvr_frame_done.py`)

Il touche uniquement `mpc5121e_smeg.c`, que `rebuild_qemu.sh` copie déjà. Il ajoute deux choses par ancrage texte. Le script est idempotent et refuse proprement si un ancrage manque.

1. **Avant `smeg_get_upgrade_gl_base`** : une détection qui inclut `smeg_gles_upgrade_aliases.inc`, déjà présent dans `hw/ppc`.
   - À chaque accès MBX, tant que la base n'est pas réglée, on lit la RAM dans ±0x160000 autour du PC courant. On fait au plus un essai par fenêtre de 64 Kio, et 16 fenêtres au maximum.
   - On cherche la base, par pas de 4 octets, où **les 173 signatures masquées** concordent toutes.
   - S'il y en a **exactement une**, la liaison est programmée par `async_safe_run_on_cpu` → `smeg_soft_gles_set_upgrade_base(base)`, ce qui revient à `qom-set updater-gl-base`.
   - Passer par le travail différé est nécessaire. Avec `-accel tcg,thread=single`, `tb_flush` vide le cache immédiatement (`cpu_in_serial_context`), et il ne faut pas le faire au milieu d'un TB, dans un rappel d'E/S.
   - Garde-fou : une fois la liaison faite, un accès MBX venant d'un code hors du module relance une vérification de l'empreinte (64 fois au plus). Si l'empreinte a disparu, la base est remise à 0.
   - Les accès MBX passent ensuite **inchangés** à `smeg_mbx_read` et `smeg_mbx_write`.
   - Aucune écriture en RAM invitée, aucune modification du firmware.
2. **À l'initialisation du MBX** : on utilise `smeg_mbx_probe_ops` seulement si `SMEG_UPGRADE_GL_AUTO=1` **et** `SMEG_SOFT_GLES=1`. Sinon on garde `smeg_mbx_ops` et le comportement est exactement celui d'avant. `SMEG_BSP_VARIANT=256` ajoute le décalage +0x74, comme le fait `lookup_upgrade`.

Une fois la liaison faite, toutes les fonctions GL utilisées par `OSDApi`, `CPVRTPrint3D` et `EGLcontext` sont routées vers l'hôte. Les 33 noms ont été vérifiés : chacun a son entrée dans `smeg_gles_upgrade_aliases.inc` et une signature acceptée par `match()`.

| Fonction | Traitement |
|---|---|
| `glClear`, `glClearColor`, `glEnable`, etc. | hôte |
| `glDrawElements`, `glDrawArrays` | hôte |
| `glTexImage2D` | hôte (`pixels()`) |
| `eglSwapBuffers` | hôte (`swap()`, écrit dans le tampon du DIU) |
| `glGenTextures`, `glBindTexture` | natif, comme pour l'appli |
| `eglGetDisplay`, `eglInitialize`, `eglMakeCurrent` | natif, comme pour l'appli |

`FlushHW`, `PrepareToDraw` et `CreateTextureMemory` ne sont donc plus appelés, et `WaitForPreviousFrame` non plus.

Vérifications faites hors ligne, sans toucher au build ni à l'émulateur :
- compilation en `-fsyntax-only` du code inséré, avec des substituts des types QEMU ;
- simulation avec le vrai `.text` de `upgrade.out` (tiré de l'archive) placé en 0x09071000 et accès depuis PC 0x0912fb18 : **une seule** concordance, base 0x09071000, environ 20 ms ;
- même résultat avec une base non alignée (0x09071234) ;
- module effacé : la liaison est retirée ;
- PC dans une zone d'appli : 0 concordance ;
- disposition des fonctions GL de la NAV : leurs écarts relatifs diffèrent de ceux d'`upgrade.out`, donc l'empreinte ne peut pas se lier à l'appli ;
- application du script deux fois sur une copie (« applique » puis « deja applique »), et refus quand l'ancrage est altéré.

### Option écartée : simuler « image terminée »

On pourrait écrire 0 dans le mot ou lever de fausses interruptions MBX (0x10, puis 0x04 + 0x40, vecteur 0x42). La boucle s'arrêterait, mais l'écran resterait **noir** : le modèle ne rastérise rien, et `ProcessRender` attend en plus des états précis et la file de commandes du noyau. Cette option est aussi plus risquée pour l'appli, dont le pilote natif partage le même MBX. Elle n'est pas retenue.

## 4. Risques

- **Application normale** : aucun sans la variable, car les opérations MBX restent identiques. Avec la variable, chaque démarrage de l'appli fait au plus 16 balayages d'environ 2,8 Mio au moment des accès MBX. Aucune liaison n'est possible : il faut les 173 concordances et une seule base.
- **Base périmée** : chaque démarrage est un nouveau processus QEMU (`-no-reboot`), donc la base repart à 0. Le garde-fou ci-dessus couvre en plus un module déchargé dans le même démarrage. `call()` revérifie aussi la signature à chaque appel.
- **Incertain 1, la vraie boucle** : la boucle de `tUpgDisp` est attribuée à `WaitForPreviousFrame`. Je n'ai pas pu échantillonner le PC, car l'émulateur était occupé. Ce pourrait aussi être l'autre attente native, `FUN_000c7704` / `PollForValue(devinfo+0x44, 1)`. Les deux disparaissent si le chemin de rendu natif n'est plus emprunté. À trancher par le test 3.
- **Incertain 2, le tampon d'affichage** : `swap()` écrit dans le tampon trouvé par `smeg_software_framebuffer` (descripteur DIU 800×480, format 0x06338888). Je n'ai pas vérifié que le DIU a ce format pendant la mise à jour. Si ce n'est pas le cas, on verra « SMEG software GL could not marshal eglSwapBuffers » dans le journal de la fenêtre, et l'écran restera noir sans que la boucle ne revienne.
- **Incertain 3, rendu du texte** : la qualité du rendu de `CPVRTPrint3D` par Mesa (textures 4444, couleurs) reste à voir à l'écran.

## 5. Tests, une fois la mise à jour en cours terminée

0. **Essai rapide sans recompiler** (facultatif) : relancer la mise à jour avec `export SMEG_UPGRADE_GL_BASE=0x09071000`. Cela ne marche que si le chargeur remet `upgrade.out` à la même adresse. `call()` vérifie la signature à chaque appel, donc une base fausse ne fait que laisser le chemin natif.
1. Ajouter dans `emu/wsl/rebuild_qemu.sh`, après la ligne `patch_bench_hwid.py` :
   `python3 /mnt/c/SMEG/emu/wsl/patch_pvr_frame_done.py emulation`
   La ligne `cp` copie déjà `mpc5121e_smeg.c`, et l'include `.inc` est déjà dans `sources/qemu/hw/ppc`.
2. Lancer `bash /mnt/c/SMEG/emu/wsl/rebuild_qemu.sh`. On doit voir « patch_pvr_frame_done : applique » et ninja doit aller au bout.
3. **Mise à jour** : `export SMEG_UPGRADE_GL_AUTO=1`, puis lancer le script habituel (`upg_run.sh` ou `upg_full.sh`). L'environnement est hérité : vérifier avec `tr '\0' '\n' < /proc/$(pgrep -f qemu-system-ppc)/environ | grep GL_AUTO`. Pour prouver que la boucle a disparu, **ne pas** lancer `upg_disp_fix.sh` cette fois. Attendus :
   - dans le journal de la fenêtre (stderr de QEMU) : `SMEG_UPGRADE_GL_AUTO: updater GL bridge bound (upgrade .text base 0907….)`, puis `SMEG updater GL eglSwapBuffers at… verified instruction signature` et `SMEG software GL swapN fb=… nonblack=…` ;
   - à l'écran : le fond bleu avec les textes d'action, de phase et de progression ;
   - la mise à jour avance sans baisser la priorité de `tUpgDisp`. Dans le shell VxWorks, `i` doit montrer `tUpgDisp` en DELAY ou PEND et non plus toujours READY ; `pcsample.sh` ne doit plus tomber dans `sysUsDelay`/`PollForValue`.
4. **Non-régression de l'appli** : démarrage normal sans la variable (IHM identique), puis avec `SMEG_UPGRADE_GL_AUTO=1`. Dans le second cas, aucune ligne « bound » ne doit apparaître et l'IHM doit rester identique.
5. Si l'écran reste noir et qu'aucune ligne « bound » n'apparaît, chercher `SMEG_UPGRADE_GL_AUTO: MBX access pc=` dans `artifacts/phase3/interactive.qemu.log` (avec `-d unimp`) pour connaître les PC essayés et le nombre de concordances.
