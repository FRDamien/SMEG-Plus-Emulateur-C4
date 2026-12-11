package fr.smeg.mirror;

import java.io.BufferedReader;
import java.io.InputStreamReader;

/**
 * Banc d'essai du mode Waze SANS Shizuku, lancé par adb avec l'uid shell (comme scrcpy) :
 *
 *   adb shell CLASSPATH=$(pm path fr.smeg.mirror | cut -d: -f2) app_process / fr.smeg.mirror.VdMain \
 *       [port=8081] [composant=com.waze/.FreeMapAppActivity] [secondes=600]
 *
 * Même code que l'appli : VdService (instancié ici au lieu de Shizuku) appelé par VdClient (les
 * parcels passent par onTransact), VdFrameSource et HttpServer. Le tactile passe par l'appli
 * (TestReceiver -> service d'accessibilité avec setDisplayId), à défaut par l'injection shell.
 * Arrêt : touche Entrée, fin du délai, ou fin du processus (l'écran virtuel disparaît avec lui).
 */
public final class VdMain {
    public static void main(String[] a) throws Exception {
        android.os.Looper.prepareMainLooper();   // ActivityThread (ShellEnv) exige un Looper, comme scrcpy
        int port = a.length > 0 ? Integer.parseInt(a[0]) : 8081;
        String comp = a.length > 1 ? a[1] : WazeService.COMPONENT;
        int secs = a.length > 2 ? Integer.parseInt(a[2]) : 600;

        final VdClient c = new VdClient(new VdService());
        // Comme l'appli (réglage « barre forcée », défaut) ; SMEG_FORCE_NAV=0 pour l'ancien 800x480 sans rognage.
        boolean forceNav = !"0".equals(System.getenv("SMEG_FORCE_NAV"));
        Object[] r = c.start(WazeService.VD_W, WazeService.VD_H + (forceNav ? WazeService.NAV_PAD : 0), WazeService.VD_DPI,
                System.getenv("SMEG_CROP") != null ? Integer.parseInt(System.getenv("SMEG_CROP")) : WazeService.CROP_H,
                WazeService.QUALITY, 10, comp, WazeService.VD_W, forceNav);   // SMEG_CROP=528 : image entière (contrôle)
        final int id = (Integer) r[0];
        System.out.println("écran virtuel id=" + id + " ; lancement : " + r[1]);

        VdFrameSource src = new VdFrameSource(10, false, true, new VdFrameSource.InputHandler() {
            public String input(String t, int x, int y, int x2, int y2, int ms) {
                String res;
                if ("tap".equals(t) || "swipe".equals(t)) {
                    res = "accessibilité : " + VdEngine.exec("am", "broadcast", "-n", "fr.smeg.mirror/.TestReceiver",
                            "-a", "fr.smeg.mirror.TEST_GESTURE", "--ei", "d", String.valueOf(id), "--es", "t", t,
                            "--ei", "x", String.valueOf(x), "--ei", "y", String.valueOf(y),
                            "--ei", "x2", String.valueOf(x2), "--ei", "y2", String.valueOf(y2), "--ei", "ms", String.valueOf(ms))
                          .replaceAll("\\s+", " ");
                    if (res.contains("inactif") || !res.contains("dispatchGesture=true"))
                        res += " | injection shell : " + c.touch(t, x, y, x2, y2, ms);
                } else if ("back".equals(t)) {
                    res = "injection shell BACK : " + c.key(4);
                } else res = "ignoré";
                System.out.println("input " + t + " " + x + "," + y + " -> " + res);
                return res;
            }
        });
        src.setClient(c);
        HttpServer server = new HttpServer(src, port);
        server.start();
        System.out.println("HTTP sur le port " + port + " ; " + c.status());

        final long end = System.currentTimeMillis() + secs * 1000L;
        final boolean[] stop = {false};
        Thread t = new Thread(new Runnable() { public void run() {
            try { if (new BufferedReader(new InputStreamReader(System.in)).readLine() != null) stop[0] = true; }
            catch (Exception ignored) {}
        }});
        t.setDaemon(true);
        t.start();
        while (!stop[0] && System.currentTimeMillis() < end) Thread.sleep(500);
        server.close();
        src.close();
        c.stop();
        System.out.println("arrêt : écran virtuel libéré");
        System.exit(0);
    }
}
