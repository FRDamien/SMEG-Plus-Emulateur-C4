@echo off
rem Usage : decompile_elf.bat <NOM> <fichier.elf> <sortie.c>   (ELF PPC relogeable : upgrade.out, UpgPlugin.out...)
set GHIDRA_HEADLESS_MAXMEM=4G
set P=C:\SMEG\GhidraProjects\%1
if not exist %P% mkdir %P%
call C:\opt\Ghidra\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat %P% %1_Project -import %2 -overwrite -scriptPath C:\SMEG\ghidra_scripts -postScript DecompileAllTo.java %3 -log C:\SMEG\logs\ghidra_%1.log < nul
