package fr.smeg.mirror;

/**
 * Ce dont le serveur HTTP a besoin. Interface sans dépendance Android : HttpServer peut ainsi
 * être testé sur PC avec une source d'images factice (voir test-pc/).
 */
interface FrameSource {
    final class Frame {
        final long no;
        final byte[] jpeg;
        Frame(long no, byte[] jpeg) { this.no = no; this.jpeg = jpeg; }
    }

    /** Un flux MJPEG s'ouvre / se ferme (l'encodage ne tourne que s'il y a des clients). */
    void clientEnter();
    void clientLeave();
    /** Une requête /snapshot.jpg arrive : garder l'encodeur actif quelques secondes. */
    void snapshotDemand();
    /** Une image plus récente que la dernière encodée attend (encodage imminent). */
    boolean hasPending();
    long currentFrameNo();
    /** Attend une image de numéro > after ; à l'expiration renvoie la dernière connue ; null si arrêt. */
    Frame waitFrame(long after, long timeoutMs);
    /** Page « / » en mode JPEG (repli) par défaut au lieu de MJPEG. */
    boolean pageJpeg();
    /** Compteur d'images par seconde affiché dans un coin de la page (case de l'appli, décochée par défaut). */
    boolean showFps();
    /** Journal (connexions, coupures, commandes tactiles) : logcat sur Android, console sur PC. */
    void log(String msg);
    int fps();
    /**
     * Commande tactile /input. t = tap | swipe | back ; x, y, x2, y2 dans le
     * repère de l'image 800x480 ; ms = durée du glissé. Renvoie un compte rendu lisible.
     */
    String input(String t, int x, int y, int x2, int y2, int ms);
}
