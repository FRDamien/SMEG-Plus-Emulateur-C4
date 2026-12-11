package fr.smeg.mirror;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import android.util.Log;
import android.view.KeyEvent;

import rikka.shizuku.Shizuku;

/**
 * Mode « Waze 800x480 (Shizuku) » : pas de MediaProjection. Un service shell (VdService, dans un
 * processus app_process lancé par Shizuku via VdStarter, binder remis par VdProvider) crée un écran virtuel 800x480 à 160 dpi (avec la barre Retour/Accueil/Récents si « Forcer le mode bureau » est actif), y lance Waze en plein écran et
 * renvoie les images en JPEG. Ce service-ci (processus de l'appli) les sert en HTTP (port 8080)
 * et route le tactile vers l'écran virtuel.
 */
public class WazeService extends Service {
    static final String ACTION_STOP = "fr.smeg.mirror.STOP_WAZE";
    static final String COMPONENT = "com.waze/.FreeMapAppActivity";
    static final int VD_W = 800, VD_H = 480, VD_DPI = 160, CROP_H = 480;
    /** Barre forcée (réglage « force_nav », défaut NON : sous HyperOS, un écran virtuel avec décorations système vide la barre d'état du téléphone (vu le 11/12 et le 07/12)) : écran virtuel plus haut de NAV_PAD lignes, la
     *  barre de navigation y est toujours affichée en bas, et l'image envoyée n'en garde que les 480 du haut. */
    static final int NAV_PAD = 48;
    static final int RAW_H = 360;           // hauteur du widget vidéo du SMEG (fenêtre 8/62, instance 7900)
    /** Port figé 8080 (URL du patch SMEG). Par défaut (réglables dans l'appli, 07/12) : JPEG 35, image envoyée en 640 px de large
     *  (11 Ko au lieu de 18-22 Ko à 50/800 : moins à passer par le Bluetooth, agrandie par le SMEG). */
    static final int PORT = 8080, QUALITY = 35, OUT_W = 640;
    static final String TAG = "SmegMirror";

    static volatile WazeService instance;
    static volatile String lastError;

    private HttpServer server;
    private VdFrameSource source;
    private volatile VdClient client;
    private volatile int displayId = -1;
    private volatile String state = "démarrage";
    private volatile String lastInput = "aucune";
    private volatile String tetherState = "partage BT : pas encore vérifié";
    private int port;
    private PowerManager.WakeLock wakeLock;
    private Process shellProc;
    private volatile boolean attached;

    /** Appelé par VdProvider quand le service shell (VdStarter) remet son binder. */
    void onShellService(final IBinder b) {
        if (attached || source == null) return;
        attached = true;
        try {
            b.linkToDeath(new IBinder.DeathRecipient() {
                public void binderDied() {
                    client = null;
                    displayId = -1;
                    state = "service shell arrêté (Shizuku arrêté ?)";
                }
            }, 0);
        } catch (Exception ignored) {}
        new Thread(new Runnable() { public void run() { startVd(new VdClient(b)); } }, "vd-start").start();
    }

    /**
     * Lance « app_process ... VdStarter » avec l'uid shell par Shizuku. Shizuku.newProcess est privé
     * dans l'API 13 (au profit de UserService, qui plante ici) : appel par réflexion.
     */
    private void launchShellViaShizuku() throws Exception {
        String apk = getApplicationInfo().sourceDir;
        String cmd = "CLASSPATH='" + apk + "' exec app_process / " + VdStarter.class.getName();
        java.lang.reflect.Method m = Shizuku.class.getDeclaredMethod("newProcess", String[].class, String[].class, String.class);
        m.setAccessible(true);
        shellProc = (Process) m.invoke(null, new String[]{"sh", "-c", cmd}, null, null);
    }

