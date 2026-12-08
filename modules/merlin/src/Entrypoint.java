package com.mikeyphw.hooklab.modules.merlin;

import com.mikeyphw.hooklab.sdk.HookSdk;

/** Independent external pack; no executable built-in fallback. */
public final class Entrypoint implements HookSdk.Entrypoint {
    @Override public void install(HookSdk.Context context) throws Exception {
        if (!"com.labs.merlinbirdid.app".equals(context.packageName) || !context.packageName.equals(context.processName)
                || context.version != 4030276L || !context.settings.enabled("merlin.soundid.new_species"))
            throw new IllegalArgumentException("Merlin host identity refused");
        context.diagnostics.record(HookSdk.Event.INSTALL_STARTED);
        MerlinDetectionNotice.install(context.packHost());
        context.diagnostics.record(HookSdk.Event.INSTALL_COMPLETED);
    }
}
