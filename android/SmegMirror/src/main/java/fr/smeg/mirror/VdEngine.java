package fr.smeg.mirror;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.hardware.input.InputManager;
import android.media.Image;
import android.media.ImageReader;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.SystemClock;
import android.util.Log;
import android.view.InputDevice;
import android.view.InputEvent;
import android.view.KeyEvent;
import android.view.MotionEvent;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;

/**
 * Côté « shell » (uid 2000, via Shizuku ou adb) : écran virtuel dédié, appli (Waze) lancée dessus
 * en plein écran, images JPEG rognées, injection d'entrées (si le système l'autorise).
 *
 * Reprend la recette validée avec scrcpy 5.0.1 :
 *   --new-display=800x480/160 --no-vd-system-decorations
 * Sans barre de navigation, donc rien à rogner : voir noDesktopDecors() (avant le 07/12 : 800x526
 * rogné à 480, et Waze en navigation perdait sa barre d'heure d'arrivée).
 * Drapeaux de l'écran virtuel : ceux de scrcpy NewDisplayCapture (Apache 2.0), SANS
 * DESTROY_CONTENT_ON_REMOVAL : à l'arrêt, l'appli revient sur l'écran du téléphone.
 */
final class VdEngine {
    static final String TAG = "SmegMirrorVD";

    private static final int F_PUBLIC = DisplayManager.VIRTUAL_DISPLAY_FLAG_PUBLIC;
    private static final int F_PRESENTATION = DisplayManager.VIRTUAL_DISPLAY_FLAG_PRESENTATION;
    private static final int F_OWN_CONTENT_ONLY = DisplayManager.VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY;
    private static final int F_SUPPORTS_TOUCH = 1 << 6;
    private static final int F_ROTATES_WITH_CONTENT = 1 << 7;
    private static final int F_TRUSTED = 1 << 10;
    private static final int F_OWN_DISPLAY_GROUP = 1 << 11;
    private static final int F_ALWAYS_UNLOCKED = 1 << 12;
    private static final int F_TOUCH_FEEDBACK_DISABLED = 1 << 13;
    private static final int F_OWN_FOCUS = 1 << 14;
    private static final int F_DEVICE_DISPLAY_GROUP = 1 << 15;

    private final Object lock = new Object();
    private HandlerThread thread;
    private VirtualDisplay vd;
    private ImageReader reader;
    private Image pending;
    private byte[] lastJpeg;
    private long frameNo;
    private long demandUntil;
    private long lastEncodeAt;
    private boolean running;
    private Thread encoder;
    private int w, h, cropH, quality = 60, fps = 10;
    private volatile int displayId = -1;
    private volatile String launchResult = "";
    private Bitmap raw, out;
    private ByteBuffer padded;
    private final ByteArrayOutputStream jpegOut = new ByteArrayOutputStream(64 * 1024);

    int displayId() { return displayId; }

