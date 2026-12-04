@echo off
rem Usage : analyse.bat <NOM_PROJET> <binaire> <fichier.sym> <base_hexa>
rem Import + symboles (sauvegarde), puis analyse automatique allégée. Projet dans C:\SMEG\GhidraProjects\<NOM_PROJET>
set GHIDRA_HEADLESS_MAXMEM=10G
set H=C:\opt\Ghidra\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat
set P=C:\SMEG\GhidraProjects\%1
set S=C:\SMEG\ghidra_scripts
set L=C:\SMEG\logs
if not exist %P% mkdir %P%

echo === Etape 1 : import + symboles, sans analyse ===
call "%H%" %P% %1_Project -import %2 -overwrite ^
  -loader BinaryLoader -loader-baseAddr %4 -processor PowerPC:BE:32:default ^
  -scriptPath %S% -preScript ApplySmegSymbols.java %3 -noanalysis ^
  -log %L%\ghidra_%1_1.log -scriptlog %L%\ghidra_%1_1_script.log < nul
echo etape1 errorlevel=%ERRORLEVEL%

echo === Etape 2 : analyse automatique allegee ===
call "%H%" %P% %1_Project -process -scriptPath %S% -preScript LightAnalysisOptions.java ^
  -log %L%\ghidra_%1_2.log -scriptlog %L%\ghidra_%1_2_script.log < nul
echo etape2 errorlevel=%ERRORLEVEL%
