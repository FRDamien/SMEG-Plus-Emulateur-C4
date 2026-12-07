package fr.smeg.mirror;

import java.awt.Color;
import java.awt.Font;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.text.SimpleDateFormat;
import java.util.Date;
import javax.imageio.ImageIO;

/**
 * Banc d'essai PC du serveur HTTP (HttpServer + Page) avec une source d'images factice :
 * une mire 800x360 (heure + barre mobile), 10 i/s, encodée seulement si un client regarde.
 * Usage : voir test-pc/run.sh  puis ouvrir http://localhost:8080/ dans un navigateur.
 */
public class TestServer implements FrameSource {
    private final Object lock = new Object();
    private byte[] last;
    private long no;
    private int clients;
    private long demandUntil;
    private final boolean jpegPage;
    private final int fps = 10;

    TestServer(boolean jpegPage) { this.jpegPage = jpegPage; }

    public static void main(String[] a) throws Exception {
        int port = a.length > 0 ? Integer.parseInt(a[0]) : 8080;
        final TestServer s = new TestServer(a.length > 1 && "jpeg".equals(a[1]));
        new HttpServer(s, port).start();
        System.out.println("Banc d'essai sur http://localhost:" + port + "/");
        int i = 0;
        while (true) {
            Thread.sleep(1000 / s.fps);
            boolean act;
            synchronized (s.lock) { act = s.clients > 0 || System.currentTimeMillis() < s.demandUntil; }
            if (!act) continue;
            byte[] jpg = s.render(i++);
            synchronized (s.lock) { s.last = jpg; s.no++; s.lock.notifyAll(); }
        }
    }

    private byte[] render(int i) throws Exception {
        int[] cr = Coords.contentRect(Integer.parseInt(ECRAN.split("x")[0]), Integer.parseInt(ECRAN.split("x")[1]));
        BufferedImage img = new BufferedImage(800, 480, BufferedImage.TYPE_INT_RGB);   // comme l'appli : 800x480, bandes noires
        Graphics2D g = img.createGraphics();
        g.setColor(new Color(20, 30, 60)); g.fillRect(cr[0], cr[1], cr[2], cr[3]);
        g.setColor(Color.ORANGE); g.fillRect(cr[0] + (i * 13) % Math.max(1, cr[2] - 60), cr[1] + cr[3] - 60, 60, 40);
        g.setColor(Color.WHITE); g.setFont(new Font("SansSerif", Font.BOLD, 48));
        g.drawString(new SimpleDateFormat("HH:mm:ss.SSS").format(new Date()), 200, 160);
        g.setFont(new Font("SansSerif", Font.PLAIN, 20));
        g.drawString("SmegMirror - banc d'essai PC - image " + i, 200, 220);
        g.dispose();
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        ImageIO.write(img, "jpg", o);
        return o.toByteArray();
    }

    public void clientEnter() { synchronized (lock) { clients++; lock.notifyAll(); } }
    public void clientLeave() { synchronized (lock) { clients--; } }
    public void snapshotDemand() { synchronized (lock) { demandUntil = System.currentTimeMillis() + 3000; } }
    public boolean hasPending() { return false; }
    public long currentFrameNo() { synchronized (lock) { return no; } }
    public Frame waitFrame(long after, long timeoutMs) {
        long end = System.currentTimeMillis() + timeoutMs;
        synchronized (lock) {
            while (no <= after || last == null) {
                long left = end - System.currentTimeMillis();
                if (left <= 0) break;
                try { lock.wait(left); } catch (InterruptedException e) { return null; }
            }
            return last == null ? null : new Frame(no, last);
        }
    }
    public boolean pageJpeg() { return jpegPage; }
    public int fps() { return fps; }

    // Écran simulé du téléphone (paysage par défaut) : -Decran=1080x2400 pour le portrait.
    static final String ECRAN = System.getProperty("ecran", "2400x1080");

    public String input(String t, int x, int y, int x2, int y2, int ms) {
        int rw = Integer.parseInt(ECRAN.split("x")[0]), rh = Integer.parseInt(ECRAN.split("x")[1]);
        String r;
        if ("back".equals(t)) r = "ok " + t;
        else if ("tap".equals(t) || "swipe".equals(t)) {
            float[] a = Coords.toScreen(x, y, rw, rh, false);
            if (a == null) r = "ignoré : bande noire";
            else if ("tap".equals(t)) r = "ok tap " + Math.round(a[0]) + "," + Math.round(a[1]);
            else {
                float[] b = Coords.toScreen(x2, y2, rw, rh, true);
                r = "ok swipe " + Math.round(a[0]) + "," + Math.round(a[1]) + " -> " + Math.round(b[0]) + "," + Math.round(b[1]) + " " + ms + " ms";
            }
        } else r = "commande inconnue";
        System.out.println(new SimpleDateFormat("HH:mm:ss").format(new Date()) + " input " + t + " (" + x + "," + y + ") écran " + ECRAN + " : " + r);
        return r;
    }
    public boolean showFps() { return Boolean.getBoolean("fps"); }
    public void log(String msg) { System.out.println(new SimpleDateFormat("HH:mm:ss").format(new Date()) + " [log] " + msg); }
}
