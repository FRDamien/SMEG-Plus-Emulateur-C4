// Liste les appelants (références) des adresses données. Lecture seule.
// Usage : -postScript RefsTo.java sortie.txt 0xADR1 0xADR2 ...
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.Reference;
import java.io.PrintWriter;

public class RefsTo extends GhidraScript {
    @Override
    protected void run() throws Exception {
        String[] a = getScriptArgs();
        try (PrintWriter out = new PrintWriter(a[0], "UTF-8")) {
            for (int i = 1; i < a.length; i++) {
                Address t = toAddr(a[i]);
                Function tf = getFunctionAt(t);
                out.println("== " + a[i] + " " + (tf != null ? tf.getName(true) : "?"));
                for (Reference r : getReferencesTo(t)) {
                    Function f = getFunctionContaining(r.getFromAddress());
                    out.println("  " + r.getFromAddress() + " " + r.getReferenceType() + " " +
                        (f != null ? f.getName(true) + " @" + f.getEntryPoint() : "?"));
                }
            }
        }
    }
}
