package fr.smeg.mirror;

/** Tests unitaires (sans JUnit) de la conversion image 800x480 -> écran réel. ./test-pc/run.sh test */
public class CoordsTest {
    static int ok, ko;

    static void eq(String nom, Object attendu, Object obtenu) {
        boolean b = String.valueOf(attendu).equals(String.valueOf(obtenu));
        if (b) ok++; else ko++;
        System.out.println((b ? "OK  " : "ÉCHEC ") + nom + " : attendu " + attendu + ", obtenu " + obtenu);
    }

    static String p(float[] a) { return a == null ? "null" : Math.round(a[0] * 10) / 10f + "," + Math.round(a[1] * 10) / 10f; }
    static String r(int[] a) { return a[0] + "," + a[1] + "," + a[2] + "," + a[3]; }

    public static void main(String[] x) {
        // Paysage 2400x1080 (choix de l'utilisateur) : capture 800x360, bandes de 60 px haut et bas.
        eq("paysage rect", "0,60,800,360", r(Coords.contentRect(2400, 1080)));
        eq("paysage centre", "1201.5,541.5", p(Coords.toScreen(400, 240, 2400, 1080, false)));
        eq("paysage coin haut-gauche utile", "1.5,1.5", p(Coords.toScreen(0, 60, 2400, 1080, false)));
        eq("paysage coin bas-droit utile", "2398.5,1078.5", p(Coords.toScreen(799, 419, 2400, 1080, false)));
        eq("paysage bande haute ignorée", "null", p(Coords.toScreen(400, 30, 2400, 1080, false)));
        eq("paysage bande basse (boutons) ignorée", "null", p(Coords.toScreen(400, 450, 2400, 1080, false)));
        eq("paysage y=420 ignoré (1re ligne de bande)", "null", p(Coords.toScreen(400, 420, 2400, 1080, false)));
        eq("paysage fin de glissé dans la bande -> bord", "1201.5,1078.5", p(Coords.toScreen(400, 470, 2400, 1080, true)));
        // Paysage 2340x1080 : 800x368, bandes de 56 px.
        eq("paysage 2340 rect", "0,56,800,368", r(Coords.contentRect(2340, 1080)));
        // Portrait 1080x2400 : capture 216x480, bandes de 292 px à gauche et à droite.
        eq("portrait rect", "292,0,216,480", r(Coords.contentRect(1080, 2400)));
        eq("portrait centre", "542.5,1202.5", p(Coords.toScreen(400, 240, 1080, 2400, false)));
        eq("portrait bande gauche ignorée", "null", p(Coords.toScreen(100, 240, 1080, 2400, false)));
        eq("portrait bande droite ignorée", "null", p(Coords.toScreen(508, 240, 1080, 2400, false)));
        eq("portrait glissé vers la gauche -> bord", "2.5,1202.5", p(Coords.toScreen(100, 240, 1080, 2400, true)));
        // Portrait 1080x2340 (téléphone de l'émulateur) : 222x480.
        eq("portrait 2340 rect", "289,0,222,480", r(Coords.contentRect(1080, 2340)));
        // Écran plus petit que 800x480 : jamais agrandi, centré.
        eq("petit écran rect", "80,0,640,480", r(Coords.contentRect(640, 480)));
        eq("petit écran origine", "0.5,0.5", p(Coords.toScreen(80, 0, 640, 480, false)));
        // Capture = même calcul que MirrorService.computeSize.
        eq("captureSize paysage", "800,360", Coords.captureSize(2400, 1080)[0] + "," + Coords.captureSize(2400, 1080)[1]);
        System.out.println(ok + " OK, " + ko + " échec(s)");
        if (ko > 0) System.exit(1);
    }
}
