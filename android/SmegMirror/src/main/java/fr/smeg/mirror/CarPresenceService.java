package fr.smeg.mirror;

import android.companion.AssociationInfo;
import android.companion.CompanionDeviceManager;
import android.companion.CompanionDeviceService;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

import java.util.List;

/**
 * Voie officielle d'Android (12+) pour réagir à la voiture : la voiture est déclarée « appareil
 * compagnon » de SmegMirror (association CDM, faite une fois par adb :
 *   adb shell cmd companiondevice associate 0 fr.smeg.mirror <adresse Bluetooth de la voiture>
 * ). Android lie alors ce service quand la voiture apparaît / disparaît, même appli arrêtée, et
 * autorise le démarrage du service au premier plan depuis l'arrière-plan (exemption « compagnon »).
 * CarReceiver (ACL_CONNECTED) reste en secours.
 */
public class CarPresenceService extends CompanionDeviceService {

    @Override
    public void onDeviceAppeared(AssociationInfo a) {
        initJournal(this);
        Journal.log("voiture présente (appareil compagnon " + a.getDeviceMacAddress() + ") : démarrage auto du mode Waze");
        final Context c = getApplicationContext();
        new Thread(new Runnable() { public void run() {
            Journal.log("démarrage auto : " + CarReceiver.start(c));
        }}, "car-presence").start();
    }

    @Override
    public void onDeviceDisappeared(AssociationInfo a) {
        initJournal(this);
        if (!getSharedPreferences(MainActivity.PREFS, MODE_PRIVATE).getBoolean("auto_start", true)) return;
        Journal.log("voiture absente (appareil compagnon) : arrêt auto du mode Waze");
        stopService(new Intent(this, WazeService.class));
    }

    @Override public void onDeviceAppeared(String mac) {}     // anciennes versions (API 31-32)
    @Override public void onDeviceDisappeared(String mac) {}

    static void initJournal(Context ctx) {
        java.io.File dir = ctx.getExternalFilesDir(null);
        if (dir != null) Journal.init(new java.io.File(dir, "journal.txt"));
    }

    /**
     * À appeler depuis l'appli : demande à Android de surveiller la présence de chaque appareil associé
     * (les associations se font par adb). Renvoie un texte d'état pour l'écran.
     */
    static String observe(Context ctx) {
        if (android.os.Build.VERSION.SDK_INT < 33) return "appareil compagnon : Android 13+ requis";
        try {
            CompanionDeviceManager cdm = ctx.getSystemService(CompanionDeviceManager.class);
            List<AssociationInfo> l = cdm.getMyAssociations();
            if (l.isEmpty()) return "voiture non associée (adb : cmd companiondevice associate 0 fr.smeg.mirror <adresse>)";
            StringBuilder sb = new StringBuilder("voiture associée :");
            for (AssociationInfo a : l) {
                String mac = a.getDeviceMacAddress() != null ? a.getDeviceMacAddress().toString().toUpperCase() : null;
                if (mac == null) continue;
                try { cdm.startObservingDevicePresence(mac); sb.append(' ').append(mac).append(" (surveillée)"); }
                catch (Throwable t) { sb.append(' ').append(mac).append(" (échec : ").append(t.getMessage()).append(')'); }
            }
            return sb.toString();
        } catch (Throwable t) {
            Log.w(WazeService.TAG, "observe", t);
            return "appareil compagnon : erreur " + t;
        }
    }
}
