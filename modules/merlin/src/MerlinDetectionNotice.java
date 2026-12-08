package com.mikeyphw.hooklab.modules.merlin;

import android.app.Activity;
import android.os.Looper;
import android.os.SystemClock;
import android.widget.Toast;
import com.mikeyphw.hooklab.sdk.PackHookApi;
import com.mikeyphw.hooklab.sdk.PackHookContext;
import java.lang.ref.WeakReference;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Read-only, exact-version Sound ID UI observation. No extra recording or model inference. */
final class MerlinDetectionNotice {
    private final DetectionTracker tracker = new DetectionTracker();
    private final PackHookApi api;
    private final Field recording, paused, birds, date, bird, identity;
    private WeakReference<Activity> foreground = new WeakReference<>(null);
    private Toast notice;

    private MerlinDetectionNotice(PackHookApi api, ClassLoader loader) throws ReflectiveOperationException {
        this.api = api;
        Class<?> state = Class.forName("fsa", false, loader);
        Class<?> taxon = Class.forName("cyg", false, loader);
        Class<?> birdData = Class.forName("ie1", false, loader);
        recording = field(state, "a", boolean.class);
        paused = field(state, "b", boolean.class);
        birds = field(state, "i", List.class);
        date = field(state, "j", Class.forName("j$.time.LocalDateTime", false, loader));
        bird = field(taxon, "b", birdData);
        identity = field(birdData, "b", String.class);
    }
    private static Field field(Class<?> owner, String name, Class<?> type) throws ReflectiveOperationException {
        Field f = owner.getDeclaredField(name);
        if (f.getType() != type || Modifier.isStatic(f.getModifiers())) throw new NoSuchFieldException("Merlin field contract refused");
        f.setAccessible(true); return f;
    }
    static void install(PackHookContext host) throws Exception {
        PackHookApi api = host.framework(PackHookApi.class);
        ClassLoader cl = host.classLoader;
        MerlinDetectionNotice receiver = new MerlinDetectionNotice(api, cl);
        // Exact statically inspected Compose live recording method, never a guessed overload.
        String[] names = {"fsa","tx6","boe","gsa$o","gsa$p","yf7","yf7","yf7","yf7","yf7","yf7","og7","yf7","yf7","ag7","yf7","yf7","yf7","yf7","yf7","yf7","yf7","yf7","yf7","gf3"};
        Class<?>[] params = new Class<?>[names.length + 1];
        for (int i = 0; i < names.length; i++) params[i] = Class.forName(names[i], false, cl);
        params[names.length] = int.class;
        Method render = Class.forName("esa", false, cl).getDeclaredMethod("b", params);
        if (render.getReturnType() != void.class || !Modifier.isStatic(render.getModifiers())) throw new NoSuchMethodException("Merlin render contract refused");
        api.hook(Activity.class.getDeclaredMethod("onPostResume")).setId("hooklab.ext.merlin.soundid.new_species.resume").setExceptionMode(PackHookApi.ExceptionMode.PROTECTIVE).intercept(chain -> {
            Object result = chain.proceed();
            if (api.active() && chain.getThisObject() instanceof Activity && Looper.myLooper() == Looper.getMainLooper()) {
                receiver.suspendForeground(); receiver.foreground = new WeakReference<>((Activity)chain.getThisObject());
            }
            return result;
        });
        api.hook(Activity.class.getDeclaredMethod("onPause")).setId("hooklab.ext.merlin.soundid.new_species.pause").setExceptionMode(PackHookApi.ExceptionMode.PROTECTIVE).intercept(chain -> {
            if (Looper.myLooper() == Looper.getMainLooper() && receiver.foreground.get() == chain.getThisObject()) receiver.suspendForeground();
            return chain.proceed();
        });
        api.hook(render).setId("hooklab.ext.merlin.soundid.new_species.render").setExceptionMode(PackHookApi.ExceptionMode.PROTECTIVE).intercept(chain -> {
            Object result = chain.proceed(); // Do not suppress or replace host failures.
            if (Looper.myLooper() == Looper.getMainLooper()) receiver.observe(chain.getArg(0));
            return result;
        });
    }
    private void suspendForeground() {
        foreground.clear(); suspendObservation();
    }
    private void suspendObservation() {
        tracker.suspend(); cancelNotice();
    }
    private void cancelNotice() {
        if (notice != null) { notice.cancel(); notice = null; }
    }
    private void resetObservation() {
        tracker.reset(); cancelNotice();
    }
    private void observe(Object state) throws ReflectiveOperationException {
        Activity activity = foreground.get();
        if (!api.active()) { resetObservation(); return; }
        if (activity == null || activity.isFinishing() || activity.isDestroyed() || !activity.hasWindowFocus()) { suspendObservation(); return; }
        if (state == null) { suspendObservation(); return; }
        boolean running = recording.getBoolean(state), isPaused = paused.getBoolean(state);
        if (!running && !isPaused) { resetObservation(); return; }
        Object key = date.get(state);
        if (key == null) { suspendObservation(); return; }
        if (!running || isPaused) { cancelNotice(); tracker.observe(key, running, isPaused, Set.of(), SystemClock.elapsedRealtime()); return; }
        Object value = birds.get(state);
        if (!(value instanceof List<?>)) { suspendObservation(); return; }
        List<?> entries = (List<?>) value;
        if (entries.size() > DetectionTracker.MAX_SPECIES) { suspendObservation(); return; }
        Set<String> ids = new HashSet<>();
        for (Object entry : entries) {
            if (entry == null) { suspendObservation(); return; }
            Object data = bird.get(entry);
            String id = data == null ? null : (String)identity.get(data);
            if (id == null || id.isEmpty() || id.length() > 256) { suspendObservation(); return; }
            ids.add(id);
        }
        int count = tracker.observe(key, true, false, ids, SystemClock.elapsedRealtime());
        if (!api.active()) { resetObservation(); return; }
        if (!activity.hasWindowFocus()) { suspendObservation(); return; }
        if (count > 0) {
            if (notice != null) notice.cancel();
            notice = Toast.makeText(activity, DetectionTracker.noticeText(count, tracker.noticeFirstObservedMillis()), Toast.LENGTH_SHORT);
            notice.show();
        }
    }
}
