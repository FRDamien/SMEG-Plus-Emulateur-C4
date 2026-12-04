package fr.smeg.mirror;

/**
 * Géométrie image <-> écran, sans dépendance Android (testée sur PC : test-pc/CoordsTest.java).
 *
 * L'image servie fait toujours IMG_W x IMG_H (800x480, l'écran du SMEG). La capture y est réduite
 * en gardant le ratio de l'écran réel, puis centrée sur fond noir (bandes noires haut/bas ou
 * gauche/droite). MirrorService utilise captureSize() pour la capture ET pour le tactile : les deux
 * calculs sont ainsi forcément identiques.
 */
final class Coords {
    static final int IMG_W = 800, IMG_H = 480;

    private Coords() {}

    /** Taille de la capture {w, h} pour un écran réel rw x rh (pair, ratio conservé, jamais agrandie). */
    static int[] captureSize(int rw, int rh) {
        float s = Math.min(1f, Math.min(IMG_W / (float) rw, IMG_H / (float) rh));
        int w = Math.max(2, Math.round(rw * s) & ~1);
        int h = Math.max(2, Math.round(rh * s) & ~1);
        return new int[]{w, h};
    }

    /** Rectangle utile de l'image {ox, oy, w, h} (hors bandes noires). */
    static int[] contentRect(int rw, int rh) {
        int[] c = captureSize(rw, rh);
        return new int[]{(IMG_W - c[0]) / 2, (IMG_H - c[1]) / 2, c[0], c[1]};
    }

    /**
     * Point de l'image 800x480 -> point de l'écran réel (rotation courante : rw x rh tels que
     * renvoyés par getRealSize au moment du geste).
     * @param clamp false : null si le point tombe dans une bande noire ; true : ramené au bord
     *              de la zone utile (fin d'un glissé qui sort de l'image).
     */
    static float[] toScreen(float ix, float iy, int rw, int rh, boolean clamp) {
        int[] r = contentRect(rw, rh);
        float lx = ix - r[0], ly = iy - r[1];
        if (lx < 0 || ly < 0 || lx >= r[2] || ly >= r[3]) {
            if (!clamp) return null;
            lx = Math.max(0, Math.min(r[2] - 1, lx));
            ly = Math.max(0, Math.min(r[3] - 1, ly));
        }
        float x = (lx + 0.5f) * rw / r[2];
        float y = (ly + 0.5f) * rh / r[3];
        return new float[]{Math.min(rw - 1, x), Math.min(rh - 1, y)};
    }
}
