package fr.smeg.mirror;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.Point;
import android.graphics.Rect;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.Image;
import android.media.ImageReader;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.SystemClock;
import android.util.Log;
import android.view.Display;

import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;

/**
 * Service au premier plan : MediaProjection -> VirtualDisplay -> ImageReader (RGBA) -> JPEG.
 * La capture se fait à une taille qui tient dans 800x480 (ratio conservé), puis est centrée sur une
 * image noire de 800x480 exactement (écran du SMEG). La réduction est faite par le compositeur :
 * c'est le téléphone qui réduit l'image, pas le CPU ; le centrage est une simple copie.
 * La compression JPEG n'a lieu que si un client regarde, au plus « fps » fois par seconde.
 * Héberge aussi le serveur HTTP (HttpServer).
 */
public class MirrorService extends Service implements FrameSource {
    static final String TAG = "SmegMirror";
    static final String ACTION_STOP = "fr.smeg.mirror.STOP";
    static final int MAX_W = Coords.IMG_W, MAX_H = Coords.IMG_H;

    /** Service en cours (null si arrêté) : lu par l'activité pour l'affichage d'état. */
    static volatile MirrorService instance;
    /** Dernière erreur à afficher dans l'activité. */
    static volatile String lastError;

    public static void start(Context ctx, int code, Intent data) {
        Intent i = new Intent(ctx, MirrorService.class);
        i.putExtra("code", code);
        i.putExtra("data", data);
        if (Build.VERSION.SDK_INT >= 26) ctx.startForegroundService(i);
        else ctx.startService(i);
    }

    // --- réglages (lus au démarrage) ---
    int port, quality, fps;
    boolean pageJpeg, showButtons;

    // --- capture ---
    private HandlerThread captureThread;
    private Handler h;
    private MediaProjection projection;
    private VirtualDisplay display;
    private ImageReader reader;      // protégé par lock pour le remplacement
    private int dpi;
    volatile int capW, capH;

    // --- état partagé capture / encodeur / clients HTTP (tout protégé par lock) ---
    final Object lock = new Object();
    private Image pending;           // image la plus récente pas encore encodée
    private byte[] lastJpeg;
    private long frameNo;
    private int clients;             // flux MJPEG ouverts
    private long demandUntil;        // demandes /snapshot.jpg récentes (uptime ms)
    private boolean running;

    private Thread encoder;
    private HttpServer server;

    // --- tampons de l'encodeur (thread encodeur seulement) ---
    private Bitmap raw, crop;
    private ByteBuffer padded;
    private final ByteArrayOutputStream jpegOut = new ByteArrayOutputStream(64 * 1024);

    @Override
    public IBinder onBind(Intent intent) { return null; }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        // Bouton « Arrêter » de la notification : traité avant startForeground (Android 14 refuse
        // un startForeground de type mediaProjection sans autorisation de capture valide).
        if (intent != null && ACTION_STOP.equals(intent.getAction())) {
            stopSelf();
            return START_NOT_STICKY;
        }
        if (projection == null) {
            SharedPreferences sp = getSharedPreferences(MainActivity.PREFS, MODE_PRIVATE);
            port = sp.getInt("port", 8080);
            quality = sp.getInt("quality", 60);
            fps = sp.getInt("fps", 10);
            pageJpeg = sp.getBoolean("jpeg_page", false);
            showButtons = sp.getBoolean("show_buttons", false);
        }
        startForegroundCompat();
        if (projection != null) return START_NOT_STICKY;   // déjà en marche
        Intent data = intent == null ? null : (Intent) intent.getParcelableExtra("data");
        int code = intent == null ? 0 : intent.getIntExtra("code", 0);
        if (data == null) { stopSelf(); return START_NOT_STICKY; }
        lastError = null;

        try {
            server = new HttpServer(this, port);
        } catch (Exception e) {
            lastError = "Port " + port + " indisponible : " + e.getMessage();
            Log.e(TAG, lastError, e);
            stopSelf();
            return START_NOT_STICKY;
        }

        captureThread = new HandlerThread("capture");
        captureThread.start();
        h = new Handler(captureThread.getLooper());

