package fr.smeg.mirror;

import java.io.File;
import java.io.FileOutputStream;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/**
 * Journal horodaté gardé dans un fichier (le tampon logcat du téléphone ne tient que quelques
 * minutes) : on peut le relire après un essai en voiture par
 *   adb pull /sdcard/Android/data/fr.smeg.mirror/files/journal.txt
 * 512 Ko au plus ; l'ancien est gardé en journal.txt.1. Sans init() (tests PC, VdMain) : rien.
 */
final class Journal {
    private static final long MAX = 512 * 1024;
    private static File file;
    private static final SimpleDateFormat FMT = new SimpleDateFormat("dd/MM HH:mm:ss.SSS ", Locale.ROOT);

    private Journal() {}

    static synchronized void init(File f) { file = f; }

    static synchronized void log(String msg) {
        if (file == null) return;
        try {
            if (file.length() > MAX) {
                File old = new File(file.getPath() + ".1");
                old.delete();
                file.renameTo(old);
            }
            FileOutputStream o = new FileOutputStream(file, true);
            try { o.write((FMT.format(new Date()) + msg + "\n").getBytes("UTF-8")); } finally { o.close(); }
        } catch (Exception ignored) {}
    }
}
