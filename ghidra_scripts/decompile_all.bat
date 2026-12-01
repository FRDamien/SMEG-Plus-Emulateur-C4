@echo off
rem Décompilation intégrale d'un projet Ghidra (lecture seule, reprenable).
rem Usage : decompile_all.bat <NOM_PROJET> <programme> <sortie> [threads] [timeout_s]
rem   ex. : decompile_all.bat NAV f_BigQuick.bin.dec C:\SMEG\decomp\NAV 12 60
set GHIDRA_HEADLESS_MAXMEM=12G
call C:\opt\Ghidra\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat C:\SMEG\GhidraProjects\%1 %1_Project -process %2 -noanalysis -readOnly -scriptPath C:\SMEG\ghidra_scripts -postScript DecompileAll.java %3 %4 %5 < nul
