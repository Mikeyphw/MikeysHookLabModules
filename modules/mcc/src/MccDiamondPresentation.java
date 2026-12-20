package com.mikeyphw.hooklab.modules.mcc;

import android.app.Activity;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Rect;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.accessibility.AccessibilityNodeProvider;
import android.widget.Button;
import android.widget.FrameLayout;
import java.util.ArrayDeque;
import java.util.Locale;

/** Target-side presentation; the host supplies only a navigation callback. */
public final class MccDiamondPresentation {
    private static final String MARKER = "hooklab.mcc.manual.diamond";
    private MccDiamondPresentation() { }

    private static int dp(Activity activity, int n) {
        return (int)(n * activity.getResources().getDisplayMetrics().density + .5f);
    }

    private static boolean isFlutter(Activity activity) {
        for (Class<?> cls = activity.getClass(); cls != null; cls = cls.getSuperclass()) {
            String name = cls.getName();
            if ("io.flutter.embedding.android.FlutterActivity".equals(name) ||
                    "io.flutter.embedding.android.FlutterFragmentActivity".equals(name)) return true;
        }
        return false;
    }

    private static boolean isDiamondLabel(CharSequence value) {
        if (value == null) return false;
        String label = value.toString().toLowerCase(Locale.ROOT);
        return label.contains("diamond") || label.contains("diamante") ||
               label.contains("gem") || label.contains("💎") || label.contains("♦");
    }

    private static View flutterView(View root) {
        ArrayDeque<View> queue = new ArrayDeque<>();
        queue.add(root);
        for (int seen=0; !queue.isEmpty() && seen<100; seen++) {
            View next = queue.removeFirst();
            if ("io.flutter.embedding.android.FlutterView".equals(next.getClass().getName()))
                return next;
            if (next instanceof ViewGroup) {
                ViewGroup group = (ViewGroup)next;
                for (int i=0; i<Math.min(group.getChildCount(),40); i++)
                    queue.addLast(group.getChildAt(i));
            }
        }
        return null;
    }

    /** Optional Flutter accessibility anchoring; unavailable semantics safely use fallback. */
    private static int[] diamondAnchor(FrameLayout root) {
        View flutter = flutterView(root);
        if (flutter == null) return null;
        AccessibilityNodeProvider provider = flutter.getAccessibilityNodeProvider();
        if (provider == null) return null;
        try {
            AccessibilityNodeInfo start = provider.createAccessibilityNodeInfo(
                AccessibilityNodeProvider.HOST_VIEW_ID);
            if (start == null) return null;
            ArrayDeque<AccessibilityNodeInfo> queue = new ArrayDeque<>();
            queue.add(start);
            int[] origin = new int[2];
            root.getLocationOnScreen(origin);
            Rect viewport = new Rect(0, 0, root.getWidth(), root.getHeight());
            for (int seen=0; !queue.isEmpty() && seen<140; seen++) {
                AccessibilityNodeInfo node = queue.removeFirst();
                if (isDiamondLabel(node.getText()) || isDiamondLabel(node.getContentDescription())) {
                    Rect bounds = new Rect();
                    node.getBoundsInScreen(bounds);
                    bounds.offset(-origin[0], -origin[1]);
                    if (bounds.width()>0 && bounds.height()>0 && Rect.intersects(viewport,bounds))
                        return new int[]{bounds.left,bounds.top,bounds.right,bounds.bottom};
                }
                for (int i=0; i<Math.min(node.getChildCount(),24); i++) {
                    try {
                        AccessibilityNodeInfo child = node.getChild(i);
                        if (child != null) queue.addLast(child);
                    } catch (RuntimeException ignored) { }
                }
            }
        } catch (RuntimeException ignored) { /* No semantic tree: use fallback. */ }
        return null;
    }

    private static void place(Activity activity, FrameLayout root, Button button) {
        if (!button.isAttachedToWindow() || root.getWidth()<=0 || root.getHeight()<=0) return;
        int buttonWidth = button.getWidth()>0 ? button.getWidth() : dp(activity,68);
        int buttonHeight = button.getHeight()>0 ? button.getHeight() : dp(activity,38);
        int[] xy = MccDiamondPlacement.position(root.getWidth(), root.getHeight(),
            buttonWidth, buttonHeight, dp(activity,8), dp(activity,68), diamondAnchor(root));
        FrameLayout.LayoutParams layout = (FrameLayout.LayoutParams)button.getLayoutParams();
        if (layout.leftMargin != xy[0] || layout.topMargin != xy[1] ||
                layout.gravity != (Gravity.TOP | Gravity.START)) {
            layout.gravity = Gravity.TOP | Gravity.START;
            layout.leftMargin = xy[0];
            layout.topMargin = xy[1];
            button.setLayoutParams(layout);
        }
    }

    public static boolean attach(Activity activity, Runnable openControl) {
        if (openControl == null || activity == null || activity.isFinishing() || activity.isDestroyed() ||
                !isFlutter(activity)) return false;
        View view = activity.getWindow().getDecorView();
        if (!(view instanceof FrameLayout)) return false;
        FrameLayout root = (FrameLayout)view;
        View existing = root.findViewWithTag(MARKER);
        if (existing instanceof Button) {
            Button button = (Button)existing;
            button.post(() -> place(activity,root,button));
            return false;
        }
        Button button = new Button(activity);
        button.setTag(MARKER);
        button.setText("♦ 9");
        button.setContentDescription("Open manual diamond control in HookLab");
        button.setTextSize(13f);
        button.setAllCaps(false);
        button.setMinWidth(0);
        button.setMinHeight(0);
        button.setMinimumWidth(0);
        button.setMinimumHeight(0);
        button.setTextColor(Color.WHITE);
        button.setBackgroundTintList(ColorStateList.valueOf(Color.rgb(37,66,103)));
        button.setElevation(dp(activity,4));
        root.addView(button,new FrameLayout.LayoutParams(dp(activity,68),dp(activity,38),
                Gravity.TOP | Gravity.END));
        button.setOnClickListener(v -> openControl.run());
        // Flutter semantics may arrive after the Activity is resumed. Bounded retries
        // reposition the button; no recurring watcher or foreground navigation loop.
        button.post(() -> place(activity,root,button));
        button.postDelayed(() -> place(activity,root,button),450);
        button.postDelayed(() -> place(activity,root,button),1400);
        return true;
    }

}
