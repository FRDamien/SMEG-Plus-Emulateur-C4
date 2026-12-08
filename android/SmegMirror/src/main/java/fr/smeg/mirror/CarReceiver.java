package fr.smeg.mirror;

import android.bluetooth.BluetoothDevice;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.util.Log;

import rikka.shizuku.Shizuku;

/**
 * Démarrage / arrêt automatique du mode Waze quand le téléphone se connecte / se déconnecte du
 * Bluetooth de la voiture (ACL_CONNECTED / ACL_DISCONNECTED : diffusions autorisées aux récepteurs
 * déclarés dans le manifeste). Réglage dans l'appli : case « démarrage auto » + nom Bluetooth de la
 * voiture (« Citroën » par défaut, comparé sans tenir compte des majuscules).
 *
 * Android 12+ refuse souvent de lancer un service au premier plan depuis l'arrière-plan : on essaie
 * d'abord directement, puis par Shizuku (« am start-foreground-service » avec l'uid shell, qui est
 * exempté de cette restriction).
 */
public class CarReceiver extends BroadcastReceiver {
    static final String DEF_CAR = "Citroën";

    @Override
    public void onReceive(final Context ctx, final Intent i) {
        final String a = i.getAction();
        if (!BluetoothDevice.ACTION_ACL_CONNECTED.equals(a) && !BluetoothDevice.ACTION_ACL_DISCONNECTED.equals(a)) return;
        final SharedPreferences sp = ctx.getSharedPreferences(MainActivity.PREFS, Context.MODE_PRIVATE);
        if (!sp.getBoolean("auto_start", true)) return;
        java.io.File dir = ctx.getExternalFilesDir(null);
        if (dir != null) Journal.init(new java.io.File(dir, "journal.txt"));

        BluetoothDevice d = i.getParcelableExtra(BluetoothDevice.EXTRA_DEVICE);
        String name;
        try { name = d != null ? d.getName() : null; } catch (SecurityException e) { name = null; }
        String car = sp.getString("car_name", DEF_CAR);
        boolean isCar = name != null && car != null && !car.trim().isEmpty()
                && name.toLowerCase().contains(car.trim().toLowerCase());
        if (!isCar) return;

        final PendingResult pr = goAsync();
        final String devName = name;
        new Thread(new Runnable() { public void run() {
            try {
                if (BluetoothDevice.ACTION_ACL_CONNECTED.equals(a)) {
                    Journal.log("voiture connectée (" + devName + ") : démarrage auto du mode Waze");
                    Journal.log("démarrage auto : " + start(ctx));
                } else {
                    Journal.log("voiture déconnectée (" + devName + ") : arrêt auto du mode Waze");
                    ctx.stopService(new Intent(ctx, WazeService.class));
                }
            } catch (Throwable t) {
                Journal.log("ERREUR démarrage auto : " + t);
            } finally {
                pr.finish();
            }
        }}, "car-auto").start();
    }

    /** Lance WazeService ; renvoie la voie utilisée. */
    static String start(Context ctx) { return start(ctx, false); }

    static String start(Context ctx, boolean shizukuOnly) {
        if (WazeService.instance != null) return "déjà en marche";
        String direct;
        try {
            if (shizukuOnly) throw new IllegalStateException("essai : voie directe sautée");
            ctx.startForegroundService(new Intent(ctx, WazeService.class));
            return "direct";
        } catch (Throwable t) {
            direct = t.getClass().getSimpleName();
            Log.i(WazeService.TAG, "démarrage direct refusé : " + t);
        }
        // Repli Shizuku : le binder arrive par ShizukuProvider quelques instants après le lancement du processus.
        for (int k = 0; k < 20 && !WazeService.shizukuReady(); k++) {
            try { Thread.sleep(250); } catch (InterruptedException ignored) {}
        }
        if (!WazeService.shizukuReady()) return "ÉCHEC : direct refusé (" + direct + ") et Shizuku pas prêt";
        try {
            java.lang.reflect.Method m = Shizuku.class.getDeclaredMethod("newProcess", String[].class, String[].class, String.class);
            m.setAccessible(true);
            Process p = (Process) m.invoke(null, new String[]{"am", "start-foreground-service", "-n",
                    ctx.getPackageName() + "/" + WazeService.class.getName()}, null, null);
            java.io.InputStream in = p.getInputStream();
            byte[] b = new byte[512];
            int n = in.read(b);
            p.waitFor();
            return "par Shizuku (direct refusé : " + direct + ")" + (n > 0 ? " : " + new String(b, 0, n, "UTF-8").trim() : "");
        } catch (Throwable t) {
            return "ÉCHEC : direct refusé (" + direct + "), Shizuku : " + (t.getCause() != null ? t.getCause() : t);
        }
    }
}
