set pagination off
set confirm off
set architecture powerpc:common
set endian big
target remote artifacts/phase3/interactive.gdb
define logbp
end
hbreak *0x0161d794
commands
silent
printf "[LANG] StartUp\n"
continue
end
hbreak *0x0161d0cc
commands
silent
printf "[LANG] ManageLanguage flag18=%02x lang1c=%08x\n", *(unsigned char*)($r3+0x18), *(unsigned int*)($r3+0x1c)
continue
end
hbreak *0x0161c71c
commands
silent
printf "[LANG] SetSystemLanguage lang=%d bool=%d LR=%08x\n", *(int*)$r4, $r5, $lr
continue
end
hbreak *0x0161c2b4
commands
silent
printf "[LANG] SetLanguageInProgress LR=%08x\n", $lr
continue
end
hbreak *0x0161c320
commands
silent
printf "[LANG] SetLanguageFinished LR=%08x\n", $lr
continue
end
hbreak *0x0161c38c
commands
silent
printf "[LANG] ManageLanguageLoaded flag18=%02x LR=%08x\n", *(unsigned char*)($r3+0x18), $lr
continue
end
hbreak *0x0161d4e4
commands
silent
printf "[LANG] HandlePrivateMessage msg=%d LR=%08x\n", $r4, $lr
continue
end
hbreak *0x0203deb0
commands
silent
printf "[GUI] LoadLanguage arg=%d LR=%08x\n", $r4, $lr
continue
end
hbreak *0x0205284c
commands
silent
printf "[GUI] WindowManager::changeLanguage arg=%d LR=%08x\n", $r4, $lr
continue
end
continue
