package com.mikeyphw.hooklab.modules.chatgpt;
import com.mikeyphw.hooklab.sdk.PackHookApi;
final class VerboseLogs {
    enum Event { UNUSED }
    private static volatile PackHookApi api;
    static void bind(PackHookApi value){api=value;}
    static void emit(Event event){PackHookApi p=api;if(p!=null)p.verbose(event.name());}
    static boolean active(){PackHookApi p=api;return p!=null&&p.active();}
}
