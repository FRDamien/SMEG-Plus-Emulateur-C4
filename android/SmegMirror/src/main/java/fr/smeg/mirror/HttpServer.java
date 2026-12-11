package fr.smeg.mirror;

import java.io.BufferedInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Serveur HTTP/1.0 minimal fait main. Pas de PIN, pas de HTTPS, pas d'authentification.
 * Écoute sur 0.0.0.0. Un thread par connexion (32 au plus).
 *
 *   /               page HTML (flux MJPEG dans une <img>, repli automatique en mode JPEG)
 *   /?mode=jpeg     page HTML qui recharge /snapshot.jpg en boucle (JavaScript ES3)
 *   /?mode=mjpeg    page HTML MJPEG sans repli automatique
 *   /stream.mjpg    multipart/x-mixed-replace d'images JPEG
 *   /snapshot.jpg   une image JPEG (?wait=1 : attend une image différente de la précédente envoyée
 *                   à la même adresse IP, 5 s au plus, pour ne pas renvoyer un écran figé en boucle)
 *   /input          commande tactile : ?t=tap&x=&y=  ?t=swipe&x=&y=&x2=&y2=&ms=  ?t=back
 *                   (repère de l'image 800x480) ; réponse GIF 1x1, ou texte avec &debug=1
 *   /stats.js       smegStats(fps, flux) : images/s réellement envoyées au SMEG (3 dernières s) et
 *                   1 si un flux MJPEG de cette adresse est ouvert, sinon 0 (chargé par <script> :
 *                   compteur affiché + chien de garde de la page, sans XHR)
 *   /stats          même chose en texte
 *
 * FPS mesurés : on compte les images NOUVELLES réellement écrites sur la socket. Le tampon d'envoi
 * est réduit (64 Ko, 2-3 images) : si le SMEG décode moins vite, l'écriture bloque et le compte
 * suit son rythme réel d'affichage, pas celui de l'encodeur.
 * Un nouveau flux venant d'une adresse ferme le précédent de la même adresse (connexion morte
 * après une coupure du partage Bluetooth, sinon bloquée jusqu'au délai TCP).
 *
 * Aucune dépendance Android : testable sur PC (voir test-pc/).
 */
final class HttpServer {
    static final String BOUNDARY = "smegframe";
    private static final int MAX_CONN = 32;

    private final FrameSource src;
    private final ServerSocket ss;
    private final AtomicInteger conns = new AtomicInteger();
    private final Map<String, Long> lastSentByIp = new HashMap<String, Long>();
    private final Map<String, Socket> streamByIp = new HashMap<String, Socket>();
    private final long[] sentTimes = new long[512];
    private int sentIdx;
    private long sentTotal;
    private volatile boolean running = true;

    HttpServer(FrameSource src, int port) throws IOException {
        this.src = src;
        ss = new ServerSocket();
        ss.setReuseAddress(true);
        ss.bind(new InetSocketAddress(InetAddress.getByName("0.0.0.0"), port), 16);
    }

    void start() {
        Thread t = new Thread(new Runnable() { public void run() { acceptLoop(); } }, "http-accept");
        t.setDaemon(true);
        t.start();
    }

    void close() {
        running = false;
        try { ss.close(); } catch (IOException ignored) {}
    }

    private void acceptLoop() {
        while (running) {
            final Socket c;
            try { c = ss.accept(); } catch (IOException e) { if (running) continue; else return; }
            if (conns.incrementAndGet() > MAX_CONN) {
                conns.decrementAndGet();
                closeQuietly(c);
                continue;
            }
            Thread t = new Thread(new Runnable() {
                public void run() {
                    try { handle(c); } catch (Exception ignored) {
                    } finally { conns.decrementAndGet(); closeQuietly(c); }
                }
            }, "http-client");
            t.setDaemon(true);
            t.start();
        }
    }

    private static void closeQuietly(Socket c) { try { c.close(); } catch (IOException ignored) {} }

    // ------------------------------------------------------------------ requête

    /**
     * Connexion persistante (HTTP/1.1 keep-alive), DÉSACTIVÉE : essai QEMU du 07/12, le navigateur du
     * SMEG demande « keep-alive » mais ferme quand même la connexion après chaque image (aucun gain),
     * et la page mettait parfois 16 s à finir de charger (écran noir). Le code reste pour d'autres clients.
     */
    static final boolean KEEP_ALIVE = false;

    /** Après chaque chargement de la page, les en-têtes des 3 premières demandes d'image vont au journal. */
    private volatile int hdrLog, closeLog;

    private static final ThreadLocal<boolean[]> KEEP = new ThreadLocal<boolean[]>() {
        @Override protected boolean[] initialValue() { return new boolean[1]; }
    };

    private void handle(Socket c) throws IOException {
        c.setSoTimeout(15000);
        c.setTcpNoDelay(true);
        InputStream in = new BufferedInputStream(c.getInputStream());
        OutputStream out = c.getOutputStream();
        String ip = c.getInetAddress() == null ? "?" : c.getInetAddress().getHostAddress();
        synchronized (snapLock) { newConns++; }
        int served = 0;
        String why = "le client a fermé ou ne garde pas la connexion";
        try {
            while (running && served < 10000 && handleOne(c, in, out, ip)) served++;
        } catch (java.net.SocketTimeoutException e) {
            why = "inactive 15 s";
        } catch (IOException e) {
            why = "erreur : " + e.getMessage();
            throw e;
        } finally {
            KEEP.get()[0] = false;
            if (closeLog > 0) { closeLog--; src.log("connexion de " + ip + " terminée après " + (served + 1) + " requête(s) : " + why); }
        }
    }

    /** Traite une requête ; renvoie true si la connexion peut servir la suivante. */
    private boolean handleOne(Socket c, InputStream in, OutputStream out, String ip) throws IOException {
        String line = readLine(in);
        if (line != null && line.length() == 0) line = readLine(in);   // ligne vide résiduelle entre deux requêtes
        if (line == null) return false;
        String h, ua = "", conn = "";   // en-têtes : User-Agent et Connection
        int n = 0;
        while ((h = readLine(in)) != null && h.length() > 0 && ++n < 100) {
            if (h.regionMatches(true, 0, "User-Agent:", 0, 11)) ua = h.substring(11).trim();
            else if (h.regionMatches(true, 0, "Connection:", 0, 11)) conn = h.substring(11).trim().toLowerCase(java.util.Locale.ROOT);
        }

        String[] parts = line.split(" ");
        boolean http11 = parts.length > 2 && parts[2].endsWith("/1.1");
        boolean keep = KEEP_ALIVE && (http11 ? !conn.contains("close") : conn.contains("keep-alive"));
        KEEP.get()[0] = keep;
        if (parts.length < 2) { KEEP.get()[0] = false; simple(out, 400, "text/plain", "Bad Request"); return false; }
        boolean head = "HEAD".equals(parts[0]);
        if (!head && !"GET".equals(parts[0])) { KEEP.get()[0] = false; simple(out, 405, "text/plain", "Method Not Allowed"); return false; }
        String target = parts[1];
        String path = target, query = "";
        int q = target.indexOf('?');
        if (q >= 0) { path = target.substring(0, q); query = target.substring(q + 1); }
        Map<String, String> params = parseQuery(query);

        if ("/".equals(path) || "/index.html".equals(path)) {
            String mode = params.get("mode");
            // Navigateur du SMEG (QtWebKit 4.x) : il n'affiche pas le MJPEG. Le mode auto le faisait
            // basculer sur /?mode=jpeg au bout de 6 s, et ce changement d'adresse fait recharger la
            // page par le SMEG toutes les 30 s (essai QEMU du 07/12) : on sert directement le JPEG.
            // User-Agent du SMEG (relevé en QEMU) : modèle jamais rempli « Mozilla/5.0 (%Platform%; ...) AppleWebKit/%WebKitVersion% ».
            // Vrai SMEG (voiture, 08/12) : « Mozilla/5.0 (QtEmbedded;U;VxWorks;fr-FR) AppleWebKit/527+(KHTML, like
            // Windows CE; IEMobile 6.12)Qt/4.5.2 » : non reconnu avant -> 6 à 9 s perdues en MJPEG à chaque ouverture.
            boolean smeg = ua.contains("%Platform%") || ua.contains("%WebKitVersion%") || ua.contains("QtWebKit")
                    || ua.contains("VxWorks") || ua.contains("QtEmbedded") || ua.contains("Qt/4.");
            if (mode == null) mode = src.pageJpeg() || smeg ? "jpeg" : "auto";
            src.log("page « / » (mode " + mode + ") demandée par " + ip + " [" + ua + "]");
            hdrLog = 3;
            closeLog = 6;
            // La page elle-même en HTTP/1.0 sans connexion gardée (comme avant le 07/12) : seules les images en profitent.
            keep = false; KEEP.get()[0] = false;
            byte[] page = Page.html(mode, src.fps(), src.showFps()).getBytes("UTF-8");
            send(out, 200, "text/html; charset=utf-8", head ? null : page, page.length);
        } else if ("/stream.mjpg".equals(path)) {
            KEEP.get()[0] = false;
            if (head) { send(out, 200, "multipart/x-mixed-replace; boundary=" + BOUNDARY, null, -1); return false; }
            stream(c, out, ip);
            return false;
        } else if ("/stats.js".equals(path)) {
            boolean mine;
            synchronized (streamByIp) { mine = streamByIp.containsKey(ip); }
            simple(out, 200, "text/javascript",
                    "smegStats(" + String.format(java.util.Locale.ROOT, "%.1f", fps()) + "," + (mine ? 1 : 0) + ");");
        } else if ("/stats".equals(path)) {
            simple(out, 200, "text/plain", stats() + "\n");
        } else if ("/snapshot.jpg".equals(path)) {
            if (hdrLog > 0) { hdrLog--; src.log("requête image : « " + line + " », Connection: « " + conn + " » -> "
                    + (keep ? "connexion gardée" : "connexion fermée")); }
            snapshot(out, ip, "1".equals(params.get("wait")), head);
        } else if ("/frame.raw".equals(path)) {
            // Mode RAW (réglage « Format » de l'appli) : RGB565 gros-boutiste, lu par le Pi pour la voie GPU du SMEG.
            snapshot(out, ip, "1".equals(params.get("wait")), head, "application/octet-stream");
        } else if ("/input".equals(path)) {
            String r = src.input(params.get("t") == null ? "" : params.get("t"),
                    num(params, "x"), num(params, "y"), num(params, "x2"), num(params, "y2"), num(params, "ms"));
            // Réponse : GIF 1x1 (la page envoie par new Image().src) ; ?debug=1 : compte rendu texte.
            if ("1".equals(params.get("debug"))) simple(out, 200, "text/plain", r);
            else send(out, 200, "image/gif", head ? null : GIF_1X1, GIF_1X1.length);
        } else {
            simple(out, 404, "text/plain", "Not Found");
        }
        return keep;
    }

    private void snapshot(OutputStream out, String ip, boolean waitNew, boolean head) throws IOException {
        snapshot(out, ip, waitNew, head, "image/jpeg");
    }

    private void snapshot(OutputStream out, String ip, boolean waitNew, boolean head, String type) throws IOException {
        long t0 = System.currentTimeMillis();
        noteGap(t0, ip);
        src.snapshotDemand();
        long cur = src.currentFrameNo();
        Long prev;
        synchronized (lastSentByIp) { prev = lastSentByIp.get(ip); }
        FrameSource.Frame f;
        if (waitNew) {
            // La page garde deux demandes en route : chaque image est RÉSERVÉE pour l'adresse avant
            // l'envoi, et la demande suivante attend une image plus récente (pas deux fois la même).
            long end = t0 + 5000;
            while (true) {
                Long p;
                synchronized (lastSentByIp) { p = lastSentByIp.get(ip); }
                long after = p == null ? 0 : p;
                if (src.currentFrameNo() > after && !src.hasPending()) f = src.waitFrame(-1, 0);
                else f = waitWithDemand(after, Math.max(1, end - System.currentTimeMillis()));
                boolean taken = false;
                synchronized (lastSentByIp) {
                    Long q = lastSentByIp.get(ip);
                    if (f != null && (q == null || f.no > q)) {
                        if (lastSentByIp.size() > 64) lastSentByIp.clear();
                        lastSentByIp.put(ip, f.no);
                        taken = true;
                    }
                }
                if (taken || System.currentTimeMillis() >= end) break;
            }
        } else if (cur == 0 || src.hasPending()) {
            f = waitWithDemand(cur, 1500);           // une image plus récente est en cours d'encodage
        } else {
            f = src.waitFrame(-1, 0);                // la dernière image est à jour
        }
        if (f == null) { simple(out, 503, "text/plain", "Pas encore d'image"); return; }
        boolean fresh = prev == null || f.no > prev;
        if (!waitNew) synchronized (lastSentByIp) {
            if (lastSentByIp.size() > 64) lastSentByIp.clear();
            lastSentByIp.put(ip, f.no);
        }
        long t1 = System.currentTimeMillis();
        send(out, 200, type, head ? null : f.jpeg, f.jpeg.length);
        if (!head && fresh) recordSent();
        if (!head) noteSent(f.jpeg.length, t1 - t0, System.currentTimeMillis() - t1);
    }

    // ------------------------------------------------------------------ journal des images (essais en voiture)

    private final Object snapLock = new Object();
    private long lastSnapEnd, sumStart, nSnap, sumBytes, sumWait, sumSend, maxSend, newConns, sumGap, nGap;

    /** Trou de plus de 2,5 s entre deux demandes d'image : le SMEG ne demande plus rien (écran noir ?). */
    private void noteGap(long now, String ip) {
        long gap;
        synchronized (snapLock) { gap = lastSnapEnd > 0 ? now - lastSnapEnd : 0; }
        if (gap > 2500) src.log("aucune image demandée par " + ip + " pendant " + gap / 100 / 10.0 + " s");
        else if (gap > 0) synchronized (snapLock) { sumGap += gap; nGap++; }
    }

    /** Bilan toutes les 30 s : images/s, taille moyenne, débit, attente d'une image neuve, durée d'envoi. */
    private void noteSent(int bytes, long waitMs, long sendMs) {
        String line = null;
        synchronized (snapLock) {
            long now = System.currentTimeMillis();
            lastSnapEnd = now;
            if (sumStart == 0) sumStart = now;
            nSnap++; sumBytes += bytes; sumWait += waitMs; sumSend += sendMs;
            if (sendMs > maxSend) maxSend = sendMs;
            long dt = now - sumStart;
            if (dt >= 30000) {
                line = String.format(java.util.Locale.ROOT,
                        "bilan %d s : %.2f i/s, %d Ko/image, %.1f Ko/s, attente image %d ms, envoi %d ms (max %d), "
                        + "fin d'envoi -> demande suivante %d ms, connexions neuves %d",
                        dt / 1000, nSnap * 1000.0 / dt, sumBytes / nSnap / 1024, sumBytes / 1.024 / dt,
                        sumWait / nSnap, sumSend / nSnap, maxSend, nGap > 0 ? sumGap / nGap : -1, newConns);
                sumStart = now; nSnap = 0; sumBytes = 0; sumWait = 0; sumSend = 0; maxSend = 0;
                newConns = 0; sumGap = 0; nGap = 0;
            }
        }
        if (line != null) src.log(line);
    }

    // ------------------------------------------------------------------ mesure des FPS

    private void recordSent() {
        synchronized (sentTimes) {
            sentTimes[sentIdx] = System.currentTimeMillis();
            sentIdx = (sentIdx + 1) % sentTimes.length;
            sentTotal++;
        }
    }

    /** Images nouvelles envoyées par seconde, moyenne des 3 dernières secondes. */
    double fps() {
        long lim = System.currentTimeMillis() - 3000;
        int n = 0;
        synchronized (sentTimes) { for (long t : sentTimes) if (t > lim) n++; }
        return n / 3.0;
    }

    /** Ligne d'état pour l'appli : FPS réels vers le SMEG, flux ouverts, total envoyé. */
    String stats() {
        int streams;
        synchronized (streamByIp) { streams = streamByIp.size(); }
        long total;
        synchronized (sentTimes) { total = sentTotal; }
        return String.format(java.util.Locale.ROOT,
                "SMEG : %.1f i/s affichées  —  flux ouverts : %d  —  images envoyées : %d", fps(), streams, total);
    }

    /** waitFrame en maintenant la demande active (sinon l'encodeur s'endort au bout de 3 s). */
    private FrameSource.Frame waitWithDemand(long after, long timeoutMs) {
        long end = System.currentTimeMillis() + timeoutMs;
        FrameSource.Frame f = null;
        while (running) {
            long left = end - System.currentTimeMillis();
            if (left <= 0) break;
            f = src.waitFrame(after, Math.min(left, 1000));
            if (f != null && f.no > after) return f;
            src.snapshotDemand();
        }
        return f != null ? f : src.waitFrame(-1, 0);
    }

    /**
     * Flux MJPEG. La frontière est écrite APRÈS chaque image : certains navigateurs n'affichent une
     * partie qu'une fois la frontière suivante reçue ; une image figée est renvoyée une fois après 250 ms, puis
     * toutes les 10 s (maintien de la connexion). Un client lent ne ralentit que lui-même : il reçoit
     * toujours la dernière image disponible.
     */
    private void stream(Socket c, OutputStream out, String ip) throws IOException {
        c.setSoTimeout(0);
        c.setKeepAlive(true);
        try { c.setSendBufferSize(64 * 1024); } catch (Exception ignored) {}
        Socket old;
        synchronized (streamByIp) { old = streamByIp.put(ip, c); }
        if (old != null && old != c) { src.log("flux précédent de " + ip + " fermé (remplacé)"); closeQuietly(old); }
        long t0 = System.currentTimeMillis(), sent = 0;
        String cause = "fin normale";
        src.log("flux MJPEG ouvert par " + ip);
        String hdr = "HTTP/1.0 200 OK\r\n"
                + "Content-Type: multipart/x-mixed-replace; boundary=" + BOUNDARY + "\r\n"
                + "Cache-Control: no-cache, no-store, must-revalidate\r\n"
                + "Pragma: no-cache\r\nExpires: 0\r\nConnection: close\r\n\r\n"
                + "--" + BOUNDARY + "\r\n";
        out.write(hdr.getBytes("ISO-8859-1"));
        out.flush();
        src.clientEnter();
        try {
            long last = -1;
            boolean dup = true;
            while (running) {
                // Chromium (et probablement d'autres) n'affiche une partie qu'à l'arrivée de la
                // suivante : si l'écran ne bouge plus, la même image est renvoyée une fois après 250 ms.
                FrameSource.Frame f = src.waitFrame(last, dup ? 10000 : 250);
                if (f == null) {
                    if (!running) break;
                    continue;                         // pas encore d'image
                }
                dup = (f.no == last);                 // renvoi (poussée ou maintien de connexion)
                last = f.no;
                String ph = "Content-Type: image/jpeg\r\nContent-Length: " + f.jpeg.length + "\r\n\r\n";
                out.write(ph.getBytes("ISO-8859-1"));
                out.write(f.jpeg);
                out.write(("\r\n--" + BOUNDARY + "\r\n").getBytes("ISO-8859-1"));
                out.flush();
                if (!dup) { recordSent(); sent++; }
            }
        } catch (IOException e) {
            cause = String.valueOf(e.getMessage());
            throw e;
        } finally {
            src.clientLeave();
            synchronized (streamByIp) { if (streamByIp.get(ip) == c) streamByIp.remove(ip); }
            src.log("flux MJPEG de " + ip + " fermé après " + (System.currentTimeMillis() - t0) / 1000 + " s, "
                    + sent + " images (" + cause + ")");
        }
    }

    // ------------------------------------------------------------------ outils

    private static void simple(OutputStream out, int code, String type, String body) throws IOException {
        byte[] b = body.getBytes("UTF-8");
        send(out, code, type + "; charset=utf-8", b, b.length);
    }

    private static void send(OutputStream out, int code, String type, byte[] body, int len) throws IOException {
        StringBuilder sb = new StringBuilder();
        boolean keep = KEEP.get()[0];
        sb.append(keep ? "HTTP/1.1 " : "HTTP/1.0 ").append(code).append(' ').append(reason(code)).append("\r\n");
        sb.append("Content-Type: ").append(type).append("\r\n");
        if (len >= 0) sb.append("Content-Length: ").append(len).append("\r\n");
        sb.append("Cache-Control: no-cache, no-store, must-revalidate\r\nPragma: no-cache\r\nExpires: 0\r\n");
        sb.append(keep ? "Connection: keep-alive\r\n\r\n" : "Connection: close\r\n\r\n");
        out.write(sb.toString().getBytes("ISO-8859-1"));
        if (body != null) out.write(body);
        out.flush();
    }

    private static String reason(int code) {
        switch (code) {
            case 200: return "OK";
            case 400: return "Bad Request";
            case 404: return "Not Found";
            case 405: return "Method Not Allowed";
            case 503: return "Service Unavailable";
            default: return "Status";
        }
    }

    /** Lit une ligne terminée par LF (CR retiré), 4 Ko au plus. null en fin de flux. */
    private static String readLine(InputStream in) throws IOException {
        StringBuilder sb = new StringBuilder();
        int b;
        while ((b = in.read()) != -1) {
            if (b == '\n') break;
            if (b != '\r' && sb.length() < 4096) sb.append((char) b);
        }
        if (b == -1 && sb.length() == 0) return null;
        return sb.toString();
    }

    /** GIF transparent 1x1 (43 octets). */
    static final byte[] GIF_1X1 = {
        'G', 'I', 'F', '8', '9', 'a', 1, 0, 1, 0, (byte) 0x80, 0, 0, 0, 0, 0, (byte) 0xff, (byte) 0xff, (byte) 0xff,
        '!', (byte) 0xf9, 4, 1, 0, 0, 0, 0, ',', 0, 0, 0, 0, 1, 0, 1, 0, 0, 2, 2, 'D', 1, 0, ';'
    };

    private static int num(Map<String, String> m, String k) {
        try { return (int) Math.round(Double.parseDouble(m.get(k))); } catch (Exception e) { return 0; }
    }

    private static Map<String, String> parseQuery(String q) {
        Map<String, String> m = new HashMap<String, String>();
        for (String kv : q.split("&")) {
            if (kv.length() == 0) continue;
            int e = kv.indexOf('=');
            if (e < 0) m.put(kv, "");
            else m.put(kv.substring(0, e), kv.substring(e + 1));
        }
        return m;
    }
}
