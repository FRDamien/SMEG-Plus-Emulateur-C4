package fr.smeg.mirror;

import android.os.Binder;
import android.os.Build;
import android.os.Bundle;
import android.os.IBinder;
import android.os.Looper;
import android.util.Log;

import java.lang.reflect.Field;
import java.lang.reflect.Method;

/**
 * Point d'entrée du processus shell (uid 2000) du mode Waze :
 *
 *   CLASSPATH=<apk de SmegMirror> app_process / fr.smeg.mirror.VdStarter
 *
 * lancé par Shizuku (Shizuku.newProcess, depuis WazeService) ou à la main par adb pour les essais.
 * Crée VdService, puis remet son binder à l'appli en appelant le ContentProvider VdProvider
 * (même principe que le ServiceStarter de Shizuku ; appel adapté des wrappers de scrcpy, Apache 2.0).
 * Le processus s'arrête quand l'appli meurt ou sur demande (transaction destroy).
 *
 * Pourquoi pas Shizuku.bindUserService : avec Shizuku 13.6 sur HyperOS / Android 15, le lanceur de
 * UserService plante dans LoadedApk.makeApplication (NullPointerException), vérifié sur le Redmi.
 */
public final class VdStarter {
    static final String AUTHORITY = "fr.smeg.mirror.vd";
    private static IBinder appBinder;   // gardé pour linkToDeath

    public static void main(String[] args) throws Exception {
        if (Looper.myLooper() == null) Looper.prepareMainLooper();
        ShellEnv.context();
        VdService service = new VdService();
        Bundle extras = new Bundle();
        extras.putBinder("vd", service);
        Bundle reply = callProvider("attach", extras);
        if (reply == null || reply.getBinder("app") == null) {
            Log.e(VdEngine.TAG, "l'appli SmegMirror n'a pas accepté le service shell");
            System.out.println("échec : l'appli SmegMirror (mode Waze démarré ?) n'a pas accepté le service");
            System.exit(1);
        }
        appBinder = reply.getBinder("app");
        appBinder.linkToDeath(new IBinder.DeathRecipient() {
            public void binderDied() {
                Log.i(VdEngine.TAG, "appli arrêtée : fin du service shell");
                System.exit(0);
            }
        }, 0);
        Log.i(VdEngine.TAG, "service shell remis à l'appli");
        System.out.println("service shell remis à l'appli");
        Looper.loop();
    }

    /** IActivityManager.getContentProviderExternal(...).provider.call(...) par réflexion. */
    private static Bundle callProvider(String method, Bundle extras) throws Exception {
        Class<?> amn = Class.forName("android.app.ActivityManagerNative");
        Object am = amn.getDeclaredMethod("getDefault").invoke(null);
        IBinder token = new Binder();
        Object holder;
        try {
            holder = am.getClass().getMethod("getContentProviderExternal", String.class, int.class, IBinder.class, String.class)
                    .invoke(am, AUTHORITY, 0, token, "smegmirror");
        } catch (NoSuchMethodException e) {
            holder = am.getClass().getMethod("getContentProviderExternal", String.class, int.class, IBinder.class)
                    .invoke(am, AUTHORITY, 0, token);
        }
        if (holder == null) throw new IllegalStateException("fournisseur " + AUTHORITY + " introuvable");
        Field pf = holder.getClass().getDeclaredField("provider");
        pf.setAccessible(true);
        Object provider = pf.get(holder);
        try {
            Method call;
            if (Build.VERSION.SDK_INT >= 31) {
                call = provider.getClass().getMethod("call", android.content.AttributionSource.class,
                        String.class, String.class, String.class, Bundle.class);
                return (Bundle) call.invoke(provider, ShellEnv.context().getAttributionSource(),
                        AUTHORITY, method, null, extras);
            }
            try {
                call = provider.getClass().getMethod("call", String.class, String.class, String.class,
                        String.class, String.class, Bundle.class);
                return (Bundle) call.invoke(provider, ShellEnv.SHELL_PACKAGE, null, AUTHORITY, method, null, extras);
            } catch (NoSuchMethodException e1) {
                call = provider.getClass().getMethod("call", String.class, String.class, String.class,
                        String.class, Bundle.class);
                return (Bundle) call.invoke(provider, ShellEnv.SHELL_PACKAGE, AUTHORITY, method, null, extras);
            }
        } finally {
            try {
                am.getClass().getMethod("removeContentProviderExternal", String.class, IBinder.class)
                        .invoke(am, AUTHORITY, token);
            } catch (Throwable ignored) {}
        }
    }
}
