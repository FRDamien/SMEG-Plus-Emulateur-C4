set pagination off
set confirm off
set architecture powerpc:common
set endian big
target remote artifacts/phase3/interactive.gdb
maintenance packet Qqemu.PhyMemMode:1
source /mnt/c/SMEG/emu/wsl/gdb_trace.py
