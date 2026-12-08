package fr.smeg.mirror;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Typeface;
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
import android.widget.ScrollView;
import android.widget.TextView;

import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.util.Collections;

/** Unique écran : réglages, Démarrer / Arrêter, état, adresses IP de toutes les interfaces. */
public class MainActivity extends Activity {
    static final String PREFS = "smegmirror";

    private SharedPreferences sp;
    private EditText fps, quality, outW;
    private CheckBox jpegPage, showFps, autoStart;
    private EditText carName;
    private TextView status, ips, touch, shizuku;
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
        title.setText("SmegMirror — Waze 800x480 sur l'écran du SMEG");
        title.setTextSize(18);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        col.addView(title);

        shizuku = new TextView(this);
        col.addView(shizuku);
        Button perm = new Button(this);
        perm.setText("Autoriser SmegMirror dans Shizuku");
        perm.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) { askShizuku(); }
        });
        col.addView(perm);

        fps = field(col, "Images par seconde max (1-30)", sp.getInt("fps", 10));
        quality = field(col, "Qualité JPEG (20-90 ; moins = images plus légères)", sp.getInt("quality", WazeService.QUALITY));
        outW = field(col, "Largeur de l'image envoyée (400-800 px ; moins = plus léger, un peu flou)", sp.getInt("out_w", WazeService.OUT_W));
        jpegPage = new CheckBox(this);
        jpegPage.setText("Page « / » en mode JPEG (repli si le MJPEG ne s'affiche pas)");
        jpegPage.setChecked(sp.getBoolean("jpeg_page", false));
        col.addView(jpegPage);
        showFps = new CheckBox(this);
        showFps.setText("Afficher les images/s sur l'écran du SMEG (coin haut gauche)");
        showFps.setChecked(sp.getBoolean("show_fps", false));
        col.addView(showFps);

        autoStart = new CheckBox(this);
        autoStart.setText("Démarrer / arrêter tout seul quand le téléphone se connecte / se déconnecte du Bluetooth de la voiture");
        autoStart.setChecked(sp.getBoolean("auto_start", true));
        autoStart.setOnCheckedChangeListener(new android.widget.CompoundButton.OnCheckedChangeListener() {
            public void onCheckedChanged(android.widget.CompoundButton v, boolean on) {
                sp.edit().putBoolean("auto_start", on).apply();
                if (on) askBtPermission();
            }
        });
        col.addView(autoStart);
        TextView cl = new TextView(this);
        cl.setText("Nom Bluetooth de la voiture (tel qu'affiché dans les appareils associés)");
        col.addView(cl);
        carName = new EditText(this);
        carName.setSingleLine(true);
        carName.setText(sp.getString("car_name", CarReceiver.DEF_CAR));
        carName.addTextChangedListener(new android.text.TextWatcher() {
            public void beforeTextChanged(CharSequence s, int a, int b, int c) {}
            public void onTextChanged(CharSequence s, int a, int b, int c) {}
            public void afterTextChanged(android.text.Editable s) { sp.edit().putString("car_name", s.toString().trim()).apply(); }
        });
        col.addView(carName);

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
        help.setText("Port 8080, JPEG qualité 50 (fixes). Partage de connexion Bluetooth : interface « bt-pan ».\n"
                + "Routes : /  (page, MJPEG + repli auto)   /?mode=jpeg   /stream.mjpg   /snapshot.jpg   /stats\n"
                + "Aucun code PIN, aucun chiffrement : toute personne du même réseau peut voir Waze.");
        col.addView(help);

        ScrollView sv = new ScrollView(this);
        sv.setFitsSystemWindows(true);
        sv.addView(col);
        setContentView(sv);

        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 2);
        } else if (autoStart.isChecked()) askBtPermission();
    }

    /** Android 12+ : la permission « Appareils à proximité » est nécessaire pour reconnaître la voiture. */
    private void askBtPermission() {
        if (Build.VERSION.SDK_INT >= 31
                && checkSelfPermission("android.permission.BLUETOOTH_CONNECT") != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{"android.permission.BLUETOOTH_CONNECT"}, 3);
        }
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] perms, int[] res) {
        if (code == 2 && autoStart.isChecked()) askBtPermission();
    }

    private String presence = "";

    @Override protected void onResume() {
        super.onResume();
        presence = CarPresenceService.observe(this);
        ui.post(refresher);
    }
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
        if (WazeService.instance != null) { refresh(); return; }
        int f = clampParse(fps, 10, 1, 30);
        fps.setText(String.valueOf(f));
        int q = clampParse(quality, WazeService.QUALITY, 20, 90), w = clampParse(outW, WazeService.OUT_W, 400, 800);
        quality.setText(String.valueOf(q));
        outW.setText(String.valueOf(w));
        sp.edit().putInt("fps", f).putInt("quality", q).putInt("out_w", w)
                .putBoolean("jpeg_page", jpegPage.isChecked())
                .putBoolean("show_fps", showFps.isChecked()).apply();
        // Le service shell (Shizuku) crée l'écran virtuel et y lance Waze.
        if (!WazeService.shizukuReady()) {
            WazeService.lastError = "Shizuku n'est pas démarré, ou SmegMirror n'y est pas autorisé.";
            refresh();
            return;
        }
        startForegroundService(new Intent(this, WazeService.class));
        ui.postDelayed(new Runnable() { public void run() { refresh(); } }, 800);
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
        shizuku.setText(shizukuState() + "\nDémarrage auto : " + (!sp.getBoolean("auto_start", true) ? "désactivé"
                : Build.VERSION.SDK_INT >= 31 && checkSelfPermission("android.permission.BLUETOOTH_CONNECT")
                        != PackageManager.PERMISSION_GRANTED ? "PERMISSION « Appareils à proximité » MANQUANTE"
                : "actif (voiture « " + sp.getString("car_name", CarReceiver.DEF_CAR) + " »)") + "\n" + presence);
        WazeService w = WazeService.instance;
        if (w != null) {
            status.setText("EN MARCHE sur le port " + w.port() + "\n" + w.status());
            ips.setText(listIps(w.port()));
            refreshTouch();
            return;
        }
        String err = WazeService.lastError;
        status.setText("ARRÊTÉ" + (err != null ? "\nErreur : " + err : ""));
        refreshTouch();
        ips.setText(listIps(WazeService.PORT));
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
