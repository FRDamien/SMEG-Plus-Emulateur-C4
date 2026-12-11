package fr.smeg.mirror;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/**
 * Point d'essai : rejoue un geste par le service d'accessibilité sur un écran donné.
 * Réservé au shell / système : le manifeste exige la permission DUMP pour l'émetteur (aucune appli
 * ordinaire ne l'a). Sert au banc d'essai VdMain (lancé par adb), qui n'a pas accès au service
 * d'accessibilité de l'appli.
 *   am broadcast -n fr.smeg.mirror/.TestReceiver -a fr.smeg.mirror.TEST_GESTURE --ei d 5 --es t tap --ei x 400 --ei y 240
 */
public class TestReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context ctx, final Intent i) {
        if ("fr.smeg.mirror.TEST_AUTO".equals(i.getAction())) {
            // Même chemin que CarReceiver à la connexion de la voiture (appli en arrière-plan).
            final PendingResult pr = goAsync();
            final Context c = ctx;
            final boolean sz = i.getBooleanExtra("shizuku", false);
            new Thread(new Runnable() { public void run() {
                String r = CarReceiver.start(c, sz);
                Journal.log("essai démarrage auto : " + r);
                pr.setResultData(r);
                pr.finish();
            }}).start();
            return;
        }
        if ("fr.smeg.mirror.TEST_WAZE".equals(i.getAction())) {
            // Démarre / arrête le mode Waze comme le bouton de l'appli (essais par adb ; réservé au shell).
            Intent s = new Intent(ctx, WazeService.class);
            // Essais par adb : --ei q <qualité JPEG> --ei w <largeur envoyée> --ei fps <images/s max> --ei fmt <0 JPEG | 1 RAW>
            android.content.SharedPreferences.Editor pe = ctx.getSharedPreferences(MainActivity.PREFS, Context.MODE_PRIVATE).edit();
            if (i.hasExtra("q")) pe.putInt("quality", i.getIntExtra("q", WazeService.QUALITY));
            if (i.hasExtra("w")) pe.putInt("out_w", i.getIntExtra("w", WazeService.OUT_W));
            if (i.hasExtra("fps")) pe.putInt("fps", i.getIntExtra("fps", 10));
            if (i.hasExtra("fmt")) pe.putInt("format", i.getIntExtra("fmt", 0));   // 0 JPEG, 1 RAW (voie GPU)
            pe.apply();
            String r;
            try {
                if (i.getBooleanExtra("on", true)) { ctx.startForegroundService(s); r = "démarrage demandé"; }
                else { ctx.stopService(s); r = "arrêt demandé"; }
            } catch (Exception e) { r = "refusé : " + e; }
            setResultData(r + " ; " + MainActivity.shizukuState());
            return;
        }
        if (!"fr.smeg.mirror.TEST_GESTURE".equals(i.getAction())) return;
        final PendingResult pr = goAsync();
        new Thread(new Runnable() {
            public void run() {
                String r;
                TouchService ts = TouchService.instance;
                int d = i.getIntExtra("d", -1);
                String t = i.getStringExtra("t");
                int x = i.getIntExtra("x", 0), y = i.getIntExtra("y", 0);
                if (ts == null) r = "service d'accessibilité inactif";
                else if ("swipe".equals(t))
                    r = "dispatchGesture=" + ts.swipeOn(d, x, y, i.getIntExtra("x2", x), i.getIntExtra("y2", y),
                            i.getIntExtra("ms", 300));
                else r = "dispatchGesture=" + ts.tapOn(d, x, y);
                try { Thread.sleep(800); } catch (InterruptedException ignored) {}
                pr.setResultData(r + " ; résultat " + TouchService.lastGesture);
                pr.finish();
            }
        }).start();
    }
}
