package fr.smeg.mirror;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.content.Context;
import android.content.Intent;
import android.graphics.Path;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.util.Log;
import android.view.accessibility.AccessibilityEvent;

/**
 * Service d'accessibilité qui rejoue sur le téléphone les touchers faits sur l'écran du SMEG
 * (appui, glissé, Retour / Accueil / Récents). Inspiré de RemoteService.kt de vitRemote, réduit au
 * strict nécessaire : il ne lit pas le contenu des fenêtres et ne réagit à aucun événement.
 * Il n'est actif que si l'UTILISATEUR l'active lui-même dans Réglages > Accessibilité.
 */
public class TouchService extends AccessibilityService {
    static volatile TouchService instance;
    private final Handler main = new Handler(Looper.getMainLooper());

    @Override
    protected void onServiceConnected() {
        super.onServiceConnected();
        instance = this;
        Log.i(MirrorService.TAG, "contrôle tactile actif");
    }

    @Override
    public boolean onUnbind(Intent intent) {
        instance = null;
        return super.onUnbind(intent);
    }

    @Override
    public void onDestroy() {
        instance = null;
        super.onDestroy();
    }

    @Override public void onAccessibilityEvent(AccessibilityEvent event) { }
    @Override public void onInterrupt() { }

    /** Le service est-il coché dans les réglages d'accessibilité ? (lecture seule) */
    static boolean isEnabledInSettings(Context ctx) {
        String s = Settings.Secure.getString(ctx.getContentResolver(),
                Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES);
        return s != null && s.contains(ctx.getPackageName() + "/");
    }

    boolean tap(float x, float y) {
        Path p = new Path();
        p.moveTo(x, y);
        return stroke(p, 60);
    }

    boolean swipe(float x, float y, float x2, float y2, int ms) {
        Path p = new Path();
        p.moveTo(x, y);
        p.lineTo(x2, y2);
        return stroke(p, ms);
    }

    boolean global(String t) {
        final int a = "back".equals(t) ? GLOBAL_ACTION_BACK
                : "home".equals(t) ? GLOBAL_ACTION_HOME : GLOBAL_ACTION_RECENTS;
        main.post(new Runnable() { public void run() { performGlobalAction(a); } });
        return true;
    }

    /** Geste sur un écran donné (écran virtuel du mode Waze) : setDisplayId exige Android 11 (API 30). */
    boolean tapOn(int displayId, float x, float y) {
        Path p = new Path();
        p.moveTo(x, y);
        return stroke(p, 60, displayId);
    }

    boolean swipeOn(int displayId, float x, float y, float x2, float y2, int ms) {
        Path p = new Path();
        p.moveTo(x, y);
        p.lineTo(x2, y2);
        return stroke(p, ms, displayId);
    }

    private boolean stroke(Path p, int ms) { return stroke(p, ms, -1); }

    /** Dernier compte rendu asynchrone (terminé / annulé), pour l'état et les tests. */
    static volatile String lastGesture = "aucun";

    /** dispatchGesture existe depuis Android 7.0 (API 24). Renvoie la réponse de dispatchGesture. */
    private boolean stroke(final Path p, final int ms, final int displayId) {
        if (Build.VERSION.SDK_INT < 24) return false;
        if (displayId > 0 && Build.VERSION.SDK_INT < 30) return false;
        final boolean[] ok = {false};
        final java.util.concurrent.CountDownLatch done = new java.util.concurrent.CountDownLatch(1);
        main.post(new Runnable() {
            public void run() {
                try {
                    GestureDescription.Builder b = new GestureDescription.Builder()
                            .addStroke(new GestureDescription.StrokeDescription(p, 0, Math.max(1, ms)));
                    if (displayId > 0) b.setDisplayId(displayId);
                    ok[0] = dispatchGesture(b.build(), new GestureResultCallback() {
                        @Override public void onCompleted(GestureDescription g) {
                            lastGesture = "terminé (écran " + displayId + ")";
                        }
                        @Override public void onCancelled(GestureDescription g) {
                            lastGesture = "annulé (écran " + displayId + ")";
                            Log.w(MirrorService.TAG, "geste annulé, écran " + displayId);
                        }
                    }, null);
                    if (!ok[0]) Log.w(MirrorService.TAG, "geste refusé, écran " + displayId);
                } catch (Exception e) {
                    Log.w(MirrorService.TAG, "geste impossible : " + e);
                } finally {
                    done.countDown();
                }
            }
        });
        try { done.await(500, java.util.concurrent.TimeUnit.MILLISECONDS); } catch (InterruptedException ignored) {}
        return ok[0];
    }
}
