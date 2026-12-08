package com.mikeyphw.hooklab.modules.merlin;

import java.util.HashMap;
import java.util.Map;
import java.util.Set;

/** Bounded, in-memory observations of one recording. Times are monotonic foreground
 * observations, not acoustic event timestamps. Never persists bird data. */
final class DetectionTracker {
    static final int MAX_SPECIES = 4096;
    private static final long INTERVAL_MS = 5000;
    private final Map<String, Long> seen = new HashMap<>();
    private Object session;
    private boolean seeded, saturated;
    private int pending;
    private long start = -1, lastFrame = -1, lastNotice, pendingFirst = -1, noticeFirst = -1;

    void reset() {
        seen.clear(); session = null; saturated = false;
        start = -1; lastFrame = -1; lastNotice = 0; suspend();
    }

    /** An unobserved gap invalidates queued notices, not the recording's identity history. */
    void suspend() { seeded = false; pending = 0; pendingFirst = -1; noticeFirst = -1; }

    long firstObservedMillis(String id) { return seen.getOrDefault(id, -1L); }
    long noticeFirstObservedMillis() { return noticeFirst; }

    /** Invalid or incomplete frames do not create notices. First valid frame after a gap is a baseline. */
    int observe(Object key, boolean recording, boolean paused, Set<String> ids, long now) {
        noticeFirst = -1;
        if (!recording && !paused) { reset(); return 0; }
        if (key == null || ids == null || ids.size() > MAX_SPECIES || now < 0) { suspend(); return 0; }
        for (String id : ids) {
            if (id == null || id.isEmpty() || id.length() > 256) { suspend(); return 0; }
        }
        if (!key.equals(session)) { reset(); session = key; }
        if (now < lastFrame) { suspend(); return 0; }
        lastFrame = now;
        if (paused) { suspend(); return 0; }
        if (saturated) return 0;
        if (start < 0) start = now;
        long elapsed = now - start;
        for (String id : ids) {
            if (seen.containsKey(id)) continue;
            if (seen.size() == MAX_SPECIES) {
                seen.clear(); saturated = true; suspend(); return 0;
            }
            seen.put(id, elapsed);
            if (seeded) {
                if (pending == 0) pendingFirst = elapsed;
                pending++;
            }
        }
        if (!seeded) { seeded = true; lastNotice = now; return 0; }
        if (pending == 0 || now - lastNotice < INTERVAL_MS) return 0;
        int result = pending;
        noticeFirst = pendingFirst;
        pending = 0; pendingFirst = -1; lastNotice = now;
        return result;
    }

    static String noticeText(int count, long elapsedMillis) {
        if (count <= 0 || elapsedMillis < 0) throw new IllegalArgumentException("Invalid detection notice");
        long seconds = elapsedMillis / 1000;
        String time = String.format(java.util.Locale.ROOT, "%02d:%02d:%02d", seconds / 3600, seconds / 60 % 60, seconds % 60);
        return "Sound ID: " + count + " newly detected species"
                + " · first observed +" + time;
    }
}
