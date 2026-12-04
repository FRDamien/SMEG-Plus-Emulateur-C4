@echo off
rem Import + symboles (sauvegarde), puis analyse automatique allégée du binaire NAV.
set GHIDRA_HEADLESS_MAXMEM=10G
set H=C:\opt\Ghidra\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat
set P=C:\SMEG\GhidraProjects\NAV
set S=C:\SMEG\ghidra_scripts
set L=C:\SMEG\logs

echo === Etape 1 : import + symboles, sans analyse ===
call "%H%" %P% NAV_Project -import C:\SMEG\SMEG_PLUS_UPG\NAV\AppBin\f_BigQuick.bin.dec -overwrite ^
  -loader BinaryLoader -loader-baseAddr 0x01000000 -processor PowerPC:BE:32:default ^
  -scriptPath %S% -preScript ApplySmegSymbols.java %S%\nav_symbols.sym -noanalysis ^
  -log %L%\ghidra_nav_1.log -scriptlog %L%\ghidra_nav_1_script.log < nul
echo etape1 errorlevel=%ERRORLEVEL%

echo === Etape 2 : analyse automatique allegee ===
call "%H%" %P% NAV_Project -process f_BigQuick.bin.dec ^
  -scriptPath %S% -preScript LightAnalysisOptions.java ^
  -log %L%\ghidra_nav_2.log -scriptlog %L%\ghidra_nav_2_script.log < nul
echo etape2 errorlevel=%ERRORLEVEL%