    /**
     * Crée l'écran virtuel w x h à dpi, y lance component (« paquet/.Activite ») en plein écran.
     * Renvoie l'identifiant de l'écran, ou lève une exception avec le message d'erreur.
     */
    int start(int w, int h, int dpi, int cropH, int quality, int fps, String component) throws Exception {
        synchronized (lock) {
            if (running) return displayId;
            this.w = w; this.h = h; this.cropH = Math.min(cropH, h);
            this.quality = quality; this.fps = Math.max(1, fps);
            running = true;
        }
        Context ctx = ShellEnv.context();
        ShellEnv.fillAppContext();
        thread = new HandlerThread("vd-capture");
        thread.start();
        Handler handler = new Handler(thread.getLooper());
        reader = ImageReader.newInstance(w, h, PixelFormat.RGBA_8888, 3);
        reader.setOnImageAvailableListener(new ImageReader.OnImageAvailableListener() {
            @Override public void onImageAvailable(ImageReader r) { onImage(r); }
        }, handler);

        int flags = F_PUBLIC | F_PRESENTATION | F_OWN_CONTENT_ONLY | F_SUPPORTS_TOUCH | F_ROTATES_WITH_CONTENT;
        if (Build.VERSION.SDK_INT >= 33) {
            flags |= F_TRUSTED | F_OWN_DISPLAY_GROUP | F_ALWAYS_UNLOCKED | F_TOUCH_FEEDBACK_DISABLED;
            if (Build.VERSION.SDK_INT >= 34) flags |= F_OWN_FOCUS | F_DEVICE_DISPLAY_GROUP;
        }
        // Banc d'essai (VdMain) : SMEG_VD_DROP=<masque hexa> retire des drapeaux (essais barre de navigation).
        String drop = System.getenv("SMEG_VD_DROP");
        if (drop != null && drop.length() > 0) flags &= ~Integer.parseInt(drop, 16);
        Log.i(TAG, "drapeaux écran virtuel = 0x" + Integer.toHexString(flags));
        noDesktopDecors();
        Constructor<DisplayManager> c = DisplayManager.class.getDeclaredConstructor(Context.class);
        c.setAccessible(true);
        DisplayManager dm = c.newInstance(ctx);
        try {
            vd = dm.createVirtualDisplay("SmegMirror", w, h, dpi, reader.getSurface(), flags);
        } catch (Exception e) {
            stop();
            throw e;
        }
        if (vd == null) { stop(); throw new IllegalStateException("createVirtualDisplay a renvoyé null"); }
        displayId = vd.getDisplay().getDisplayId();
        Log.i(TAG, "écran virtuel " + w + "x" + h + "/" + dpi + " id=" + displayId);

        encoder = new Thread(new Runnable() { public void run() { encodeLoop(); } }, "vd-jpeg");
        encoder.start();

        if (component != null && component.length() > 0) {
            // --windowingMode 1 = FULLSCREEN (sinon HyperOS met l'appli en fenêtre flottante).
            launchResult = exec("am", "start", "--display", String.valueOf(displayId),
                    "--windowingMode", "1", "-n", component);
            Log.i(TAG, "lancement : " + launchResult);
            launched = component;
        }
        return displayId;
    }

    /** Composant lancé sur l'écran virtuel, fermé (force-stop) à l'arrêt. */
    private volatile String launched;

    String launchResult() { return launchResult; }

    void stop() {
        synchronized (lock) {
            running = false;
            if (pending != null) { pending.close(); pending = null; }
            lock.notifyAll();
        }
        // Arrêt de SmegMirror = fermeture de l'appli lancée (Waze), AVANT de libérer l'écran virtuel
        // (sinon elle réapparaît sur l'écran du téléphone). uid shell : FORCE_STOP_PACKAGES accordé.
        String comp = launched;
        launched = null;
        if (comp != null && comp.indexOf('/') > 0) {
            Log.i(TAG, "fermeture : " + exec("am", "force-stop", comp.substring(0, comp.indexOf('/'))));
        }
        if (vd != null) { vd.release(); vd = null; }
        restoreDesktopDecors();
        synchronized (lock) {
            if (reader != null) { reader.close(); reader = null; }
        }
        if (thread != null) { thread.quitSafely(); thread = null; }
        displayId = -1;
    }

    // ------------------------------------------------------------------ images

    private void onImage(ImageReader r) {
        Image img;
        try { img = r.acquireLatestImage(); } catch (Exception e) { return; }
        if (img == null) return;
        synchronized (lock) {
            if (r != reader || !running) { img.close(); return; }
            if (pending != null) pending.close();
            pending = img;
            lock.notifyAll();
        }
    }

    private void encodeLoop() {
        while (true) {
            Bitmap bmp;
            synchronized (lock) {
                while (running && !(SystemClock.uptimeMillis() < demandUntil && pending != null)) {
                    try { lock.wait(500); } catch (InterruptedException e) { return; }
                }
                if (!running) return;
                bmp = copyPending();
                pending.close();
                pending = null;
            }
            long t0 = SystemClock.uptimeMillis();
            if (bmp != null) {
                jpegOut.reset();
                bmp.compress(Bitmap.CompressFormat.JPEG, quality, jpegOut);
                byte[] jpg = jpegOut.toByteArray();
                synchronized (lock) { lastJpeg = jpg; frameNo++; lastEncodeAt = SystemClock.uptimeMillis(); lock.notifyAll(); }
            }
            long wait = 1000L / fps - (SystemClock.uptimeMillis() - t0);
            if (wait > 0) try { Thread.sleep(wait); } catch (InterruptedException e) { return; }
        }
    }