    static boolean shizukuReady() {
        try {
            return Shizuku.pingBinder() && Shizuku.getVersion() >= 10
                    && Shizuku.checkSelfPermission() == PackageManager.PERMISSION_GRANTED;
        } catch (Throwable t) { return false; }
    }

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && ACTION_STOP.equals(intent.getAction())) { stopSelf(); return START_NOT_STICKY; }
        SharedPreferences sp = getSharedPreferences(MainActivity.PREFS, MODE_PRIVATE);
        port = PORT;
        startForegroundCompat();
        if (source != null) return START_NOT_STICKY;      // déjà en marche
        lastError = null;
        java.io.File dir = getExternalFilesDir(null);
        if (dir != null) Journal.init(new java.io.File(dir, "journal.txt"));
        Journal.log("=== démarrage du mode Waze");

        source = new VdFrameSource(sp.getInt("fps", 10), sp.getBoolean("jpeg_page", false),
                sp.getBoolean("show_fps", false), new VdFrameSource.InputHandler() {
            public String input(String t, int x, int y, int x2, int y2, int ms) { return doInput(t, x, y, x2, y2, ms); }
        });
        try {
            server = new HttpServer(source, port);
        } catch (Exception e) {
            fail("Port " + port + " indisponible : " + e.getMessage());
            return START_NOT_STICKY;
        }
        server.start();
        PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
        wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "SmegMirror:waze");
        wakeLock.acquire(12 * 3600 * 1000L);

        instance = this;
        if (shizukuReady()) {
            try {
                state = "lancement du service shell par Shizuku";
                launchShellViaShizuku();
            } catch (Throwable t) {
                fail("Shizuku : " + (t.getCause() != null ? t.getCause() : t));
                return START_NOT_STICKY;
            }
        } else {
            // Sans Shizuku : on attend un service shell lancé à la main par adb (essais), 60 s.
            state = "en attente du service shell (Shizuku non prêt ; adb : app_process ... VdStarter)";
        }
        new android.os.Handler(getMainLooper()).postDelayed(new Runnable() {
            public void run() { if (instance == WazeService.this && !attached) fail("le service shell n'a pas répondu"); }
        }, 60000);
        return START_NOT_STICKY;
    }

    private void startVd(VdClient c) {
        try {
            SharedPreferences sp = getSharedPreferences(MainActivity.PREFS, MODE_PRIVATE);
            int q = sp.getInt("quality", QUALITY), ow = sp.getInt("out_w", OUT_W);
            int fps = getSharedPreferences(MainActivity.PREFS, MODE_PRIVATE).getInt("fps", 10);
            boolean forceNav = sp.getBoolean("force_nav", false);
            // Format 1 = RAW (voie GPU) : image 800x360 brute (taille du widget vidéo du SMEG, message 0x27),
            // écran virtuel de 360 lignes (Waze s'y met en page, pas de déformation), ni réduction ni JPEG.
            boolean rawFmt = sp.getInt("format", 0) == 1;
            int crop = rawFmt ? RAW_H : CROP_H;
            if (rawFmt) { q = 0; ow = VD_W; }
            int vh = (rawFmt ? RAW_H : VD_H) + (forceNav ? NAV_PAD : 0);
            Object[] r = c.start(VD_W, vh, VD_DPI, crop, q, fps, COMPONENT, ow, forceNav);
            displayId = (Integer) r[0];
            client = c;
            source.setClient(c);
            state = "écran virtuel " + displayId + " (" + VD_W + "x" + vh + (forceNav ? ", barre forcée hors image" : "")
                    + "), image envoyée " + ow + " px de large, " + (rawFmt ? "RAW RGB565 800x" + RAW_H + " (/frame.raw)" : "JPEG " + q)
                    + ", Waze : " + r[1];
            Log.i(WazeService.TAG, state);
            Journal.log(state);
            startTetherWatch(c);
        } catch (Exception e) {
            fail("création de l'écran virtuel : " + e.getMessage());
        }
    }

    /**
     * Gardien du partage de connexion Bluetooth : toutes les 15 s, le service shell vérifie qu'il est
     * actif et le rallume sinon (Android le désactive quand le Bluetooth est coupé puis rallumé ; le SMEG
     * affiche alors « Echec de la connexion » puis « HTTP ERROR 0 »). Le journal ne garde que les changements.
     */
    private void startTetherWatch(final VdClient c) {
        Thread t = new Thread(new Runnable() { public void run() {
            String last = null;
            while (instance == WazeService.this && client == c) {
                String r = c.tether();
                tetherState = r;
                if (!r.equals(last) || r.contains("rallumé")) { Journal.log(r); Log.i(TAG, r); }
                last = r;
                try { Thread.sleep(15000); } catch (InterruptedException e) { return; }
            }
        }}, "bt-tether");
        t.setDaemon(true);
        t.start();
    }

    private void fail(String msg) {
        lastError = msg;
        state = "erreur";
        Log.e(WazeService.TAG, msg);
        Journal.log("ERREUR " + msg);
        stopSelf();
    }

    /**
     * Tactile : coordonnées de l'image 800x480 = coordonnées de l'écran virtuel (pas de bandes).
     * 1) service d'accessibilité avec setDisplayId (Android 11+) ; 2) repli : injection par le
     * service shell (refusée sur Xiaomi sans « Débogage USB (Paramètres de sécurité) »).
     */
    String doInput(String t, int x, int y, int x2, int y2, int ms) {
        VdClient c = client;
        int id = displayId;
        String r;
        if (c == null || id < 0) {
            r = "ignoré : écran virtuel pas prêt";
        } else if ("tap".equals(t) || "swipe".equals(t)) {
            int cx = clamp(x, VD_W), cy = clamp(y, CROP_H), cx2 = clamp(x2, VD_W), cy2 = clamp(y2, CROP_H);
            TouchService ts = TouchService.instance;
            boolean ok = false;
            if (ts != null && Build.VERSION.SDK_INT >= 30) {
                ok = "tap".equals(t) ? ts.tapOn(id, cx, cy)
                        : ts.swipeOn(id, cx, cy, cx2, cy2, Math.max(50, Math.min(3000, ms)));
            }
            r = ok ? "ok accessibilité écran " + id + " " + t + " " + cx + "," + cy
                    : "accessibilité indisponible ; injection shell : "
                      + c.touch(t, cx, cy, cx2, cy2, Math.max(50, Math.min(3000, ms)));
        } else if ("back".equals(t)) {
            r = "Retour (injection shell) : " + c.key(KeyEvent.KEYCODE_BACK);
        } else {
            r = "commande inconnue";
        }
        lastInput = t + " (" + x + "," + y + ") : " + r;
        Log.i(WazeService.TAG, "input waze " + lastInput);
        Journal.log("tactile " + lastInput);
        return r;
    }

    private static int clamp(int v, int max) { return Math.max(0, Math.min(max - 1, v)); }

    String status() {
        VdFrameSource s = source;
        HttpServer h = server;
        return "Mode Waze 800x480 : " + state + "\n" + tetherState + "\n" + (h != null ? h.stats() + "\n" : "") + (s != null ? s.status() : "")
                + "\nDernière commande tactile : " + lastInput;
    }

    int port() { return port; }

    @Override
    public void onDestroy() {
        Journal.log("=== arrêt du mode Waze");
        instance = null;
        if (source != null) source.close();
        if (server != null) server.close();
        final VdClient c = client;
        client = null;
        if (c != null) {
            // Libère l'écran virtuel : Waze revient sur l'écran du téléphone.
            Thread t = new Thread(new Runnable() { public void run() { c.stop(); } });
            t.start();
            try { t.join(2000); } catch (InterruptedException ignored) {}
        }
        if (c != null) {
            // Fin du processus shell (transaction « destroy »), puis du processus Shizuku s'il reste.
            try {
                android.os.Parcel d = android.os.Parcel.obtain();
                c.binder.transact(VdService.T_DESTROY, d, null, IBinder.FLAG_ONEWAY);
                d.recycle();
            } catch (Exception ignored) {}
        }
        if (shellProc != null) { try { shellProc.destroy(); } catch (Throwable ignored) {} }
        if (wakeLock != null && wakeLock.isHeld()) wakeLock.release();
        if (Build.VERSION.SDK_INT >= 24) stopForeground(STOP_FOREGROUND_REMOVE);
        super.onDestroy();
    }

    private void startForegroundCompat() {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(new NotificationChannel("waze", "Waze sur l'autoradio",
                    NotificationManager.IMPORTANCE_LOW));
            b = new Notification.Builder(this, "waze");
        } else {
            b = new Notification.Builder(this);
        }
        int imm = Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0;
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class), imm);
        PendingIntent stop = PendingIntent.getService(this, 2,
                new Intent(this, WazeService.class).setAction(ACTION_STOP), imm);
        b.setSmallIcon(android.R.drawable.ic_menu_view)
                .setContentTitle("SmegMirror — Waze 800x480")
                .setContentText("Waze sur un écran virtuel, servi en HTTP sur le port " + port)
                .setContentIntent(open)
                .setOngoing(true)
                .addAction(android.R.drawable.ic_menu_close_clear_cancel, "Arrêter", stop);
        Notification n = b.build();
        if (Build.VERSION.SDK_INT >= 34)
            startForeground(2, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        else
            startForeground(2, n);
    }
}
