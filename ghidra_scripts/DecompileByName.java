// Décompile des fonctions par nom (sous-chaîne) et écrit le pseudo-C dans un fichier.
// Usage headless : -postScript DecompileByName.java <sortie.c> <motif1> [<motif2> ...]
// @category SMEG
import java.io.*;
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.Function;

public class DecompileByName extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        try (PrintWriter out = new PrintWriter(new OutputStreamWriter(new FileOutputStream(a[0]), "UTF-8"))) {
            for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
                boolean ok = false;
                for (int i = 1; i < a.length; i++) if (f.getName(true).contains(a[i])) ok = true;
                if (!ok) continue;
                DecompileResults r = di.decompileFunction(f, 120, monitor);
                out.println("// ===== " + f.getName(true) + " @ " + f.getEntryPoint());
                out.println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "// échec : " + r.getErrorMessage());
            }
        }
        di.dispose();
    }
}
