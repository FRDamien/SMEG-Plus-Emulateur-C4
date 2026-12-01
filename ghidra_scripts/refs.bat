@echo off
rem Usage : refs.bat sortie.txt adr1 adr2 ...   (projet NAV analysé, lecture seule)
set GHIDRA_HEADLESS_MAXMEM=6G
call C:\opt\Ghidra\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat C:\SMEG\GhidraProjects\NAV NAV_Project -process f_BigQuick.bin.dec -noanalysis -readOnly -scriptPath C:\SMEG\ghidra_scripts -postScript RefsTo.java %* < nul
