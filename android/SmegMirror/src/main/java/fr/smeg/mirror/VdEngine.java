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
 *   --new-display=800x480/160
 * Avec « Forcer le mode bureau » (option de développeur), HyperOS pose une barre de navigation de
 * 47 px (Retour/Accueil/Récents) en bas de l'écran virtuel : on la laisse visible et utilisable au
 * tactile, sans rognage (Waze en navigation la masque et garde sa barre d'heure d'arrivée dans le
 * cadre). Le 07/12 matin, ce réglage était coupé pendant le mirror, et la barre d'état du téléphone
 * (heure, notifications) disparaissait (essai du 07/12 midi). On n'y touche plus.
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
    /** VIRTUAL_DISPLAY_FLAG_SHOULD_SHOW_SYSTEM_DECORATIONS (masqué dans le SDK) : barre de navigation propre à l'écran virtuel. */
    private static final int F_SYSTEM_DECORATIONS = 1 << 9;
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
    private int w, h, cropH, quality = 60, fps = 10, outW = 800;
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
    /** outW : largeur de l'image JPEG envoyée (réduite à l'échelle si < w ; le SMEG l'agrandit). */
    int start(int w, int h, int dpi, int cropH, int quality, int fps, String component, int outW) throws Exception {
        return start(w, h, dpi, cropH, quality, fps, component, outW, false);
    }

    /**
     * forceNav : barre Retour/Accueil/Récents forcée visible (réglage système nav_bar_force_visible,
     * Android 13+, DisplayPolicy.mForceShowNavigationBarEnabled) pendant le mirror, puis remise à sa
     * valeur d'origine à l'arrêt. Waze ne peut plus la masquer : elle reste toujours dans les lignes
     * sous cropH (écran virtuel plus haut que l'image envoyée) et n'apparaît jamais dans le JPEG.
     */
    int start(int w, int h, int dpi, int cropH, int quality, int fps, String component, int outW,
              boolean forceNav) throws Exception {
        synchronized (lock) {
            if (running) return displayId;
            this.w = w; this.h = h; this.cropH = Math.min(cropH, h);
            this.quality = quality; this.fps = Math.max(1, fps);
            this.outW = outW <= 0 || outW > w ? w : outW;
            running = true;
        }
        if (forceNav) forceNavBar();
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
            // Barre forcée : l'écran virtuel reçoit sa barre Retour/Accueil/Récents même sans « Forcer le
            // mode bureau » (sinon il n'en a pas et Waze occupe toute la hauteur, rognée en bas).
            if (forceNav) flags |= F_SYSTEM_DECORATIONS;
        }
        // Banc d'essai (VdMain) : SMEG_VD_DROP=<masque hexa> retire des drapeaux (essais barre de navigation).
        String drop = System.getenv("SMEG_VD_DROP");
        if (drop != null && drop.length() > 0) flags &= ~Integer.parseInt(drop, 16);
        Log.i(TAG, "drapeaux écran virtuel = 0x" + Integer.toHexString(flags));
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
        imeLocal(displayId);

        encoder = new Thread(new Runnable() { public void run() { encodeLoop(); } }, "vd-jpeg");
        encoder.start();

        if (component != null && component.length() > 0) {
            // Waze déjà ouvert sur le téléphone : « am start --display » ramène sa tâche existante sur l'écran
            // du TÉLÉPHONE au lieu de l'écran virtuel (signalé le 18/12 : « l'écran apparaît sur mon téléphone et
            // non sur le mirror »). On le ferme d'abord pour qu'il démarre sur l'écran virtuel.
            if (component.indexOf('/') > 0)
                Log.i(TAG, "fermeture avant lancement : " + exec("am", "force-stop", component.substring(0, component.indexOf('/'))));
            // --windowingMode 1 = FULLSCREEN (sinon HyperOS met l'appli en fenêtre flottante).
            launchResult = exec("am", "start", "--display", String.valueOf(displayId),
                    "--windowingMode", "1", "-n", component);
            Log.i(TAG, "lancement : " + launchResult);
            launched = component;
        }
        return displayId;
    }

    /**
     * Clavier sur l'écran virtuel (18/12 : « le clavier n'apparaît pas » : Android l'ouvrait sur l'écran du
     * téléphone). IWindowManager.setDisplayImePolicy(id, DISPLAY_IME_POLICY_LOCAL = 0), comme scrcpy
     * --display-ime-policy=local ; propre à cet écran, rien à remettre à l'arrêt (écran supprimé).
     */
    private static void imeLocal(int id) {
        try {
            Object b = Class.forName("android.os.ServiceManager").getMethod("getService", String.class).invoke(null, "window");
            Object wm = Class.forName("android.view.IWindowManager$Stub").getMethod("asInterface", android.os.IBinder.class).invoke(null, b);
            if (Build.VERSION.SDK_INT >= 31) {
                wm.getClass().getMethod("setDisplayImePolicy", int.class, int.class).invoke(wm, id, 0);
            } else {
                wm.getClass().getMethod("setShouldShowIme", int.class, boolean.class).invoke(wm, id, true);
            }
            Log.i(TAG, "clavier : affiché sur l'écran virtuel " + id);
        } catch (Throwable e) {
            Log.e(TAG, "clavier sur l'écran virtuel", e);
        }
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
        restoreNavBar();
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
                byte[] jpg;
                if (quality <= 0) jpg = rgb565be(bmp);          // mode RAW (voie GPU du SMEG)
                else {
                    jpegOut.reset();
                    bmp.compress(Bitmap.CompressFormat.JPEG, quality, jpegOut);
                    jpg = jpegOut.toByteArray();
                }
                synchronized (lock) { lastJpeg = jpg; frameNo++; lastEncodeAt = SystemClock.uptimeMillis(); lock.notifyAll(); }
            }
            long wait = 1000L / fps - (SystemClock.uptimeMillis() - t0);
            if (wait > 0) try { Thread.sleep(wait); } catch (InterruptedException e) { return; }
        }
    }

    /**
     * Mode RAW (quality <= 0) : image brute RGB565 GROS-boutiste, le format « .raw » que le chargeur natif du
     * SMEG (C_GUI_ImagesLoader, QImage format 7 du PowerPC) affiche sans décodage (validé en voiture le 11/12).
     * Android range le RGB565 en petit-boutiste : chaque paire d'octets est inversée.
     */
    private Bitmap b565;
    private ByteBuffer buf565;
    private byte[] rgb565be(Bitmap src) {
        int bw = src.getWidth(), bh = src.getHeight();
        if (b565 == null || b565.getWidth() != bw || b565.getHeight() != bh)
            b565 = Bitmap.createBitmap(bw, bh, Bitmap.Config.RGB_565);
        new Canvas(b565).drawBitmap(src, 0, 0, null);
        int n = bw * bh * 2;
        if (buf565 == null || buf565.capacity() != n) buf565 = ByteBuffer.allocate(n);
        buf565.clear();
        b565.copyPixelsToBuffer(buf565);
        byte[] a = buf565.array(), o = new byte[n];
        for (int i = 0; i < n; i += 2) { o[i] = a[i + 1]; o[i + 1] = a[i]; }
        return o;
    }

    /** RGBA -> Bitmap, puis garde les cropH lignes du haut (retire la barre de navigation HyperOS). */
    private static final android.graphics.Paint FILTER = new android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG);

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
            // Réduction facultative (outW < largeur) : moins d'octets sur le Bluetooth et moins de
            // pixels à décoder pour le SMEG, qui agrandit l'image à la taille de son écran.
            int ow = Math.min(outW, iw), ooh = Math.round(oh * (float) ow / iw);
            if (out == null || out.getWidth() != ow || out.getHeight() != ooh)
                out = Bitmap.createBitmap(ow, ooh, Bitmap.Config.ARGB_8888);
            new Canvas(out).drawBitmap(raw, new Rect(0, 0, iw, oh), new Rect(0, 0, ow, ooh),
                    ow == iw ? null : FILTER);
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

    // ------------------------------------------------------------------ barre de navigation

    private static final String NAV_KEY = "nav_bar_force_visible";
    /** Valeur d'origine du réglage (« null » = absent), ou null si on n'y a pas touché. */
    private volatile String navOld;
    private volatile String navState = "barre : non forcée";

    /** Valeur d'origine notée sur disque : si le processus shell est tué (Shizuku arrêté) pendant le
     *  mirror, le démarrage suivant la retrouve et la remettra à l'arrêt. */
    private static final java.io.File NAV_SAVE = new java.io.File("/data/local/tmp/smegmirror_nav_old");

    private void forceNavBar() {
        String old = out(exec("settings", "get", "secure", NAV_KEY));
        if ("1".equals(old)) {
            String saved = readSaved();
            if (saved != null) { navOld = saved; navState = "barre : forcée (hors image)"; }
            else navState = "barre : déjà forcée";
            return;
        }
        writeSaved(old);
        String r = exec("settings", "put", "secure", NAV_KEY, "1");
        if (r.startsWith("code 0")) { navOld = old; navState = "barre : forcée (hors image)"; }
        else navState = "barre : forçage refusé (" + r + ")";
        Log.i(TAG, navState + ", valeur d'origine " + old);
    }

    private void restoreNavBar() {
        String old = navOld;
        if (old == null) return;
        navOld = null;
        String r = old.length() == 0 || "null".equals(old)
                ? exec("settings", "delete", "secure", NAV_KEY)
                : exec("settings", "put", "secure", NAV_KEY, old);
        NAV_SAVE.delete();
        navState = "barre : remise (" + old + ")";
        Log.i(TAG, "barre de navigation remise à " + old + " : " + r);
    }

    private static String readSaved() {
        try {
            if (!NAV_SAVE.exists()) return null;
            byte[] b = new byte[64];
            java.io.FileInputStream in = new java.io.FileInputStream(NAV_SAVE);
            int n = in.read(b);
            in.close();
            return n > 0 ? new String(b, 0, n, "UTF-8").trim() : null;
        } catch (Exception e) { return null; }
    }

    private static void writeSaved(String v) {
        try {
            java.io.FileOutputStream o = new java.io.FileOutputStream(NAV_SAVE);
            o.write(v.getBytes("UTF-8"));
            o.close();
        } catch (Exception e) { Log.w(TAG, "sauvegarde barre : " + e); }
    }

    /** Sortie d'exec() sans le préfixe « code N : ». */
    private static String out(String r) {
        int i = r.indexOf(" : ");
        return i >= 0 ? r.substring(i + 3).trim() : r.trim();
    }

    // ------------------------------------------------------------------ outils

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
                    + ", images " + frameNo + ", " + navState;
        }
    }
}
