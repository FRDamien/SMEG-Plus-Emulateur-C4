package fr.smeg.mirror;

import android.os.SystemClock;
import android.util.Log;

/**
 * FrameSource du mode « Waze 800x480 » : les images viennent de VdService (processus shell) par
 * binder. Un seul fil « pompe » interroge le service, et seulement quand un client regarde ;
 * HttpServer sert ensuite ces images en HTTP.
 */
final class VdFrameSource implements FrameSource {
    interface InputHandler { String input(String t, int x, int y, int x2, int y2, int ms); }

    private final Object lock = new Object();
    private volatile VdClient client;
    private final InputHandler inputHandler;
    private final int fps;
    private final boolean pageJpeg, showFps;
    private byte[] lastJpeg;
    private long frameNo, remoteNo = -1, lastUpdate;
    private int clients;
    private long demandUntil;
    private boolean running = true;
    volatile String lastError;

    VdFrameSource(int fps, boolean pageJpeg, boolean showFps, InputHandler h) {
        this.fps = fps; this.pageJpeg = pageJpeg; this.showFps = showFps; this.inputHandler = h;
        Thread t = new Thread(new Runnable() { public void run() { pump(); } }, "vd-pump");
        t.setDaemon(true);
        t.start();
    }

    void setClient(VdClient c) { client = c; synchronized (lock) { lock.notifyAll(); } }

    void close() { synchronized (lock) { running = false; lock.notifyAll(); } }

    private boolean active() { return clients > 0 || SystemClock.uptimeMillis() < demandUntil; }

    private void pump() {
        while (true) {
            VdClient c;
            long after;
            synchronized (lock) {
                while (running && (client == null || !active())) {
                    try { lock.wait(500); } catch (InterruptedException e) { return; }
                }
                if (!running) return;
                c = client;
                after = remoteNo;
            }
            try {
                Frame f = c.waitFrame(after, 1000);
                if (f != null && f.no > after) {
                    synchronized (lock) {
                        remoteNo = f.no;
                        lastJpeg = f.jpeg;
                        frameNo++;
                        lastUpdate = SystemClock.uptimeMillis();
                        lock.notifyAll();
                    }
                }
                lastError = null;
            } catch (Exception e) {
                lastError = "service shell injoignable : " + e;
                Log.w(WazeService.TAG, lastError);
                Journal.log(lastError);
                try { Thread.sleep(1000); } catch (InterruptedException ie) { return; }
            }
        }
    }

    @Override public void clientEnter() { synchronized (lock) { clients++; lock.notifyAll(); } }
    @Override public void clientLeave() { synchronized (lock) { clients--; } }
    @Override public void snapshotDemand() {
        synchronized (lock) { demandUntil = SystemClock.uptimeMillis() + 3000; lock.notifyAll(); }
    }
    /** Image en cache vieille de plus d'une seconde : on attend la suivante (pompe peut-être en veille). */
    @Override public boolean hasPending() {
        synchronized (lock) { return SystemClock.uptimeMillis() - lastUpdate > 1000; }
    }
    @Override public long currentFrameNo() { synchronized (lock) { return frameNo; } }

    @Override public Frame waitFrame(long after, long timeoutMs) {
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

    @Override public boolean pageJpeg() { return pageJpeg; }
    @Override public boolean showFps() { return showFps; }
    @Override public void log(String msg) { Log.i(WazeService.TAG, msg); Journal.log(msg); }
    @Override public int fps() { return fps; }
    @Override public String input(String t, int x, int y, int x2, int y2, int ms) {
        return inputHandler.input(t, x, y, x2, y2, ms);
    }

    String status() {
        synchronized (lock) {
            return "Flux ouverts : " + clients + "  —  images reçues : " + frameNo
                    + (lastJpeg != null ? "  —  dernière : " + (lastJpeg.length / 1024) + " Ko" : "")
                    + (lastError != null ? "\n" + lastError : "");
        }
    }
}
