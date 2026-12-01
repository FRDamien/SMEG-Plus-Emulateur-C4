set pagination off
set confirm off
set architecture powerpc:common
set endian big
target remote artifacts/phase3/interactive.gdb
set $n = 0
break *0x0161d0cc
commands
silent
set $n = $n + 1
if $n < 6
  printf "ManageLanguage this=%08x flag18=%02x lang1c=%08x\n", $r3, *(unsigned char*)($r3+0x18), *(unsigned int*)($r3+0x1c)
end
continue
end
break *0x0161c2b4
commands
silent
printf "SetLanguageInProgress this=%08x LR=%08x\n", $r3, $lr
continue
end
break *0x0161c320
commands
silent
printf "SetLanguageFinished LR=%08x\n", $lr
continue
end
break *0x0161c38c
commands
silent
printf "ManageLanguageLoaded this=%08x flag18=%02x LR=%08x\n", $r3, *(unsigned char*)($r3+0x18), $lr
continue
end
break *0x0203deb0
commands
silent
printf "C_GUI_Manager::LoadLanguage arg=%d LR=%08x\n", $r4, $lr
continue
end
continue
