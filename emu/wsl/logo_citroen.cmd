symAdd(sysSymTbl, "smegDiagInstance", 0x015cc530, 5, 0)
symAdd(sysSymTbl, "smegReplaceBootScreen", 0x015c7f4c, 5, 0)
diagInst = smegDiagInstance()
smegReplaceBootScreen(diagInst)