    /** RGBA -> Bitmap, puis garde les cropH lignes du haut (retire la barre de navigation HyperOS). */
    private Bitmap copyPending() {
        try {
            Image img = pending;
            int iw = img.getWidth(), ih = img.getHeight();
            Image.Plane pl = img.getPlanes()[0];
            int bw = pl.getRowStride() / pl.getPixelStride();
            ByteBuffer buf = pl.getBuffer();
            buf.rewind();
            if (raw == null || raw.getWidth() != bw || raw.getHeight() != ih)
                raw = Bitmap.createBitmap(bw, ih, Bitmap.Config.ARGB_8888);
            int need = pl.getRowStride() * ih;
            if (buf.remaining() < need) {
                if (padded == null || padded.capacity() < need) padded = ByteBuffer.allocateDirect(need);
                padded.clear(); padded.put(buf); padded.rewind();
                raw.copyPixelsFromBuffer(padded);
            } else {
                raw.copyPixelsFromBuffer(buf);
            }
            int oh = Math.min(cropH, ih);
            if (out == null || out.getWidth() != iw || out.getHeight() != oh)
                out = Bitmap.createBitmap(iw, oh, Bitmap.Config.ARGB_8888);
            new Canvas(out).drawBitmap(raw, new Rect(0, 0, iw, oh), new Rect(0, 0, iw, oh), null);
            return out;
        } catch (Exception e) {
            Log.w(TAG, "copie image : " + e);
            return null;
        }
    }

    /**
     * Attend une image de numéro > after (timeoutMs au plus) et maintient l'encodeur actif 3 s.
     * Renvoie {numéro, jpeg} ou null s'il n'y a encore aucune image / arrêt.
     */
    Object[] waitFrame(long after, long timeoutMs) {
        long end = SystemClock.uptimeMillis() + timeoutMs;
        synchronized (lock) {
            demandUntil = SystemClock.uptimeMillis() + 3000;
            lock.notifyAll();
            // Image encodée il y a plus de 300 ms alors que l'écran a changé depuis : on attend la suivante
            // (sinon on renverrait une image restée en réserve après la fin de la demande précédente).
            long need = after;
            if (frameNo > after && pending != null && SystemClock.uptimeMillis() - lastEncodeAt > 300) need = frameNo;
            while (running && (frameNo <= need || lastJpeg == null)) {
                long left = end - SystemClock.uptimeMillis();
                if (left <= 0) break;
                try { lock.wait(left); } catch (InterruptedException e) { return null; }
            }
            if (!running || lastJpeg == null) return null;
            return new Object[]{frameNo, lastJpeg};
        }
    }

    // ------------------------------------------------------------------ entrées (repli)

    /**
     * Injection directe sur l'écran virtuel (InputManager.injectInputEvent + setDisplayId, comme
     * scrcpy). Exige INJECT_EVENTS : refusée sur Xiaomi sans « Débogage USB (Paramètres de sécurité) ».
     */
    String touch(String t, int x, int y, int x2, int y2, int ms) {
        int id = displayId;
        if (id < 0) return "écran virtuel absent";
        try {
            if ("tap".equals(t)) {
                long now = SystemClock.uptimeMillis();
                if (!inject(motion(now, now, MotionEvent.ACTION_DOWN, x, y), id)) return "injection refusée";
                inject(motion(now, now + 60, MotionEvent.ACTION_UP, x, y), id);
                return "ok tap injecté " + x + "," + y;
            }
            if ("swipe".equals(t)) {
                int steps = Math.max(2, ms / 16);
                long down = SystemClock.uptimeMillis();
                if (!inject(motion(down, down, MotionEvent.ACTION_DOWN, x, y), id)) return "injection refusée";
                for (int i = 1; i <= steps; i++) {
                    float f = i / (float) steps;
                    Thread.sleep(Math.max(1, ms / steps));
                    inject(motion(down, SystemClock.uptimeMillis(), MotionEvent.ACTION_MOVE,
                            x + (x2 - x) * f, y + (y2 - y) * f), id);
                }
                inject(motion(down, SystemClock.uptimeMillis(), MotionEvent.ACTION_UP, x2, y2), id);
                return "ok swipe injecté";
            }
            return "commande inconnue";
        } catch (Exception e) {
            return "injection impossible : " + e;
        }
    }

