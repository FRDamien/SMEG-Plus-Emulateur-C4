package fr.smeg.mirror;

import android.app.Application;
import android.app.Instrumentation;
import android.content.AttributionSource;
import android.content.Context;
import android.content.ContextWrapper;
import android.content.pm.ApplicationInfo;
import android.os.Build;
import android.os.Process;

import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

/**
 * Environnement du processus « shell » (uid 2000) : processus de service Shizuku (UserService)
 * ou lancement direct par adb (app_process, banc d'essai VdMain).
 *
 * Fournit un Context dont le nom de paquet est « com.android.shell » : le système vérifie que le
 * paquet appelant appartient bien à l'uid appelant (sinon createVirtualDisplay est refusé).
 * Adapté de scrcpy (FakeContext.java et Workarounds.java, Genymobile, licence Apache 2.0).
 */
final class ShellEnv {
    static final String SHELL_PACKAGE = "com.android.shell";
    private static Context context;

    private ShellEnv() {}

    static synchronized Context context() {
        if (context == null) context = new ShellContext(systemContext());
        return context;
    }

    /** Contexte système : celui de l'ActivityThread existant (Shizuku) ou d'un ActivityThread créé ici (adb). */
    private static Context systemContext() {
        try {
            Class<?> atc = Class.forName("android.app.ActivityThread");
            Object at = atc.getMethod("currentActivityThread").invoke(null);
            if (at == null) at = createActivityThread(atc);
            Method gsc = atc.getDeclaredMethod("getSystemContext");
            gsc.setAccessible(true);
            return (Context) gsc.invoke(at);
        } catch (Exception e) {
            throw new RuntimeException("contexte système indisponible : " + e, e);
        }
    }

    /** Comme scrcpy Workarounds : ActivityThread minimal pour un processus app_process nu. */
    private static Object createActivityThread(Class<?> atc) throws Exception {
        Constructor<?> ctor = atc.getDeclaredConstructor();
        ctor.setAccessible(true);
        Object at = ctor.newInstance();
        Field cur = atc.getDeclaredField("sCurrentActivityThread");
        cur.setAccessible(true);
        cur.set(null, at);
        Field sys = atc.getDeclaredField("mSystemThread");
        sys.setAccessible(true);
        sys.setBoolean(at, true);
        if (Build.VERSION.SDK_INT >= 31) {
            try {   // ConfigurationController (Android 12+), nécessaire à getDisplayInfo sur certains appareils
                Class<?> ccc = Class.forName("android.app.ConfigurationController");
                Class<?> ati = Class.forName("android.app.ActivityThreadInternal");
                Constructor<?> cc = ccc.getDeclaredConstructor(ati);
                cc.setAccessible(true);
                Field f = atc.getDeclaredField("mConfigurationController");
                f.setAccessible(true);
                f.set(at, cc.newInstance(at));
            } catch (Throwable ignored) {}
        }
        try {   // mBoundApplication.appInfo.packageName = com.android.shell
            Class<?> abd = Class.forName("android.app.ActivityThread$AppBindData");
            Constructor<?> c = abd.getDeclaredConstructor();
            c.setAccessible(true);
            Object data = c.newInstance();
            ApplicationInfo ai = new ApplicationInfo();
            ai.packageName = SHELL_PACKAGE;
            Field aif = abd.getDeclaredField("appInfo");
            aif.setAccessible(true);
            aif.set(data, ai);
            Field mba = atc.getDeclaredField("mBoundApplication");
            mba.setAccessible(true);
            mba.set(at, data);
        } catch (Throwable ignored) {}
        return at;
    }

    /** Après création du contexte : Application minimale (comme scrcpy fillAppContext). */
    static void fillAppContext() {
        try {
            Class<?> atc = Class.forName("android.app.ActivityThread");
            Object at = atc.getMethod("currentActivityThread").invoke(null);
            Field f = atc.getDeclaredField("mInitialApplication");
            f.setAccessible(true);
            if (f.get(at) == null) f.set(at, Instrumentation.newApplication(Application.class, context()));
        } catch (Throwable ignored) {}
    }

    static final class ShellContext extends ContextWrapper {
        ShellContext(Context base) { super(base); }
        @Override public String getPackageName() { return SHELL_PACKAGE; }
        @Override public String getOpPackageName() { return SHELL_PACKAGE; }
        @Override public Context getApplicationContext() { return this; }
        @Override public AttributionSource getAttributionSource() {
            if (Build.VERSION.SDK_INT < 31) return super.getAttributionSource();
            return new AttributionSource.Builder(Process.SHELL_UID).setPackageName(SHELL_PACKAGE).build();
        }
    }
}
