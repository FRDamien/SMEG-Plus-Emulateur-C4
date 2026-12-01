#!/usr/bin/env bash
# C4 sans véhicule simulé (test langue). Repart de la copie intacte.
cd ~/smeg/repo
cp artifacts/c4/nand-c4.pristine.raw artifacts/c4/nand-c4.raw
export SMEG_NAND=$PWD/artifacts/c4/nand-c4.raw
rm -f artifacts/phase3/interactive.serial.log
exec bash emulation/launch_ui.sh -name 'SMEG+ C4 (sans vehicule simule)'
