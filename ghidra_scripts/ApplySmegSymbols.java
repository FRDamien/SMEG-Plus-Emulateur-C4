// Applique une table de symboles format nm ("adresse type nom") au programme courant.
// T/W -> fonctions ; B/D/R/V -> labels. Crée un bloc non initialisé pour le BSS hors fichier.
// Usage headless : -preScript ApplySmegSymbols.java <fichier.sym>
// @category SMEG

import java.io.*;
import java.util.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.symbol.*;

public class ApplySmegSymbols extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 1) { printerr("Usage: ApplySmegSymbols <fichier.sym>"); return; }

        List<long[]> addrs = new ArrayList<>();
        List<String> names = new ArrayList<>();
        List<Character> types = new ArrayList<>();
        long maxAddr = 0;
        try (BufferedReader r = new BufferedReader(new FileReader(args[0]))) {
            String ln;
            while ((ln = r.readLine()) != null) {
                String[] p = ln.trim().split("\\s+");
                if (p.length < 3) continue;
                long a = Long.parseLong(p[0], 16);
                addrs.add(new long[]{a}); types.add(p[1].charAt(0)); names.add(p[2]);
                maxAddr = Math.max(maxAddr, a);
            }
        }

        Memory mem = currentProgram.getMemory();
        long hi = mem.getMaxAddress().getOffset();
        if (maxAddr > hi) {
            Address start = toAddr(hi + 1);
            long len = (maxAddr - hi) + 0x1000;
            MemoryBlock b = mem.createUninitializedBlock("BSS_EXTRA", start, len, false);
            b.setRead(true); b.setWrite(true);
            println(String.format("Bloc BSS_EXTRA créé : %s (+0x%X)", start, len));
        }

        int labels = 0, funcs = 0, skipped = 0;
        List<Address> funcAddrs = new ArrayList<>();
        monitor.initialize(names.size());
        monitor.setMessage("Labels");
        for (int i = 0; i < names.size(); i++) {
            monitor.checkCancelled();
            monitor.incrementProgress(1);
            Address a = toAddr(addrs.get(i)[0]);
            if (!mem.contains(a)) { skipped++; continue; }
            try {
                createLabel(a, names.get(i), true, SourceType.IMPORTED);
                labels++;
            } catch (Exception e) { skipped++; continue; }
            char t = types.get(i);
            if (t == 'T' || t == 'W') funcAddrs.add(a);
        }

        monitor.initialize(funcAddrs.size());
        monitor.setMessage("Fonctions");
        for (Address a : funcAddrs) {
            monitor.checkCancelled();
            monitor.incrementProgress(1);
            if (getFunctionAt(a) != null) continue;
            try {
                disassemble(a);
                if (createFunction(a, null) != null) funcs++;
            } catch (Exception e) { /* ignore */ }
        }
        println(String.format("ApplySmegSymbols : %d labels, %d fonctions, %d ignorés", labels, funcs, skipped));
    }
}
