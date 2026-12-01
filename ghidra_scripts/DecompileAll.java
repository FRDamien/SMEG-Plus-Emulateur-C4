// Décompilation intégrale (lecture seule) : un fichier .c par classe C++ / namespace,
// + index.tsv (adresse, taille, fonction, fichier, statut). Parallèle, par lots, reprenable.
// Usage : -postScript DecompileAll.java <dossier_sortie> [threads] [timeout_s]
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileOptions;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.decompiler.parallel.DecompileConfigurer;
import ghidra.app.decompiler.parallel.DecompilerCallback;
import ghidra.app.decompiler.parallel.ParallelDecompiler;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.listing.Program;
import ghidra.program.model.symbol.Namespace;
import ghidra.util.task.TaskMonitor;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

public class DecompileAll extends GhidraScript {

    static class Res {
        Function f; String code; String status;
        Res(Function f, String code, String status) { this.f = f; this.code = code; this.status = status; }
    }

    static String fileFor(Function f) {
        Namespace ns = f.getParentNamespace();
        String n;
        if (ns != null && !ns.isGlobal()) {
            n = ns.getName(true);
        } else {
            String s = f.getName();
            n = s.length() > 0 && s.matches("^[A-Za-z].*") ? "_global_" + Character.toUpperCase(s.charAt(0)) : "_global_other";
        }
        n = n.replaceAll("[^A-Za-z0-9_.-]", "_");
        if (n.length() > 120) n = n.substring(0, 120);
        return n + ".c";
    }

    @Override
    protected void run() throws Exception {
        String[] a = getScriptArgs();
        Path out = Paths.get(a[0]);
        int threads = a.length > 1 ? Integer.parseInt(a[1]) : 8;
        int timeout = a.length > 2 ? Integer.parseInt(a[2]) : 60;
        Files.createDirectories(out);
        Path index = out.resolve("index.tsv");
        Set<String> done = new HashSet<>();
        if (Files.exists(index)) {
            for (String l : Files.readAllLines(index, StandardCharsets.UTF_8)) done.add(l.split("\t")[0]);
        }
        Program p = currentProgram;
        List<Function> todo = new ArrayList<>();
        FunctionIterator it = p.getFunctionManager().getFunctions(true);
        while (it.hasNext()) {
            Function f = it.next();
            if (f.isThunk() || f.isExternal()) continue;
            if (!done.contains(f.getEntryPoint().toString())) todo.add(f);
        }
        println("Fonctions à décompiler : " + todo.size() + " (déjà faites : " + done.size() + ")");
        System.setProperty("ghidra.decompiler.parallel.threads", Integer.toString(threads));

        DecompileConfigurer conf = d -> {
            DecompileOptions o = new DecompileOptions();
            o.grabFromProgram(p);
            d.setOptions(o);
            d.toggleCCode(true);
            d.toggleSyntaxTree(false);
            d.setSimplificationStyle("decompile");
        };
        DecompilerCallback<Res> cb = new DecompilerCallback<Res>(p, conf) {
            @Override
            public Res process(DecompileResults r, TaskMonitor m) {
                Function f = r.getFunction();
                if (r.decompileCompleted() && r.getDecompiledFunction() != null) {
                    return new Res(f, r.getDecompiledFunction().getC(), "ok");
                }
                return new Res(f, "/* échec : " + r.getErrorMessage() + " */\n", "fail");
            }
        };
        cb.setTimeout(timeout);

        int batch = 3000, total = todo.size(), n = 0;
        long t0 = System.currentTimeMillis();
        try (BufferedWriter idx = Files.newBufferedWriter(index, StandardCharsets.UTF_8,
                StandardOpenOption.CREATE, StandardOpenOption.APPEND)) {
            for (int i = 0; i < total; i += batch) {
                if (monitor.isCancelled()) break;
                List<Function> part = todo.subList(i, Math.min(total, i + batch));
                List<Res> rs = ParallelDecompiler.decompileFunctions(cb, part, monitor);
                rs.sort(Comparator.comparing(r -> r.f.getEntryPoint()));
                Map<String, StringBuilder> byFile = new TreeMap<>();
                for (Res r : rs) {
                    String fn = fileFor(r.f);
                    byFile.computeIfAbsent(fn, k -> new StringBuilder())
                        .append("\n// ===== ").append(r.f.getName(true)).append(" @ ")
                        .append(r.f.getEntryPoint()).append(" (").append(r.f.getBody().getNumAddresses())
                        .append(" o)\n").append(r.code);
                    idx.write(r.f.getEntryPoint() + "\t" + r.f.getBody().getNumAddresses() + "\t"
                        + r.f.getName(true).replace('\t', ' ') + "\t" + fn + "\t" + r.status + "\n");
                }
                for (Map.Entry<String, StringBuilder> e : byFile.entrySet()) {
                    Files.write(out.resolve(e.getKey()), e.getValue().toString().getBytes(StandardCharsets.UTF_8),
                        StandardOpenOption.CREATE, StandardOpenOption.APPEND);
                }
                idx.flush();
                n += rs.size();
                long s = (System.currentTimeMillis() - t0) / 1000;
                println(String.format("PROGRES %d/%d (%.1f%%) en %d s", n, total, 100.0 * n / total, s));
            }
        }
        cb.dispose();
        println("TERMINE : " + n + " fonctions");
    }
}