        MediaProjectionManager mpm = (MediaProjectionManager) getSystemService(MEDIA_PROJECTION_SERVICE);
        try {
            projection = mpm.getMediaProjection(code, data);
        } catch (Exception e) {
            lastError = "MediaProjection refusée : " + e.getMessage();
            Log.e(TAG, lastError, e);
        }
        if (projection == null) {
            if (lastError == null) lastError = "MediaProjection indisponible";
            stopSelf();
            return START_NOT_STICKY;
        }
        // Android 14+ : le callback doit être enregistré AVANT createVirtualDisplay.
        projection.registerCallback(new MediaProjection.Callback() {
            @Override public void onStop() { stopSelf(); }
        }, h);

        dpi = getResources().getDisplayMetrics().densityDpi;
        computeSize();
        synchronized (lock) {
            running = true;
            reader = newReader();
        }
        display = projection.createVirtualDisplay("SmegMirror", capW, capH, dpi,
                DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, reader.getSurface(), null, h);
        ((DisplayManager) getSystemService(DISPLAY_SERVICE)).registerDisplayListener(displayListener, h);

        encoder = new Thread(new Runnable() { public void run() { encodeLoop(); } }, "jpeg");
        encoder.start();
        server.start();
        instance = this;
        Log.i(TAG, "démarré : capture " + capW + "x" + capH + ", port " + port);
        return START_NOT_STICKY;
    }

    @Override
    public void onDestroy() {
        instance = null;
        synchronized (lock) {
            running = false;
            if (pending != null) { pending.close(); pending = null; }
            lock.notifyAll();
        }
        if (server != null) server.close();
        try { ((DisplayManager) getSystemService(DISPLAY_SERVICE)).unregisterDisplayListener(displayListener); }
        catch (Exception ignored) {}
        if (display != null) display.release();
        if (projection != null) projection.stop();
        synchronized (lock) {
            if (reader != null) { reader.close(); reader = null; }
        }
        if (captureThread != null) captureThread.quitSafely();
        if (Build.VERSION.SDK_INT >= 24) stopForeground(STOP_FOREGROUND_REMOVE);
        else stopForeground(true);
        super.onDestroy();
    }

    // ------------------------------------------------------------------ capture

    /** Taille de capture : écran réel réduit pour tenir dans MAX_W x MAX_H, ratio conservé. */
    private void computeSize() {
        Display d = ((DisplayManager) getSystemService(DISPLAY_SERVICE)).getDisplay(Display.DEFAULT_DISPLAY);
        Point p = new Point();
        d.getRealSize(p);
        int[] c = Coords.captureSize(p.x, p.y);   // même calcul que pour le tactile
        capW = c[0];
        capH = c[1];
    }

    private ImageReader newReader() {
        ImageReader r = ImageReader.newInstance(capW, capH, PixelFormat.RGBA_8888, 3);
        r.setOnImageAvailableListener(new ImageReader.OnImageAvailableListener() {
            @Override public void onImageAvailable(ImageReader rd) { onImage(rd); }
        }, h);
        return r;
    }

    /** Thread capture : on garde seulement l'image la plus récente (aucune copie, aucun calcul). */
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

    /** Rotation : on redimensionne l'écran virtuel au lieu de le recréer (jeton à usage unique sur Android 14+). */
    private final DisplayManager.DisplayListener displayListener = new DisplayManager.DisplayListener() {
        @Override public void onDisplayAdded(int id) {}
        @Override public void onDisplayRemoved(int id) {}
        @Override public void onDisplayChanged(int id) {
            if (id != Display.DEFAULT_DISPLAY || display == null) return;
            int ow = capW, oh = capH;
            computeSize();
            if (ow == capW && oh == capH) return;
            ImageReader old;
            synchronized (lock) {
                if (!running) return;
                if (pending != null) { pending.close(); pending = null; }
                old = reader;
                reader = newReader();
            }
            display.resize(capW, capH, dpi);
            display.setSurface(reader.getSurface());
            if (old != null) old.close();
            Log.i(TAG, "rotation : capture " + capW + "x" + capH);
        }
    };

    // ------------------------------------------------------------------ encodeur

    private boolean active() {
        return clients > 0 || SystemClock.uptimeMillis() < demandUntil;
    }

    private void encodeLoop() {
        while (true) {
            Bitmap toEncode;
            synchronized (lock) {
                while (running && !(active() && pending != null)) {
                    try { lock.wait(500); } catch (InterruptedException e) { return; }
                }
                if (!running) return;
                toEncode = copyPending();     // copie rapide sous verrou, puis on libère l'image
                pending.close();
                pending = null;
            }
            long t0 = SystemClock.uptimeMillis();
            if (toEncode != null) {
                jpegOut.reset();
                toEncode.compress(Bitmap.CompressFormat.JPEG, quality, jpegOut);
                byte[] jpg = jpegOut.toByteArray();
                synchronized (lock) {
                    lastJpeg = jpg;
                    frameNo++;
                    lock.notifyAll();
                }
            }
            long wait = 1000L / Math.max(1, fps) - (SystemClock.uptimeMillis() - t0);
            if (wait > 0) {
                try { Thread.sleep(wait); } catch (InterruptedException e) { return; }
            }
        }
    }

    /** Copie l'Image RGBA dans un Bitmap réutilisé (gère le « row stride » plus large que l'image). */
    private Bitmap copyPending() {
        try {
            Image img = pending;
            int w = img.getWidth(), hh = img.getHeight();
            Image.Plane pl = img.getPlanes()[0];
            int bw = pl.getRowStride() / pl.getPixelStride();
            ByteBuffer buf = pl.getBuffer();
            buf.rewind();
            if (raw == null || raw.getWidth() != bw || raw.getHeight() != hh)
                raw = Bitmap.createBitmap(bw, hh, Bitmap.Config.ARGB_8888);
            int need = pl.getRowStride() * hh;
            if (buf.remaining() < need) {             // dernière ligne non complétée : on complète
                if (padded == null || padded.capacity() < need) padded = ByteBuffer.allocateDirect(need);
                padded.clear();
                padded.put(buf);
                padded.rewind();
                raw.copyPixelsFromBuffer(padded);
            } else {
                raw.copyPixelsFromBuffer(buf);
            }
            // Sortie TOUJOURS en 800x480 (résolution de l'écran du SMEG) : la capture (déjà réduite,
            // ratio conservé) est centrée sur un fond noir, sans nouvelle mise à l'échelle.
            if (crop == null) crop = Bitmap.createBitmap(MAX_W, MAX_H, Bitmap.Config.ARGB_8888);
            Canvas c = new Canvas(crop);
            c.drawColor(Color.BLACK);
            int ox = (MAX_W - w) / 2, oy = (MAX_H - hh) / 2;
            c.drawBitmap(raw, new Rect(0, 0, w, hh), new Rect(ox, oy, ox + w, oy + hh), null);
            return crop;
        } catch (Exception e) {                       // image d'un ImageReader fermé (rotation)
            Log.w(TAG, "copie image : " + e);
            return null;
        }
    }

    // ------------------------------------------------------------------ API pour HttpServer

    public boolean pageJpeg() { return pageJpeg; }
    public boolean showButtons() { return showButtons; }
    public int fps() { return fps; }

    public void clientEnter() { synchronized (lock) { clients++; lock.notifyAll(); } }
    public void clientLeave() { synchronized (lock) { clients--; } }

    /** Signale une demande /snapshot.jpg : l'encodeur reste actif 3 s. */
    public void snapshotDemand() {
        synchronized (lock) {
            demandUntil = SystemClock.uptimeMillis() + 3000;
            lock.notifyAll();
        }
    }

    /** true s'il y a une image plus récente que la dernière encodée (encodage imminent). */
    public boolean hasPending() { synchronized (lock) { return pending != null; } }

    public long currentFrameNo() { synchronized (lock) { return frameNo; } }

    /**
     * Attend une image de numéro > after (au plus timeoutMs). Renvoie la dernière image connue
     * (éventuellement la même) à l'expiration, ou null si le service s'arrête / aucune image.
     */
    public Frame waitFrame(long after, long timeoutMs) {
        long end = SystemClock.uptimeMillis() + timeoutMs;
        synchronized (lock) {
            while (running && (frameNo <= after || lastJpeg == null)) {
                long left = end - SystemClock.uptimeMillis();
                if (left <= 0) break;
                try { lock.wait(left); } catch (InterruptedException e) { return null; }
            }
            if (!running || lastJpeg == null) return null;
            return new Frame(frameNo, lastJpeg);
        }
    }

    boolean isRunning() { synchronized (lock) { return running; } }

    // ------------------------------------------------------------------ tactile (/input)

    private volatile String lastInput = "aucune";
    private volatile int inputCount;

    /**
     * Commande tactile venant de la page (coordonnées dans l'image 800x480). Convertie en
     * coordonnées écran avec la taille réelle et la rotation AU MOMENT du geste, puis transmise à
     * TouchService (service d'accessibilité activé par l'utilisateur). Renvoie un court compte rendu.
     */
    @Override
    public String input(String t, int x, int y, int x2, int y2, int ms) {
        String r;
        TouchService ts = TouchService.instance;
        if (ts == null) {
            r = "ignoré : contrôle tactile inactif (service d'accessibilité non activé)";
        } else if ("back".equals(t) || "home".equals(t) || "recents".equals(t)) {
            r = ts.global(t) ? "ok" : "refusé par le système";
        } else if ("tap".equals(t) || "swipe".equals(t)) {
            Display d = ((DisplayManager) getSystemService(DISPLAY_SERVICE)).getDisplay(Display.DEFAULT_DISPLAY);
            Point p = new Point();
            d.getRealSize(p);
            float[] a = Coords.toScreen(x, y, p.x, p.y, false);
            if (a == null) {
                r = "ignoré : bande noire";
            } else if ("tap".equals(t)) {
                r = ts.tap(a[0], a[1]) ? "ok tap " + Math.round(a[0]) + "," + Math.round(a[1]) : "refusé";
            } else {
                float[] b = Coords.toScreen(x2, y2, p.x, p.y, true);
                int dur = Math.max(50, Math.min(3000, ms));
                r = ts.swipe(a[0], a[1], b[0], b[1], dur)
                        ? "ok swipe " + Math.round(a[0]) + "," + Math.round(a[1]) + " -> "
                          + Math.round(b[0]) + "," + Math.round(b[1]) + " " + dur + " ms"
                        : "refusé";
            }
        } else {
            r = "commande inconnue";
        }
        inputCount++;
        lastInput = t + " (" + x + "," + y + ") : " + r;
        Log.i(TAG, "input " + lastInput);
        return r;
    }

    /** Texte d'état pour l'activité. */
    String status() {
        synchronized (lock) {
            return "Capture " + capW + "x" + capH + " -> image " + MAX_W + "x" + MAX_H + " (SMEG), JPEG q" + quality + ", " + fps + " i/s max\n"
                    + "Flux MJPEG ouverts : " + clients + "  —  images encodées : " + frameNo
                    + (lastJpeg != null ? "  —  dernière : " + (lastJpeg.length / 1024) + " Ko" : "")
                    + "\nCommandes tactiles reçues : " + inputCount + "  —  dernière : " + lastInput;
        }
    }

    // ------------------------------------------------------------------ notification

    private void startForegroundCompat() {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(new NotificationChannel("mirror", "Partage d'écran",
                    NotificationManager.IMPORTANCE_LOW));
            b = new Notification.Builder(this, "mirror");
        } else {
            b = new Notification.Builder(this);
        }
        int imm = Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0;
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class), imm);
        PendingIntent stop = PendingIntent.getService(this, 1,
                new Intent(this, MirrorService.class).setAction(ACTION_STOP), imm);
        b.setSmallIcon(android.R.drawable.ic_menu_view)
                .setContentTitle("SmegMirror")
                .setContentText("Écran partagé en HTTP sur le port " + port)
                .setContentIntent(open)
                .setOngoing(true)
                .addAction(android.R.drawable.ic_menu_close_clear_cancel, "Arrêter", stop);
        Notification n = b.build();
        if (Build.VERSION.SDK_INT >= 29)
            startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
        else
            startForeground(1, n);
    }
}
