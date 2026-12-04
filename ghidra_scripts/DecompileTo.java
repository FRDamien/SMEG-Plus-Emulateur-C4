// Décompile des fonctions (adresses hexa) et écrit le pseudo-C dans un fichier.
// Usage headless : -postScript DecompileTo.java <sortie.c> <adr1> [<adr2> ...]
// @category SMEG

import java.io.*;
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.Function;

public class DecompileTo extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        try (PrintWriter out = new PrintWriter(new OutputStreamWriter(new FileOutputStream(a[0]), "UTF-8"))) {
            for (int i = 1; i < a.length; i++) {
                Function f = getFunctionAt(toAddr(Long.parseLong(a[i].replace("0x", ""), 16)));
                if (f == null) { out.println("// pas de fonction à " + a[i]); continue; }
                DecompileResults r = di.decompileFunction(f, 120, monitor);
                out.println("// ===== " + f.getName(true) + " @ " + f.getEntryPoint());
                out.println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "// échec : " + r.getErrorMessage());
            }
        }
        di.dispose();
    }
}
