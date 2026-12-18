package fr.smeg.mirror;

import android.content.Context;
import android.os.Looper;
import android.util.Log;

import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.Executor;

/**
 * Garde le « Partage de connexion Bluetooth » allumé, depuis le processus shell (uid 2000, qui a
 * TETHER_PRIVILEGED).
 *
 * Pourquoi : quand le Bluetooth du téléphone est coupé puis rallumé (vu le 07/12 à 17:06 : coupé par
 * la barre rapide, rallumé par les services Google), Android remet le partage Bluetooth à « désactivé »
 * et ne le rallume jamais. Le SMEG ne peut alors plus monter le profil Internet (PAN) :
 * « Echec de la connexion » puis « HTTP ERROR 0 » dans le mirror.
 *
 * État lu dans « dumpsys bluetooth_manager » (PanService mTetherOn ; le contexte shell ne donne pas
 * l'adaptateur Bluetooth) ; allumage par TetheringManager.startTethering(TETHERING_BLUETOOTH).
 *
 * Essai par adb : CLASSPATH=<apk> app_process / fr.smeg.mirror.BtTether
 */
final class BtTether {
    private static final int TETHERING_BLUETOOTH = 2;  // TetheringManager.TETHERING_BLUETOOTH
    private static final int TETHERING_WIFI = 0;       // TetheringManager.TETHERING_WIFI
    private static final int WIFI_AP_STATE_ENABLED = 13, WIFI_AP_STATE_ENABLING = 12;
    private static boolean apEssaye;                   // état illisible : un seul essai d'allumage

    private BtTether() {}

    public static void main(String[] a) throws Exception {
        if (Looper.myLooper() == null) Looper.prepareMainLooper();
        ShellEnv.context();   // sur le fil principal (ActivityThread exige un Looper), comme VdStarter
        System.out.println(ensure());
        System.exit(0);
    }

    /** 1 = actif, 0 = désactivé, -1 = Bluetooth éteint / PAN absent, -2 = illisible. */
    static int state() {
        String d = VdEngine.exec("dumpsys", "bluetooth_manager");
        int i = d.indexOf("mTetherOn:");
        if (i < 0) return d.contains("PanService") ? -2 : -1;
        int j = i + 10;
        while (j < d.length() && d.charAt(j) == ' ') j++;
        return d.startsWith("true", j) ? 1 : 0;
    }

    /**
     * Point d'accès Wi-Fi du téléphone (demande du 18/12 : le Pi rejoint « 16AP » en Wi-Fi, le partage USB
     * est abandonné). Le point d'accès est celui réglé dans le téléphone (nom 16AP, WPA2, 2,4 GHz) : on
     * l'allume seulement, sans toucher à sa configuration. État : WifiManager.getWifiApState() (masqué).
     * 13 = actif, 12 = en cours, autre = éteint, -2 = illisible.
     */
    static int apState(Context ctx) {
        try {
            Object wm = ctx.getSystemService(Context.WIFI_SERVICE);
            return (Integer) wm.getClass().getMethod("getWifiApState").invoke(wm);
        } catch (Throwable e) {
            return -2;
        }
    }

    static synchronized String ensureAp() {
        try {
            Context ctx = ShellEnv.context();
            int s = apState(ctx);
            if (s == WIFI_AP_STATE_ENABLED) return "point d'accès Wi-Fi : actif";
            if (s == WIFI_AP_STATE_ENABLING) return "point d'accès Wi-Fi : en cours d'allumage";
            if (s == -2 && apEssaye) return "point d'accès Wi-Fi : état illisible (allumage déjà demandé)";
            apEssaye = true;
            String how = start(ctx, TETHERING_WIFI);
            for (int k = 0; k < 20 && apState(ctx) != WIFI_AP_STATE_ENABLED; k++) Thread.sleep(300);
            int f = apState(ctx);
            return "point d'accès Wi-Fi : était éteint -> allumé (" + how + ") ; maintenant "
                    + (f == WIFI_AP_STATE_ENABLED ? "actif" : f == -2 ? "état illisible" : "toujours éteint (" + f + ")");
        } catch (Throwable e) {
            Log.e(VdEngine.TAG, "point d'accès", e);
            return "point d'accès Wi-Fi : erreur " + (e.getCause() != null ? e.getCause() : e);
        }
    }

    /** Vérifie l'état et rallume le partage si besoin. Renvoie un texte court pour le journal. */
    static synchronized String ensure() {
        try {
            int s = state();
            if (s == 1) return "partage BT : actif";
            if (s == -1) return "partage BT : Bluetooth éteint ou profil PAN absent";
            if (s == -2) return "partage BT : état illisible";
            String how = start(ShellEnv.context(), TETHERING_BLUETOOTH);
            for (int k = 0; k < 10 && state() != 1; k++) Thread.sleep(300);
            return "partage BT : était DÉSACTIVÉ -> rallumé (" + how + ") ; maintenant "
                    + (state() == 1 ? "actif" : "toujours désactivé");
        } catch (Throwable e) {
            Log.e(VdEngine.TAG, "BtTether", e);
            return "partage BT : erreur " + (e.getCause() != null ? e.getCause() : e);
        }
    }

    private static String start(Context ctx, final int type) {
        try {
            // TetheringManager construit avec NOTRE contexte (paquet com.android.shell = uid 2000) : celui de
            // getSystemService garde le contexte système (paquet « android »), refusé (erreur 14).
            final android.os.IBinder b = (android.os.IBinder) Class.forName("android.os.ServiceManager")
                    .getMethod("getService", String.class).invoke(null, "tethering");
            Class<?> tmc = Class.forName("android.net.TetheringManager");
            Object tm = tmc.getDeclaredConstructor(Context.class, java.util.function.Supplier.class)
                    .newInstance(ctx, new java.util.function.Supplier<android.os.IBinder>() {
                        public android.os.IBinder get() { return b; }
                    });
            Class<?> reqB = Class.forName("android.net.TetheringManager$TetheringRequest$Builder");
            Object req = reqB.getMethod("build").invoke(reqB.getConstructor(int.class).newInstance(type));
            Class<?> cbI = Class.forName("android.net.TetheringManager$StartTetheringCallback");
            Object cb = Proxy.newProxyInstance(cbI.getClassLoader(), new Class<?>[]{cbI},
                    new java.lang.reflect.InvocationHandler() {
                        public Object invoke(Object proxy, Method m, Object[] args) {
                            Log.i(VdEngine.TAG, "startTethering " + (type == TETHERING_WIFI ? "Wi-Fi" : "BT") + " : " + m.getName()
                                    + (args != null && args.length > 0 ? " " + args[0] : ""));
                            return null;
                        }
                    });
            Executor ex = new Executor() { public void execute(Runnable r) { r.run(); } };
            Method st = tmc.getMethod("startTethering", req.getClass(), Executor.class, cbI);
            st.invoke(tm, req, ex, cb);
            return "TetheringManager";
        } catch (Throwable e) {
            Log.e(VdEngine.TAG, "startTethering", e);
            return "échec : " + (e.getCause() != null ? e.getCause() : e);
        }
    }
}
