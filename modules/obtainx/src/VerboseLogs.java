package com.mikeyphw.hooklab.modules.obtainx;
import com.mikeyphw.hooklab.sdk.PackHookApi;
final class VerboseLogs {
    enum Event { DROID_ATTACH_ATTEMPT,DROID_HOOK_INSTALLED,DROID_PREVIEW_REFUSED,DROID_PREVIEW_REQUESTED,DROID_SOURCE_REFUSED,DROID_TAP,DROID_TOOLBAR_ADDED,DROID_TOOLBAR_MISSING,NEO_HOOK_INSTALLED,NEO_PAGE_READY,NEO_PAGE_WAITING,NEO_POLL_REFUSED,NEO_PREVIEW_REFUSED,NEO_PREVIEW_REQUESTED,NEO_TAP,NEO_TAP_REFUSED }
    private static volatile PackHookApi api;
    static void bind(PackHookApi value){api=value;}
    static void emit(Event event){PackHookApi p=api;if(p!=null)p.verbose(event.name());}
    static boolean active(){PackHookApi p=api;return p!=null&&p.active();}
}