    String key(int keyCode) {
        int id = displayId;
        if (id < 0) return "écran virtuel absent";
        long now = SystemClock.uptimeMillis();
        try {
            KeyEvent d = new KeyEvent(now, now, KeyEvent.ACTION_DOWN, keyCode, 0, 0, -1, 0, 0, InputDevice.SOURCE_KEYBOARD);
            KeyEvent u = new KeyEvent(now, now, KeyEvent.ACTION_UP, keyCode, 0, 0, -1, 0, 0, InputDevice.SOURCE_KEYBOARD);
            if (!inject(d, id)) return "injection refusée";
            inject(u, id);
            return "ok touche " + keyCode;
        } catch (Exception e) {
            return "injection impossible : " + e;
        }
    }

    private static MotionEvent motion(long down, long t, int action, float x, float y) {
        MotionEvent e = MotionEvent.obtain(down, t, action, x, y, 0);
        e.setSource(InputDevice.SOURCE_TOUCHSCREEN);
        return e;
    }

    private static boolean inject(InputEvent ev, int displayId) throws Exception {
        InputEvent.class.getMethod("setDisplayId", int.class).invoke(ev, displayId);
        InputManager im = (InputManager) ShellEnv.context().getSystemService(Context.INPUT_SERVICE);
        Method m = InputManager.class.getMethod("injectInputEvent", InputEvent.class, int.class);
        try {
            return (Boolean) m.invoke(im, ev, 0);
        } catch (java.lang.reflect.InvocationTargetException e) {
            if (e.getCause() instanceof SecurityException) return false;
            throw e;
        }
    }

    // ------------------------------------------------------------------ outils

    /**
     * Option de développeur « Forcer le mode bureau » (force_desktop_mode_on_external_displays) :
     * active, Android pose une barre de navigation (47 px) sur tout écran virtuel de confiance, et Waze
     * cache sa barre d'heure d'arrivée dessous ou la fait passer hors cadre (essai du 07/12). On la
     * coupe pendant le mirror (lue par Android à la création de l'écran) et on la rétablit à l'arrêt.
     * F_TRUSTED reste indispensable : sans lui, Android refuse que Waze ouvre sa propre activité
     * principale sur l'écran (« Not allow to launch com.waze/.MainActivity on display »).
     */
    private static final String DESKTOP = "force_desktop_mode_on_external_displays";
    private String desktopBefore;

    private void noDesktopDecors() {
        String v = exec("settings", "get", "global", DESKTOP);
        v = v.substring(v.indexOf(':') + 1).trim();
        if ("1".equals(v)) {
            desktopBefore = v;
            Log.i(TAG, "mode bureau forcé coupé pendant le mirror : " + exec("settings", "put", "global", DESKTOP, "0"));
        }
    }

    private void restoreDesktopDecors() {
        if (desktopBefore == null) return;
        Log.i(TAG, "mode bureau forcé rétabli : " + exec("settings", "put", "global", DESKTOP, desktopBefore));
        desktopBefore = null;
    }

    static String exec(String... cmd) {
        try {
            java.lang.Process p = new ProcessBuilder(cmd).redirectErrorStream(true).start();
            InputStream in = p.getInputStream();
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[4096];
            int n;
            while ((n = in.read(b)) > 0) o.write(b, 0, n);
            int code = p.waitFor();
            return ("code " + code + " : " + o.toString("UTF-8")).trim();
        } catch (Exception e) {
            return "échec : " + e;
        }
    }

    String status() {
        synchronized (lock) {
            return "écran virtuel " + (displayId >= 0 ? "id " + displayId + " " + w + "x" + h + " (rogné à " + cropH + ")" : "absent")
                    + ", images " + frameNo;
        }
    }
}
