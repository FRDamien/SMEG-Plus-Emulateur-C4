package fr.smeg.mirror;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.provider.Settings;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;

import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.util.Collections;

/**
 * Trois onglets, sans défilement : Accueil (Shizuku, contrôle tactile, Démarrer / Arrêter en vert / rouge
 * selon l'état), Réglages, Stats. Thème clair / sombre : celui du téléphone, ou forcé dans les réglages.
 */
public class MainActivity extends Activity {
    static final String PREFS = "smegmirror";
    private static final int REQ_SHIZUKU = 7;
    private static final int GREEN = 0xFF2E7D32, RED = 0xFFC62828, ACCENT = 0xFF1E88E5;

    private SharedPreferences sp;
    private boolean dark;
    private int bg, surface, text, muted;

    private final View[] pages = new View[3];
    private final TextView[] tabs = new TextView[3];
    private int current;

    private TextView shizukuCard, touchCard, startButton, homeInfo, statsText;
    private String presence = "";

    private final Handler ui = new Handler();
    private final Runnable refresher = new Runnable() {
        public void run() { refresh(); ui.postDelayed(this, 1500); }
    };

    @Override
    protected void onCreate(Bundle b) {
        sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        int mode = sp.getInt("theme", 0);   // 0 = comme le téléphone, 1 = clair, 2 = sombre
        dark = mode == 2 || (mode == 0 && (getResources().getConfiguration().uiMode
                & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES);
        setTheme(dark ? android.R.style.Theme_Material_NoActionBar : android.R.style.Theme_Material_Light_NoActionBar);
        super.onCreate(b);
        bg = dark ? 0xFF121212 : 0xFFF2F2F5;
        surface = dark ? 0xFF1F1F23 : 0xFFFFFFFF;
        text = dark ? 0xFFECECEC : 0xFF1C1C1E;
        muted = dark ? 0xFF9A9AA0 : 0xFF6B6B70;
        if (Build.VERSION.SDK_INT >= 21) {
            getWindow().setStatusBarColor(bg);
            getWindow().setNavigationBarColor(surface);
        }
        if (Build.VERSION.SDK_INT >= 23 && !dark)
            getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(bg);
        root.setFitsSystemWindows(true);

        TextView title = label("SmegMirror", 20, text, true);
        title.setPadding(dp(16), dp(12), dp(16), dp(4));
        root.addView(title);

        FrameLayout content = new FrameLayout(this);
        root.addView(content, new LinearLayout.LayoutParams(-1, 0, 1));
        pages[0] = buildHome();
        pages[1] = buildSettings();
        pages[2] = buildStats();
        for (View p : pages) content.addView(p, new FrameLayout.LayoutParams(-1, -1));

        LinearLayout bar = new LinearLayout(this);
        bar.setBackgroundColor(surface);
        String[] names = {"Accueil", "Réglages", "Stats"};
        for (int i = 0; i < 3; i++) {
            final int k = i;
            TextView t = label(names[i], 15, muted, true);
            t.setGravity(Gravity.CENTER);
            t.setPadding(0, dp(14), 0, dp(14));
            t.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { show(k); } });
            tabs[i] = t;
            bar.addView(t, new LinearLayout.LayoutParams(0, -2, 1));
        }
        root.addView(bar);
        setContentView(root);
        show(b != null ? b.getInt("tab", 0) : 0);

        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 2);
        } else if (sp.getBoolean("auto_start", true)) askBtPermission();
    }

    @Override protected void onSaveInstanceState(Bundle o) { super.onSaveInstanceState(o); o.putInt("tab", current); }

    private void show(int k) {
        current = k;
        for (int i = 0; i < 3; i++) {
            pages[i].setVisibility(i == k ? View.VISIBLE : View.GONE);
            tabs[i].setTextColor(i == k ? ACCENT : muted);
        }
        refresh();
    }

    // ------------------------------------------------------------------ Accueil

    private View buildHome() {
        LinearLayout col = column();
        shizukuCard = card();
        shizukuCard.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { askShizuku(); } });
        col.addView(shizukuCard, weighted(1));
        touchCard = card();
        touchCard.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                if (TouchService.instance == null) openSettings(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS));
            }
        });
        col.addView(touchCard, weighted(1));
        startButton = card();
        startButton.setTextSize(TypedValue.COMPLEX_UNIT_SP, 24);
        startButton.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                if (WazeService.instance != null) {
                    stopService(new Intent(MainActivity.this, WazeService.class));
                    ui.postDelayed(new Runnable() { public void run() { refresh(); } }, 300);
                } else startCapture();
            }
        });
        col.addView(startButton, weighted(1.4f));
        homeInfo = label("", 13, muted, false);
        homeInfo.setGravity(Gravity.CENTER);
        homeInfo.setMaxLines(3);
        col.addView(homeInfo);
        return col;
    }

    private TextView card() {
        TextView t = label("", 20, Color.WHITE, true);
        t.setGravity(Gravity.CENTER);
        t.setPadding(dp(12), dp(8), dp(12), dp(8));
        return t;
    }

    private void paint(TextView v, boolean ok, String title, String sub) {
        GradientDrawable d = new GradientDrawable();
        d.setCornerRadius(dp(18));
        d.setColor(ok ? GREEN : RED);
        v.setBackground(d);
        v.setText(sub == null ? title : title + "\n" + sub);
    }

    // ------------------------------------------------------------------ Réglages

    private View buildSettings() {
        LinearLayout col = column();
        col.addView(numberRow("Images par seconde max (1-30)", "fps", 10, 1, 30));
        col.addView(numberRow("Qualité JPEG (20-90)", "quality", WazeService.QUALITY, 20, 90));
        col.addView(numberRow("Largeur envoyée (400-800 px)", "out_w", WazeService.OUT_W, 400, 800));
        col.addView(switchRow("Barre Android forcée et coupée de l'image (déconseillé : vide la barre d'état du téléphone, coupe le bas de Waze)", "force_nav", false));
        col.addView(switchRow("Images/s affichées sur l'écran du SMEG", "show_fps", false));
        col.addView(switchRow("Page « / » en mode JPEG (repli)", "jpeg_page", false));
        col.addView(switchRow("Démarrage / arrêt auto avec le Bluetooth de la voiture", "auto_start", true));

        LinearLayout carRow = row();
        carRow.addView(label("Nom Bluetooth de la voiture", 14, text, false), new LinearLayout.LayoutParams(0, -2, 1));
        EditText car = new EditText(this);
        car.setSingleLine(true);
        car.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        car.setText(sp.getString("car_name", CarReceiver.DEF_CAR));
        car.addTextChangedListener(new Watcher() {
            public void afterTextChanged(Editable s) { sp.edit().putString("car_name", s.toString().trim()).apply(); }
        });
        carRow.addView(car, new LinearLayout.LayoutParams(dp(130), -2));
        col.addView(carRow);

        col.addView(chipsRow("Thème", "theme", new String[]{"Auto", "Clair", "Sombre"}));
        // RAW : image brute RGB565 800x360 sur /frame.raw (voie GPU du SMEG, sans décodage JPEG) ; pris en compte au démarrage suivant
        col.addView(chipsRow("Format d'image", "format", new String[]{"JPEG", "RAW (GPU)"}));

        LinearLayout btns = row();
        btns.addView(smallButton("Accessibilité", new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)), weightedH(1));
        btns.addView(smallButton("Infos de l'appli", new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                Uri.parse("package:" + getPackageName()))), weightedH(1));
        col.addView(btns);

        TextView note = label("Les réglages s'appliquent au prochain démarrage.", 12, muted, false);
        note.setPadding(0, dp(6), 0, 0);
        col.addView(note);
        return col;
    }

    private View numberRow(String title, final String key, int def, final int min, final int max) {
        LinearLayout r = row();
        r.addView(label(title, 14, text, false), new LinearLayout.LayoutParams(0, -2, 1));
        final EditText e = new EditText(this);
        e.setInputType(InputType.TYPE_CLASS_NUMBER);
        e.setSingleLine(true);
        e.setGravity(Gravity.CENTER);
        e.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        e.setText(String.valueOf(sp.getInt(key, def)));
        e.addTextChangedListener(new Watcher() {
            public void afterTextChanged(Editable s) {
                try {
                    int v = Integer.parseInt(s.toString().trim());
                    if (v >= min && v <= max) sp.edit().putInt(key, v).apply();
                } catch (Exception ignored) {}
            }
        });
        e.setOnFocusChangeListener(new View.OnFocusChangeListener() {
            public void onFocusChange(View v, boolean has) { if (!has) e.setText(String.valueOf(sp.getInt(key, min))); }
        });
        r.addView(e, new LinearLayout.LayoutParams(dp(80), -2));
        return r;
    }

    private View switchRow(String title, final String key, boolean def) {
        Switch s = new Switch(this);
        s.setText(title);
        s.setTextColor(text);
        s.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        s.setChecked(sp.getBoolean(key, def));
        s.setPadding(0, dp(7), 0, dp(7));
        s.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
            public void onCheckedChanged(CompoundButton v, boolean on) {
                sp.edit().putBoolean(key, on).apply();
                if ("auto_start".equals(key) && on) askBtPermission();
            }
        });
        return s;
    }

    private View smallButton(String title, final Intent i) {
        TextView t = label(title, 14, ACCENT, true);
        t.setGravity(Gravity.CENTER);
        t.setPadding(dp(8), dp(10), dp(8), dp(10));
        GradientDrawable d = new GradientDrawable();
        d.setCornerRadius(dp(14));
        d.setStroke(dp(1), ACCENT);
        t.setBackground(d);
        t.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { openSettings(i); } });
        return t;
    }

    // ------------------------------------------------------------------ Stats

    private View buildStats() {
        LinearLayout col = column();
        statsText = label("", 12, text, false);
        statsText.setTypeface(Typeface.MONOSPACE);
        statsText.setTextIsSelectable(true);
        // Défile seulement si le texte dépasse (journal long) ; d'ordinaire tout tient.
        ScrollView sv = new ScrollView(this);
        sv.addView(statsText);
        col.addView(sv, weighted(1));
        return col;
    }

    // ------------------------------------------------------------------ état

    @Override protected void onResume() {
        super.onResume();
        presence = CarPresenceService.observe(this);
        ui.post(refresher);
    }

    @Override protected void onPause() { ui.removeCallbacks(refresher); super.onPause(); }

    private void refresh() {
        if (startButton == null) return;
        boolean shz = WazeService.shizukuReady();
        paint(shizukuCard, shz, "Shizuku", shz ? "actif" : shizukuShort());
        boolean touchOn = TouchService.instance != null;
        paint(touchCard, touchOn, "Contrôle tactile", touchOn ? "actif"
                : TouchService.isEnabledInSettings(this) ? "coché, pas encore connecté" : "inactif — toucher pour l'activer");
        WazeService w = WazeService.instance;
        paint(startButton, w != null, w != null ? "EN MARCHE" : "ARRÊTÉ",
                w != null ? "toucher pour arrêter" : "toucher pour démarrer");
        String err = WazeService.lastError;
        homeInfo.setText(w == null && err != null ? "Erreur : " + err : autoStartState());
        homeInfo.setTextColor(w == null && err != null ? RED : muted);
        if (current == 2) {
            StringBuilder s = new StringBuilder();
            s.append(shizukuState()).append('\n').append("Démarrage auto : ").append(autoStartState()).append('\n');
            if (presence.length() > 0) s.append(presence).append('\n');
            s.append('\n');
            if (w != null) s.append("EN MARCHE, port ").append(w.port()).append('\n').append(w.status()).append("\n\n");
            else s.append("ARRÊTÉ").append(err != null ? " — " + err : "").append("\n\n");
            s.append(listIps(w != null ? w.port() : WazeService.PORT));
            statsText.setText(s.toString());
        }
    }

    private String autoStartState() {
        if (!sp.getBoolean("auto_start", true)) return "Démarrage auto désactivé";
        if (Build.VERSION.SDK_INT >= 31 && checkSelfPermission("android.permission.BLUETOOTH_CONNECT")
                != PackageManager.PERMISSION_GRANTED) return "Démarrage auto : permission « Appareils à proximité » manquante";
        return "Démarrage auto avec « " + sp.getString("car_name", CarReceiver.DEF_CAR) + " »";
    }

    private static String shizukuShort() {
        try {
            if (!rikka.shizuku.Shizuku.pingBinder()) return "non démarré — ouvrir l'appli Shizuku";
            return "non autorisé — toucher pour autoriser";
        } catch (Throwable t) { return "indisponible"; }
    }

    static String shizukuState() {
        try {
            if (!rikka.shizuku.Shizuku.pingBinder()) return "Shizuku : NON DÉMARRÉ (ou non installé)";
            boolean ok = rikka.shizuku.Shizuku.checkSelfPermission() == PackageManager.PERMISSION_GRANTED;
            return "Shizuku : démarré (v" + rikka.shizuku.Shizuku.getVersion() + ", uid "
                    + rikka.shizuku.Shizuku.getUid() + "), SmegMirror " + (ok ? "AUTORISÉ" : "NON AUTORISÉ");
        } catch (Throwable t) { return "Shizuku : indisponible (" + t.getMessage() + ")"; }
    }

    // ------------------------------------------------------------------ actions

    private void startCapture() {
        if (WazeService.instance != null) { refresh(); return; }
        if (!WazeService.shizukuReady()) {
            WazeService.lastError = "Shizuku n'est pas démarré, ou SmegMirror n'y est pas autorisé.";
            refresh();
            return;
        }
        WazeService.lastError = null;
        startForegroundService(new Intent(this, WazeService.class));
        ui.postDelayed(new Runnable() { public void run() { refresh(); } }, 800);
    }

    private void askShizuku() {
        try {
            if (!rikka.shizuku.Shizuku.pingBinder()) {
                Intent i = getPackageManager().getLaunchIntentForPackage("moe.shizuku.privileged.api");
                if (i != null) startActivity(i);
                else WazeService.lastError = "Shizuku n'est pas installé.";
            } else if (rikka.shizuku.Shizuku.checkSelfPermission() != PackageManager.PERMISSION_GRANTED) {
                rikka.shizuku.Shizuku.requestPermission(REQ_SHIZUKU);   // l'utilisateur répond dans Shizuku
            }
        } catch (Throwable t) {
            WazeService.lastError = "Shizuku : " + t;
        }
        ui.postDelayed(new Runnable() { public void run() { refresh(); } }, 500);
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
        if (code == 2 && sp.getBoolean("auto_start", true)) askBtPermission();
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

    // ------------------------------------------------------------------ mise en page

    private LinearLayout column() {
        LinearLayout c = new LinearLayout(this);
        c.setOrientation(LinearLayout.VERTICAL);
        c.setPadding(dp(16), dp(8), dp(16), dp(12));
        return c;
    }

    /** Choix exclusif en pastilles (valeur = index, enregistrée dans key) ; page recréée pour redessiner. */
    private LinearLayout chipsRow(String title, final String key, String[] names) {
        LinearLayout r = row();
        r.addView(label(title, 14, text, false), new LinearLayout.LayoutParams(0, -2, 1));
        int mode = sp.getInt(key, 0);
        for (int i = 0; i < names.length; i++) {
            final int k = i;
            TextView t = label(names[i], 14, i == mode ? Color.WHITE : text, true);
            t.setGravity(Gravity.CENTER);
            t.setPadding(dp(12), dp(6), dp(12), dp(6));
            GradientDrawable d = new GradientDrawable();
            d.setCornerRadius(dp(14));
            d.setColor(i == mode ? ACCENT : 0);
            d.setStroke(dp(1), i == mode ? ACCENT : muted);
            t.setBackground(d);
            t.setOnClickListener(new View.OnClickListener() {
                public void onClick(View v) {
                    sp.edit().putInt(key, k).apply();
                    getIntent().putExtra("tab", 1);
                    recreate();
                }
            });
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-2, -2);
            lp.leftMargin = dp(6);
            r.addView(t, lp);
        }
        return r;
    }

    private LinearLayout row() {
        LinearLayout r = new LinearLayout(this);
        r.setOrientation(LinearLayout.HORIZONTAL);
        r.setGravity(Gravity.CENTER_VERTICAL);
        r.setPadding(0, dp(3), 0, dp(3));
        return r;
    }

    private LinearLayout.LayoutParams weighted(float w) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, 0, w);
        lp.bottomMargin = dp(12);
        return lp;
    }

    private LinearLayout.LayoutParams weightedH(float w) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, -2, w);
        lp.leftMargin = dp(4);
        lp.rightMargin = dp(4);
        lp.topMargin = dp(8);
        return lp;
    }

    private TextView label(String s, int sp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        t.setTextColor(color);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    private abstract static class Watcher implements TextWatcher {
        public void beforeTextChanged(CharSequence s, int a, int b, int c) {}
        public void onTextChanged(CharSequence s, int a, int b, int c) {}
    }

    private int dp(int v) { return Math.round(v * getResources().getDisplayMetrics().density); }
}
