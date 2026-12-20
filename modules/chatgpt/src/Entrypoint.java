package com.mikeyphw.hooklab.modules.chatgpt;
import com.mikeyphw.hooklab.sdk.HookSdk;
import com.mikeyphw.hooklab.sdk.PackHookContext;
import com.mikeyphw.hooklab.sdk.PackHookApi;
/** Independent reviewed migration of the same built-in implementation sources. */
public final class Entrypoint implements HookSdk.Entrypoint {
    @Override public void install(HookSdk.Context context)throws Exception {
        if(((context.settings.enabled("chatgpt.codeblock.copy.probe")?1:0) + (context.settings.enabled("chatgpt.codeblock.termux.handoff")?1:0))!=1)throw new IllegalArgumentException("exactly one eligible hook required");
        PackHookContext host=context.packHost();
        VerboseLogs.bind(host.framework(PackHookApi.class));
        context.diagnostics.record(HookSdk.Event.INSTALL_STARTED);
        int selected=0;
        if(context.settings.enabled("chatgpt.codeblock.copy.probe")){selected++; ChatGptCodeProbe.install(host);}
        if(context.settings.enabled("chatgpt.codeblock.termux.handoff")){selected++; ChatGptTermuxHandoff.install(host);}
        if(selected!=1)throw new IllegalArgumentException("hook roster mismatch");
        context.diagnostics.record(HookSdk.Event.INSTALL_COMPLETED);
    }
}
