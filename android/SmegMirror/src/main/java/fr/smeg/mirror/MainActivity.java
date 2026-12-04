package fr.smeg.mirror;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Typeface;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Bundle;
import android.net.Uri;
import android.provider.Settings;
import android.os.Handler;
import android.text.InputType;
import android.view.View;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.ScrollView;
import android.widget.TextView;

import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.util.Collections;

/** Unique écran : réglages, Démarrer / Arrêter, état, adresses IP de toutes les interfaces. */
public class MainActivity extends Activity {
    static final String PREFS = "smegmirror";
    private static final int REQ_CAPTURE = 1;

    private SharedPreferences sp;
    private EditText port, quality, fps;
    private CheckBox jpegPage, showButtons;
    private TextView status, ips, touch, shizuku;
    private RadioButton modeWaze;
    private static final int REQ_SHIZUKU = 7;
    private final Handler ui = new Handler();
    private final Runnable refresher = new Runnable() {
        public void run() { refresh(); ui.postDelayed(this, 2000); }
    };

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        int pad = dp(16);

        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setPadding(pad, dp(40), pad, pad);

        TextView title = new TextView(this);
        title.setText("SmegMirror — écran du téléphone en HTTP (MJPEG)");
        title.setTextSize(18);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        col.addView(title);

        // Mode : écran du téléphone (MediaProjection) ou Waze seul sur un écran virtuel 800x480 (Shizuku).
        RadioGroup modes = new RadioGroup(this);
        RadioButton modePhone = new RadioButton(this);
        modePhone.setText("Écran du téléphone (MediaProjection)");
        modePhone.setId(View.generateViewId());
        modeWaze = new RadioButton(this);
        modeWaze.setText("Waze 800x480 (Shizuku, écran virtuel)");
        modeWaze.setId(View.generateViewId());
        modes.addView(modePhone);
        modes.addView(modeWaze);
        (sp.getBoolean("mode_waze", false) ? modeWaze : modePhone).setChecked(true);
        col.addView(modes);
        shizuku = new TextView(this);
        col.addView(shizuku);
        Button perm = new Button(this);
        perm.setText("Autoriser SmegMirror dans Shizuku");
        perm.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { askShizuku(); }
        });
        col.addView(perm);

        port = field(col, "Port HTTP (1024-65535)", sp.getInt("port", 8080));
        quality = field(col, "Qualité JPEG (10-95)", sp.getInt("quality", 60));
        fps = field(col, "Images par seconde max (1-30)", sp.getInt("fps", 10));
        jpegPage = new CheckBox(this);
        jpegPage.setText("Page « / » en mode JPEG (repli si le MJPEG ne s'affiche pas)");
        jpegPage.setChecked(sp.getBoolean("jpeg_page", false));
        col.addView(jpegPage);
        showButtons = new CheckBox(this);
        showButtons.setText("Afficher les boutons Retour / Accueil / Récents sur l'écran du SMEG");
        showButtons.setChecked(sp.getBoolean("show_buttons", false));
        col.addView(showButtons);

        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        Button start = new Button(this);
        start.setText("Démarrer");
        start.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { startCapture(); }
        });
        Button stop = new Button(this);
        stop.setText("Arrêter");
        stop.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                stopService(new Intent(MainActivity.this, MirrorService.class));
                stopService(new Intent(MainActivity.this, WazeService.class));
                ui.postDelayed(new Runnable() { public void run() { refresh(); } }, 300);
            }
        });
        row.addView(start, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1));
        row.addView(stop, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1));
        col.addView(row);

        status = new TextView(this);
        status.setPadding(0, pad, 0, pad);
        col.addView(status);

        // Contrôle tactile : on ouvre seulement les écrans de réglages, l'utilisateur active lui-même.
        touch = new TextView(this);
        col.addView(touch);
        LinearLayout row2 = new LinearLayout(this);
        row2.setOrientation(LinearLayout.HORIZONTAL);
        Button acc = new Button(this);
        acc.setText("Activer le contrôle tactile");
        acc.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { openSettings(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)); }
        });
        Button info = new Button(this);
        info.setText("Infos de l'appli");
        info.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                openSettings(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                        Uri.parse("package:" + getPackageName())));
            }
        });
        row2.addView(acc, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 3));
        row2.addView(info, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 2));
        col.addView(row2);

        ips = new TextView(this);
        ips.setTextIsSelectable(true);
        ips.setTypeface(Typeface.MONOSPACE);
        col.addView(ips);

        TextView help = new TextView(this);
        help.setPadding(0, pad, 0, 0);
        help.setText("Partage de connexion Bluetooth : interface « bt-pan », en général 192.168.44.1.\n"
                + "Routes : /  (page, MJPEG + repli auto)   /?mode=jpeg   /stream.mjpg   /snapshot.jpg\n"
                + "Aucun code PIN, aucun chiffrement : toute personne du même réseau peut voir l'écran.\n"
                + "Android 14+ : choisir « Partager tout l'écran » (pas une seule appli).");
        col.addView(help);

        ScrollView sv = new ScrollView(this);
        sv.setFitsSystemWindows(true);
        sv.addView(col);
        setContentView(sv);

        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 2);
        }
    }

    @Override protected void onResume() { super.onResume(); ui.post(refresher); }
    @Override protected void onPause() { ui.removeCallbacks(refresher); super.onPause(); }

    private EditText field(LinearLayout col, String label, int value) {
        TextView t = new TextView(this);
        t.setText(label);
        t.setPadding(0, dp(8), 0, 0);
        col.addView(t);
        EditText e = new EditText(this);
        e.setInputType(InputType.TYPE_CLASS_NUMBER);
        e.setSingleLine(true);
        e.setText(String.valueOf(value));
        col.addView(e);
        return e;
    }

    private static int clampParse(EditText e, int def, int min, int max) {
        try { return Math.max(min, Math.min(max, Integer.parseInt(e.getText().toString().trim()))); }
        catch (Exception ex) { return def; }
    }

    private void startCapture() {
        if (MirrorService.instance != null || WazeService.instance != null) { refresh(); return; }
        int p = clampParse(port, 8080, 1024, 65535);
        int q = clampParse(quality, 60, 10, 95);
        int f = clampParse(fps, 10, 1, 30);
        port.setText(String.valueOf(p));
        quality.setText(String.valueOf(q));
        fps.setText(String.valueOf(f));
        sp.edit().putInt("port", p).putInt("quality", q).putInt("fps", f)
                .putBoolean("jpeg_page", jpegPage.isChecked())
                .putBoolean("show_buttons", showButtons.isChecked())
                .putBoolean("mode_waze", modeWaze.isChecked()).apply();
        if (modeWaze.isChecked()) {
            // Pas de MediaProjection : le service shell (Shizuku) crée l'écran virtuel et y lance Waze.
            if (!WazeService.shizukuReady()) {
                WazeService.lastError = "Shizuku n'est pas démarré, ou SmegMirror n'y est pas autorisé.";
                refresh();
                return;
            }
            startForegroundService(new Intent(this, WazeService.class));
            ui.postDelayed(new Runnable() { public void run() { refresh(); } }, 800);
            return;
        }
        MediaProjectionManager mpm = (MediaProjectionManager) getSystemService(MEDIA_PROJECTION_SERVICE);
        startActivityForResult(mpm.createScreenCaptureIntent(), REQ_CAPTURE);
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (req != REQ_CAPTURE) return;
        if (res == RESULT_OK && data != null) {
            MirrorService.start(this, res, data);
        } else {
            MirrorService.lastError = "Capture d'écran refusée.";
        }
        ui.postDelayed(new Runnable() { public void run() { refresh(); } }, 500);
    }

    private void askShizuku() {
        try {
            if (!rikka.shizuku.Shizuku.pingBinder()) {
                WazeService.lastError = "Shizuku n'est pas démarré : ouvrez l'appli Shizuku et démarrez-la (débogage sans fil).";
            } else if (rikka.shizuku.Shizuku.checkSelfPermission() != PackageManager.PERMISSION_GRANTED) {
                rikka.shizuku.Shizuku.requestPermission(REQ_SHIZUKU);   // l'utilisateur répond dans Shizuku
            }
        } catch (Throwable t) {
            WazeService.lastError = "Shizuku : " + t;
        }
        ui.postDelayed(new Runnable() { public void run() { refresh(); } }, 500);
    }

    static String shizukuState() {
        try {
            if (!rikka.shizuku.Shizuku.pingBinder()) return "Shizuku : NON DÉMARRÉ (ou non installé)";
            boolean ok = rikka.shizuku.Shizuku.checkSelfPermission() == PackageManager.PERMISSION_GRANTED;
            return "Shizuku : démarré (v" + rikka.shizuku.Shizuku.getVersion() + ", uid "
                    + rikka.shizuku.Shizuku.getUid() + "), SmegMirror " + (ok ? "AUTORISÉ" : "NON AUTORISÉ");
        } catch (Throwable t) { return "Shizuku : indisponible (" + t.getMessage() + ")"; }
    }

    private void refresh() {
        shizuku.setText(shizukuState());
        WazeService w = WazeService.instance;
        if (w != null) {
            status.setText("EN MARCHE sur le port " + w.port() + "\n" + w.status());
            ips.setText(listIps(w.port()));
            refreshTouch();
            return;
        }
        MirrorService s = MirrorService.instance;
        String err = MirrorService.lastError;
        int p = s != null ? s.port : clampParse(port, 8080, 1024, 65535);
        if (s != null) status.setText("EN MARCHE sur le port " + p + "\n" + s.status());
        else {
            if (err == null) err = WazeService.lastError;
            status.setText("ARRÊTÉ" + (err != null ? "\nErreur : " + err : ""));
        }
        refreshTouch();
        ips.setText(listIps(p));
    }

    private void refreshTouch() {
        boolean on = TouchService.instance != null;
        boolean checked = TouchService.isEnabledInSettings(this);
        touch.setText("Contrôle tactile : " + (on ? "ACTIF" : checked ? "coché mais pas encore connecté" : "INACTIF")
                + (on ? "" : "\n  Réglages > Accessibilité > SmegMirror : contrôle tactile."
                        + "\n  Option grisée (Android 13+, Xiaomi) : Infos de l'appli > menu ⋮ >"
                        + " Autoriser les paramètres restreints, puis recommencer."));
    }

    /** Toutes les interfaces actives (IPv4), avec l'URL à ouvrir. */
    static String listIps(int port) {
        StringBuilder sb = new StringBuilder("Adresses du téléphone :\n");
        int count = 0;
        try {
            for (NetworkInterface ni : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!ni.isUp() || ni.isLoopback()) continue;
                for (InetAddress a : Collections.list(ni.getInetAddresses())) {
                    if (!(a instanceof Inet4Address)) continue;
                    String ip = a.getHostAddress();
                    String name = ni.getName();
                    String tag = name.startsWith("bt-pan") ? "  <- partage Bluetooth" : "";
                    sb.append(String.format("%-10s %s%s\n  http://%s:%d/\n", name, ip, tag, ip, port));
                    count++;
                }
            }
        } catch (Exception e) {
            sb.append("(erreur : ").append(e.getMessage()).append(")\n");
        }
        if (count == 0) sb.append("(aucune interface IPv4 active)\n");
        return sb.toString();
    }

    private void openSettings(Intent i) {
        try { startActivity(i); }
        catch (Exception e) { startActivity(new Intent(Settings.ACTION_SETTINGS)); }
    }

    private int dp(int v) { return Math.round(v * getResources().getDisplayMetrics().density); }
}
