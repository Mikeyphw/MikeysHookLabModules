package com.mikeyphw.hooklab.modules.obtainx;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import com.mikeyphw.hooklab.sdk.PackHookApi;
import java.lang.reflect.Executable;

/** Actual independent module policy, action bridge and revocation gate; Android fixtures are synthetic. */
public final class ObtainXPolicyChecks {
    private static int checks;
    private static final String APP="com.example.demo";
    private static void check(boolean value,String name){if(!value)throw new AssertionError(name);checks++;}
    private static SourcePolicy.Snapshot ready(String repository,String source){return SourcePolicy.ready(APP,APP,APP,3L,3L,repository,"",source);}
    private static final class Api implements PackHookApi {
        boolean eligible=true;
        @Override public boolean active(){return eligible;}
        @Override public Builder hook(Executable e){throw new AssertionError("unexpected hook");}
        @Override public void log(int p,String t,String m){throw new AssertionError("unexpected diagnostic");}
        @Override public void verbose(String e){throw new AssertionError("unexpected diagnostic");}
    }
    public static void main(String[] args){
        SourcePolicy.Snapshot fd=ready("https://f-droid.org/repo",null);
        check(fd!=null&&fd.preferredUrl.equals("https://f-droid.org/packages/"+APP)&&fd.overrideSource==null,"F-Droid mapping");
        check(SourcePolicy.prepare(fd,APP).contains("\"additionalSettings\":\"{}\""),"seed settings");
        SourcePolicy.Snapshot izzy=ready("https://apt.izzysoft.de/fdroid/repo","https://unsupported.example/app");
        check(izzy!=null&&"IzzyOnDroid".equals(izzy.overrideSource)&&izzy.preferredUrl.endsWith("/"+APP),"Izzy adapter");
        check(SourcePolicy.prepare(izzy,APP).contains("\"overrideSource\":\"IzzyOnDroid\""),"Izzy seed");
        SourcePolicy.Snapshot custom=ready("https://example.org/fdroid/repo/index.xml",null);
        check(custom!=null&&"FDroidRepo".equals(custom.overrideSource)&&custom.preferredUrl.equals("https://example.org/fdroid/repo?appId="+APP),"custom repository");
        check(SourcePolicy.prepare(custom,APP).contains("appIdOrName"),"custom seed");
        check(ready("https://f-droid.org/repo","https://github.com/example/project").preferredUrl.equals("https://github.com/example/project"),"upstream preferred");
        check(ready("https://f-droid.org/repo","https://github.com/example/project/issues").equals(ready("https://f-droid.org/repo","https://github.com/example/project/issues")),"snapshot stable");
        check(ready("https://f-droid.org/repo","https://github.com/example/project/issues").preferredUrl.equals(fd.preferredUrl),"unsafe upstream falls back");
        check(SourcePolicy.ready(APP,APP,APP,1L,1L,"https://f-droid.org/repo","token",null)==null,"credential refused");
        check(SourcePolicy.ready(APP,"com.example.other",APP,1L,1L,"https://f-droid.org/repo","",null)==null,"identity mismatch");
        check(SourcePolicy.ready(APP,APP,APP,1L,2L,"https://f-droid.org/repo","",null)==null,"repository mismatch");
        for(String invalid:new String[]{"http://f-droid.org/repo","https://user:secret@example.org/repo","https://f-droid.org/archive/repo","https://apt.izzysoft.de/fdroid/repo?token=a","https://f-droid.org:8443/repo","https://example.org/repo/%2e%2e/private"})
            check(ready(invalid,null)==null,"unsafe repository");
        check(SourcePolicy.prepare(fd,"com.other.app")==null&&!SourcePolicy.same(fd,izzy)&&SourcePolicy.same(fd,fd),"changed route/source");
        String ascii="com.example_app.demo_2";
        check(SourcePolicy.ready(ascii,ascii,ascii,3L,3L,"https://f-droid.org/repo","",null).preferredUrl.endsWith("/"+ascii),"API29-safe package");
        check(!SourcePolicy.packageId("com.example%0A.other"),"encoded package refused");
        check(SourcePolicy.quote("a\"b\\c\n").equals("\"a\\\"b\\\\c\\n\""),"JSON quoting");

        Api api=new Api();VerboseLogs.bind(api);
        Activity a=new Activity();PackageManager pm=a.getPackageManager();
        check(ObtainXBridge.launch(a,fd,"com.other.app")==ObtainXBridge.Outcome.UNSAFE_SOURCE&&a.started==0,"stale route no launch");
        check(ObtainXBridge.launch(a,fd,APP)==ObtainXBridge.Outcome.OBTAINX_UNAVAILABLE&&a.started==0,"unresolved no launch");
        pm.resolved=new ResolveInfo();pm.resolved.activityInfo.packageName="com.example.foreign";pm.resolved.activityInfo.enabled=true;pm.resolved.activityInfo.exported=true;
        check(ObtainXBridge.launch(a,fd,APP)==ObtainXBridge.Outcome.OBTAINX_UNAVAILABLE&&a.started==0,"foreign receiver refused");
        pm.resolved.activityInfo.packageName=ObtainXIds.OBTAIN_X;pm.resolved.activityInfo.exported=false;
        check(ObtainXBridge.launch(a,fd,APP)==ObtainXBridge.Outcome.OBTAINX_UNAVAILABLE&&a.started==0,"unexported receiver refused");
        pm.resolved.activityInfo.exported=true;pm.resolved.activityInfo.enabled=false;
        check(ObtainXBridge.launch(a,fd,APP)==ObtainXBridge.Outcome.OBTAINX_UNAVAILABLE&&a.started==0,"disabled receiver refused");
        pm.resolved.activityInfo.enabled=true;
        check(ObtainXBridge.launch(a,fd,APP)==ObtainXBridge.Outcome.DISPATCHED_FOR_PREVIEW&&a.started==1,"valid explicit preview");
        check(a.last.action.equals(Intent.ACTION_VIEW)&&a.last.category.equals(Intent.CATEGORY_BROWSABLE)&&a.last.target.equals(ObtainXIds.OBTAIN_X)&&a.last.uri.raw.startsWith("obtainium://app/"),"explicit intent boundary");
        api.eligible=false;
        check(ObtainXBridge.launch(a,fd,APP)==ObtainXBridge.Outcome.LAUNCH_REFUSED&&a.started==1,"revoked before resolution");
        api.eligible=true;pm.onResolve=()->api.eligible=false;
        check(ObtainXBridge.launch(a,fd,APP)==ObtainXBridge.Outcome.LAUNCH_REFUSED&&a.started==1,"revoked during resolution");
        api.eligible=true;pm.onResolve=null;a.refuse=true;
        check(ObtainXBridge.launch(a,fd,APP)==ObtainXBridge.Outcome.LAUNCH_REFUSED&&a.started==1,"platform refusal");
        System.out.println("OBTAINX_POLICY_AND_PREVIEW_FIXTURE_PASS checks="+checks);
    }
}
