package fr.smeg.mirror;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.net.Uri;
import android.os.Binder;
import android.os.Bundle;
import android.os.IBinder;
import android.util.Log;

/**
 * Reçoit le binder du service shell (VdStarter) et le remet à WazeService.
 * N'accepte que les appels venant de l'uid shell (2000) ou root (0), donc de Shizuku ou d'adb.
 */
public class VdProvider extends ContentProvider {
    /** Binder local renvoyé au service shell : sa mort (appli tuée) arrête le service shell. */
    private static final Binder APP_TOKEN = new Binder();

    @Override public boolean onCreate() { return true; }

    @Override
    public Bundle call(String method, String arg, Bundle extras) {
        int uid = Binder.getCallingUid();
        if (uid != 2000 && uid != 0) throw new SecurityException("réservé au shell (uid " + uid + ")");
        if (!"attach".equals(method) || extras == null) return null;
        IBinder b = extras.getBinder("vd");
        if (b == null || !VdService.isOurs(b)) return null;
        WazeService w = WazeService.instance;
        if (w == null) {
            Log.w(MirrorService.TAG, "service shell reçu mais le mode Waze n'est pas démarré");
            return null;
        }
        w.onShellService(b);
        Bundle r = new Bundle();
        r.putBinder("app", APP_TOKEN);
        return r;
    }

    @Override public Cursor query(Uri u, String[] p, String s, String[] a, String o) { return null; }
    @Override public String getType(Uri u) { return null; }
    @Override public Uri insert(Uri u, ContentValues v) { return null; }
    @Override public int delete(Uri u, String s, String[] a) { return 0; }
    @Override public int update(Uri u, ContentValues v, String s, String[] a) { return 0; }
}
