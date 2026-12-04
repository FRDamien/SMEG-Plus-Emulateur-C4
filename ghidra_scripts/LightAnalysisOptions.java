// Désactive les analyseurs les plus gourmands pour un binaire brut de 40 Mo.
// Usage headless : -preScript LightAnalysisOptions.java
// @category SMEG

import ghidra.app.script.GhidraScript;

public class LightAnalysisOptions extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] off = {
            "Decompiler Parameter ID",   // décompile chaque fonction : énorme en mémoire/temps
            "Embedded Media",            // faux positifs PNG/GIF dans les données
            "Decompiler Switch Analysis",
        };
        for (String name : off) {
            try {
                setAnalysisOption(currentProgram, name, "false");
                println("analyseur désactivé : " + name);
            } catch (Exception e) {
                println("option introuvable : " + name);
            }
        }
    }
}
