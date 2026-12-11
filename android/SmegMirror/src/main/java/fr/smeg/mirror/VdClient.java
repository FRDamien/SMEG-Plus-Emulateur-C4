package fr.smeg.mirror;

import android.os.IBinder;
import android.os.Parcel;

/** Côté appli : appels vers VdService (processus shell de Shizuku, ou même processus pour VdMain). */
final class VdClient {
    final IBinder binder;

    VdClient(IBinder binder) { this.binder = binder; }

    private Parcel req() {
        Parcel p = Parcel.obtain();
        p.writeInterfaceToken(VdService.DESCRIPTOR);
        return p;
    }

    /** Renvoie {displayId, compte rendu du lancement}. */
    Object[] start(int w, int h, int dpi, int cropH, int quality, int fps, String component, int outW) throws Exception {
        return start(w, h, dpi, cropH, quality, fps, component, outW, false);
    }

    Object[] start(int w, int h, int dpi, int cropH, int quality, int fps, String component, int outW,
                   boolean forceNav) throws Exception {
        Parcel d = req(), r = Parcel.obtain();
        try {
            d.writeInt(w); d.writeInt(h); d.writeInt(dpi); d.writeInt(cropH);
            d.writeInt(quality); d.writeInt(fps); d.writeString(component); d.writeInt(outW);
            d.writeInt(forceNav ? 1 : 0);
            binder.transact(VdService.T_START, d, r, 0);
            r.readException();
            int id = r.readInt();
            return new Object[]{id, r.readString()};
        } finally { d.recycle(); r.recycle(); }
    }

    void stop() {
        Parcel d = req(), r = Parcel.obtain();
        try { binder.transact(VdService.T_STOP, d, r, 0); r.readException(); }
        catch (Exception ignored) {}
        finally { d.recycle(); r.recycle(); }
    }

    /** Image de numéro > after, ou null (pas encore d'image). */
    FrameSource.Frame waitFrame(long after, long timeoutMs) throws Exception {
        Parcel d = req(), r = Parcel.obtain();
        try {
            d.writeLong(after); d.writeLong(timeoutMs);
            binder.transact(VdService.T_FRAME, d, r, 0);
            r.readException();
            long no = r.readLong();
            byte[] jpg = r.createByteArray();
            return no < 0 || jpg == null ? null : new FrameSource.Frame(no, jpg);
        } finally { d.recycle(); r.recycle(); }
    }

    String touch(String t, int x, int y, int x2, int y2, int ms) {
        Parcel d = req(), r = Parcel.obtain();
        try {
            d.writeString(t); d.writeInt(x); d.writeInt(y); d.writeInt(x2); d.writeInt(y2); d.writeInt(ms);
            binder.transact(VdService.T_TOUCH, d, r, 0);
            r.readException();
            return r.readString();
        } catch (Exception e) { return "erreur : " + e; }
        finally { d.recycle(); r.recycle(); }
    }

    String key(int keyCode) {
        Parcel d = req(), r = Parcel.obtain();
        try {
            d.writeInt(keyCode);
            binder.transact(VdService.T_KEY, d, r, 0);
            r.readException();
            return r.readString();
        } catch (Exception e) { return "erreur : " + e; }
        finally { d.recycle(); r.recycle(); }
    }

    /** Rallume le partage de connexion Bluetooth s'il est désactivé (processus shell). */
    String tether() {
        Parcel d = req(), r = Parcel.obtain();
        try {
            binder.transact(VdService.T_TETHER, d, r, 0);
            r.readException();
            return r.readString();
        } catch (Exception e) { return "partage BT : erreur " + e; }
        finally { d.recycle(); r.recycle(); }
    }

    String status() {
        Parcel d = req(), r = Parcel.obtain();
        try {
            binder.transact(VdService.T_STATUS, d, r, 0);
            r.readException();
            return r.readString();
        } catch (Exception e) { return "erreur : " + e; }
        finally { d.recycle(); r.recycle(); }
    }
}
