# smegemu — émulation de fonctions isolées SMEG+ (NAV)

Harnais Unicorn 2 (PPC32 big-endian) pour appeler une fonction de `f_BigQuick.bin.dec`
(SMEG 5.43.A.R2, vxWorks 6.7) avec des entrées choisies.

Prérequis : `py -m pip install unicorn capstone` (testé : unicorn 2.1.4, capstone 5.0.x, Python 3.14).

## Usage

```
py smegemu.py demo                                   # CRC32/Adler32/CRC16 comparés à zlib / réf. Python
py smegemu.py sym CPatchManager                      # recherche de symboles (app + noyau vxWorks)
py smegemu.py call crc32 0 str:123456789 9           # -> 0xcbf43926
py smegemu.py call CPatchManager::CRC16 0 str:12 2 0 --trace
py smegemu.py call mallocAligned 100 16 --regs       # malloc noyau intercepté (stub Python)
py smegemu.py call mallocAligned 100 16 --stub auMalloc=0x1230
```

Arguments de `call` (r3..r10, ABI SysV PPC) : entier (`42`, `0x2a`), `str:texte` (chaîne
terminée par NUL dans le tas), `hex:0102ff`, `buf:N` (N octets à zéro), `file:chemin`.
Options : `--trace` (désassemblage capstone + registres), `--limit N` (instructions),
`--regs`, `--dump` (hex des buffers passés), `--stub NOM[=RET]`, `--automap`
(mappe à zéro les pages non mappées au lieu de s'arrêter), `-q`.

Fonction : nom mangle exact, nom démanglé (`A::B::f`, mini-démangleur intégré — pas de
c++filt sous Windows), sous-chaîne (si unique), ou adresse hex.

En bibliothèque :
```python
from smegemu import SmegEmu
emu = SmegEmu(verbose=False)
p = emu.alloc_bytes(b'123456789')
emu.call('crc32', [0, p, 9])        # -> 0xcbf43926
emu.read(addr, n); emu.write(addr, data); emu.stub('nom', 0)
```

## Carte mémoire

| Zone | Contenu |
|---|---|
| 0x00000000–0x00FFFFFF | noyau : `vxWorks.bin` (512) chargé à 0x00200000 pour ses données ; **toute exécution ici est interceptée** |
| 0x01000000–0x037FFFFF | f_BigQuick + BSS à zéro |
| 0x0E000000 (+1 Mo) | pile |
| 0x0F000000 | sentinelle (LR initial) |
| 0x20000000 (+32 Mo) | tas (allocateur bump, `free` = no-op) |

Les appels de l'app vers vxWorks sont des `lis/addi/mtctr/bctrl` vers des adresses absolues
(ex. `auMalloc` → 0x00272f34). Les noms viennent de la table de symboles standalone embarquée
dans `BSP/SMEG_PLUS_512/vxWorks.bin` (9073 entrées, extraite en cache dans `vx_symbols.sym` ;
l'image 256 ne correspond pas aux adresses utilisées par l'app). Stubs Python :
malloc/calloc/realloc/free, operator new/delete, memcpy/memmove/bcopy/memset/bzero/memcmp,
strlen/strcpy/strncpy/strcmp/strncmp, printf/logMsg/sprintf/snprintf (formats entiers/%s).
Tout autre appel noyau est logué et renvoie 0.

## Fonctions testées (toutes OK, `py smegemu.py demo` : 25/25)

- `crc32` @019d7bd8 (zlib) = `zlib.crc32`
- `adler32` @019d7650 (zlib) = `zlib.adler32`
- `CPatchManager::CRC32(uchar*,int,uint)` @02afea60 : init ~0 → = `zlib.crc32`
- `CPatchManager::CRC16(uchar*,int,ushort)` @02afea1c : CRC-16 réfléchi poly 0xA001 (init 0 = ARC 0xBB3D, init 0xFFFF = MODBUS 0x4B37)
- `CPatchManager::CRC(uchar*,int)` @02afeaa4 : `this+4 == 1` → CRC32, sinon CRC16/MODBUS
- `mallocAligned` @01243e30 → `auMalloc` → malloc noyau (stub)

## Limites

- Pas d'OS : sémaphores, tâches, I/O, fichiers, horloge… renvoient 0 (à stubber via `--stub`/`emu.stub`).
- Seuls 8 arguments entiers (r3–r10) ; pas d'arguments flottants (f1–f8) ni passés sur la pile,
  pas de retour de structures. r2/r13 (SDA) laissés à 0 (l'app ne semble pas les utiliser).
- Objets C++ : il faut construire `this` à la main (vtables, membres) ; constructeurs
  statiques / init globales non exécutés (BSS à zéro, `.data` tel que dans le fichier).
- `--trace` ne trace que le code de l'app (le noyau n'est jamais exécuté).
- Le tas ne libère jamais ; `realloc` copie au plus la taille connue.
- Unicorn émule un CPU PPC générique, pas exactement le e300 du MPC5121e (instructions
  spécifiques SPR/cache non garanties).

## patchlab : prévisualiser un patch avant de l'injecter

```
py patchlab.py patches/aux_toujours_dispo.json --open
```

Un patch est un fichier JSON (voir `patches/`) :
- `patches` : `addr` (hexa ou nom de fonction), `orig` (octets d'origine attendus, **obligatoire en pratique** : c'est ce qui vérifie que c'est la bonne version du firmware), puis `asm` (assembleur PPC, ex. `"li r3, 1 ; blr"`, assemblé par keystone) **ou** `new` (hexa), et `comment`.
- `scenarios` : `call` (fonction), `args` (`obj:NOM:TAILLE` crée un objet nommé à zéro, plus les formats de smegemu), `set` (`"this+0x50dfc": "u32:1"`, `u8:`/`u16:`/`hex:`/`str:`), `stubs` (`{"tickGet": 5}`), `expect` (valeur de retour attendue), `limit`, `automap`.

Chaque scénario tourne sur le firmware d'origine puis sur le firmware patché (en mémoire seulement). Le rapport HTML (`reports/<nom>.html`) montre :
- les vérifications statiques : octets d'origine, alignement, débordement sur la fonction suivante, instructions invalides, cibles des branchements ;
- le désassemblage avant/après ;
- pour chaque scénario : retour, instructions, chemin d'exécution, appels vxWorks, et si le code patché a bien été exécuté ;
- **le contrôle de convention d'appel** : `r1` et `r14`–`r31` doivent être restaurés au retour. Sinon l'appelant planterait dans la voiture.

Code de sortie 1 si une erreur statique ou un verdict « danger » apparaît.
`patches/exemple_patch_dangereux.json` est un contre-exemple volontaire qui déclenche les garde-fous.

Limite : ce n'est pas l'écran de la voiture. On compare des appels de fonctions isolées.
