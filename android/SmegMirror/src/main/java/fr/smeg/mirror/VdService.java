package fr.smeg.mirror;

import android.content.Context;
import android.os.Binder;
import android.os.IBinder;
import android.os.Parcel;
import android.os.RemoteException;
import android.util.Log;

/**
 * Service exécuté avec l'uid shell : classe « UserService » de Shizuku (instanciée par Shizuku
 * dans un processus app_process séparé), ou créée directement par le banc d'essai VdMain.
 * Interface binder écrite à la main (pas d'outil AIDL) ; le client est VdClient.
 */
public class VdService extends Binder {
    static final String DESCRIPTOR = "fr.smeg.mirror.IVd";
    static final int T_START = FIRST_CALL_TRANSACTION;      // (w,h,dpi,cropH,q,fps,component) -> id | exception
    static final int T_STOP = FIRST_CALL_TRANSACTION + 1;
    static final int T_FRAME = FIRST_CALL_TRANSACTION + 2;  // (after,timeout) -> no, jpeg
    static final int T_TOUCH = FIRST_CALL_TRANSACTION + 3;  // (t,x,y,x2,y2,ms) -> texte
    static final int T_KEY = FIRST_CALL_TRANSACTION + 4;    // (keycode) -> texte
    static final int T_STATUS = FIRST_CALL_TRANSACTION + 5; // -> texte
    static final int T_TETHER = FIRST_CALL_TRANSACTION + 6; // -> texte (partage BT rallumé si besoin)
    /** Code imposé par Shizuku pour détruire le service (16777114 en AIDL, +1 en transaction). */
    static final int T_DESTROY = 16777115;

    private final VdEngine engine = new VdEngine();

    /** Constructeurs attendus par Shizuku. */
    public VdService() { attachInterface(null, DESCRIPTOR); }
    public VdService(Context ignored) { this(); }

    @Override
    protected boolean onTransact(int code, Parcel data, Parcel reply, int flags) throws RemoteException {
        if (code == INTERFACE_TRANSACTION) { reply.writeString(DESCRIPTOR); return true; }
        if (code == T_DESTROY) {
            engine.stop();
            Log.i(VdEngine.TAG, "destroy demandé par Shizuku");
            System.exit(0);
            return true;
        }
        if (code < T_START || code > T_TETHER) return super.onTransact(code, data, reply, flags);
        data.enforceInterface(DESCRIPTOR);
        switch (code) {
            case T_START: {
                int w = data.readInt(), h = data.readInt(), dpi = data.readInt(), crop = data.readInt();
                int q = data.readInt(), fps = data.readInt();
                String comp = data.readString();
                int outW = data.dataAvail() >= 4 ? data.readInt() : w;
                boolean forceNav = data.dataAvail() >= 4 && data.readInt() != 0;
                try {
                    int id = engine.start(w, h, dpi, crop, q, fps, comp, outW, forceNav);
                    reply.writeNoException();
                    reply.writeInt(id);
                    reply.writeString(engine.launchResult());
                } catch (Exception e) {
                    Log.e(VdEngine.TAG, "start", e);
                    reply.writeException(new IllegalStateException(String.valueOf(e)));
                }
                return true;
            }
            case T_STOP:
                engine.stop();
                reply.writeNoException();
                return true;
            case T_FRAME: {
                long after = data.readLong(), timeout = data.readLong();
                Object[] f = engine.waitFrame(after, Math.min(timeout, 5000));
                reply.writeNoException();
                if (f == null) { reply.writeLong(-1); reply.writeByteArray(null); }
                else { reply.writeLong((Long) f[0]); reply.writeByteArray((byte[]) f[1]); }
                return true;
            }
            case T_TOUCH: {
                String t = data.readString();
                int x = data.readInt(), y = data.readInt(), x2 = data.readInt(), y2 = data.readInt(), ms = data.readInt();
                String r = engine.touch(t, x, y, x2, y2, ms);
                reply.writeNoException();
                reply.writeString(r);
                return true;
            }
            case T_KEY: {
                String r = engine.key(data.readInt());
                reply.writeNoException();
                reply.writeString(r);
                return true;
            }
            case T_STATUS:
                reply.writeNoException();
                reply.writeString(engine.status() + " ; uid " + android.os.Process.myUid());
                return true;
            case T_TETHER:
                reply.writeNoException();
                reply.writeString(BtTether.ensure() + " ; " + BtTether.ensureAp());
                return true;
        }
        return false;
    }

    /** Vérifie que le binder reçu est bien le nôtre. */
    static boolean isOurs(IBinder b) {
        try { return DESCRIPTOR.equals(b.getInterfaceDescriptor()); } catch (Exception e) { return false; }
    }
}
