import android.app.Activity;
import android.os.Looper;
import android.os.SystemClock;
import android.widget.Toast;
import com.mikeyphw.hooklab.modules.merlin.Entrypoint;
import com.mikeyphw.hooklab.runtime.pack.PackHookTransaction;
import com.mikeyphw.hooklab.sdk.HookSdk;
import com.mikeyphw.hooklab.sdk.PackHookApi;
import java.lang.reflect.Executable;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

/** Production entrypoint and transaction exercised against a synthetic host, not Android/ART acceptance. */
public final class MerlinHookChecks {
    private static final String ID="merlin.soundid.new_species", TARGET="com.labs.merlinbirdid.app", PREFIX="hooklab.ext."+ID+".";
    private static int checks;
    private static void check(boolean ok,String message){if(!ok)throw new AssertionError(message);checks++;}
    private static final class Backend implements PackHookTransaction.Backend {
        final Map<String,PackHookApi.Callback> callbacks=new LinkedHashMap<>();int failures,removed;
        public boolean permits(Executable e){return e.getDeclaringClass()==Activity.class||e.getDeclaringClass()==esa.class;}
        public PackHookTransaction.Handle install(Executable e,String id,PackHookApi.Callback c){callbacks.put(id,c);return ()->removed++;}
        public void log(int priority,String tag,String message){throw new AssertionError("Unexpected logging");}
        public void verbose(String event){throw new AssertionError("Unexpected logging");}
        public void failed(String category){failures++;}
    }
    private static HookSdk.Context context(String pkg,long version,boolean enabled,ClassLoader loader,PackHookApi api){return new HookSdk.Context(pkg,pkg,version,"a".repeat(64),loader,new HookSdk.Settings(Map.of(ID,enabled)),event->{},(hook,marker)->{throw new AssertionError("Unexpected probe");},new Object(),api);}
    private static final class Chain implements PackHookApi.Chain {
        final Object receiver,state;int calls;RuntimeException failure;
        Chain(Object receiver,Object state){this.receiver=receiver;this.state=state;}
        public Object getThisObject(){return receiver;}
        public Object getArg(int n){if(n!=0)throw new AssertionError("Unexpected argument");return state;}
        public Object proceed(){calls++;if(failure!=null)throw failure;return "original";}
        public Object proceed(Object[] args){throw new AssertionError("Host arguments modified");}
    }
    private static void invoke(Backend b,String method,Object receiver,Object state)throws Throwable{
        Chain c=new Chain(receiver,state);check("original".equals(b.callbacks.get(PREFIX+method).intercept(c))&&c.calls==1,"host result preserved: "+method);
    }
    private static void refused(Backend b,PackHookTransaction t,HookSdk.Context c)throws Exception{
        try{new Entrypoint().install(c);throw new AssertionError("Invalid identity admitted");}catch(IllegalArgumentException|ClassNotFoundException expected){check(b.callbacks.isEmpty()&&!t.active(),"refusal before registration");}
    }
    public static void main(String[] args)throws Throwable{
        Backend b=new Backend();AtomicBoolean active=new AtomicBoolean(true);PackHookTransaction t=new PackHookTransaction(ID,b,active::get);ClassLoader loader=MerlinHookChecks.class.getClassLoader();
        refused(b,t,context(TARGET,4030275,true,loader,t));refused(b,t,context(TARGET,4030277,true,loader,t));refused(b,t,context("com.example.foreign",4030276,true,loader,t));refused(b,t,context(TARGET,4030276,false,loader,t));
        refused(b,t,context(TARGET,4030276,true,new ClassLoader(null){},t));
        new Entrypoint().install(context(TARGET,4030276,true,loader,t));
        check(b.callbacks.keySet().equals(java.util.Set.of(PREFIX+"resume",PREFIX+"pause",PREFIX+"render")),"exact transaction roster");
        Activity activity=new Activity();fsa state=new fsa();state.a=true;state.i=List.of(new cyg("private-a"));state.j=new j$.time.LocalDateTime();
        invoke(b,"resume",activity,null);invoke(b,"render",null,state);check(Toast.shown==0,"uncommitted pass-through");t.commit();
        invoke(b,"render",null,state);check(Toast.shown==0,"no foreground session");
        invoke(b,"resume",activity,null);invoke(b,"render",null,state);check(Toast.shown==0,"baseline");
        state.i=List.of(new cyg("private-a"),new cyg("private-b"));SystemClock.now=1000;invoke(b,"render",null,state);check(Toast.shown==0,"rate limit");
        SystemClock.now=5000;invoke(b,"render",null,state);check(Toast.shown==1&&Toast.last.equals("Sound ID: 1 newly detected species · first observed +00:00:01"),"count-only notice");
        SystemClock.now=10000;invoke(b,"render",null,state);check(Toast.shown==1,"deduplicate");
        state.b=true;invoke(b,"render",null,state);check(Toast.cancelled==1,"pause cancels notice");
        state.b=false;state.i=List.of(new cyg("private-c"));invoke(b,"render",null,state);check(Toast.shown==1,"resume baseline");
        state.i=List.of(new cyg("private-c"),new cyg("private-d"));SystemClock.now=15000;Looper.main=false;invoke(b,"render",null,state);check(Toast.shown==1,"background thread pass-through");Looper.main=true;
        invoke(b,"render",null,state);check(Toast.shown==2,"foreground render");activity.focused=false;invoke(b,"render",null,state);check(Toast.cancelled==2,"focus loss cancels");
        activity.focused=true;invoke(b,"render",null,state);check(Toast.shown==2,"focus regain baseline");
        state.i=List.of(new cyg("private-a"),new cyg("private-c"));SystemClock.now=20000;invoke(b,"render",null,state);check(Toast.shown==2,"same-session reappearance after focus gap suppressed");
        state.j=null;invoke(b,"render",null,state);check(Toast.shown==2,"missing session refused");state.j=new j$.time.LocalDateTime();invoke(b,"render",null,state);check(Toast.shown==2,"new valid session baseline");invoke(b,"pause",activity,null);SystemClock.now=30000;state.i=List.of(new cyg("private-e"));invoke(b,"render",null,state);check(Toast.shown==2,"no paused output");
        invoke(b,"resume",activity,null);invoke(b,"render",null,state);active.set(false);SystemClock.now=35000;state.i=List.of(new cyg("private-f"));invoke(b,"render",null,state);check(Toast.shown==2,"revocation pass-through");active.set(true);
        Chain hostFailure=new Chain(null,state);hostFailure.failure=new IllegalStateException("host original");try{b.callbacks.get(PREFIX+"render").intercept(hostFailure);throw new AssertionError("Host failure suppressed");}catch(IllegalStateException e){check(e==hostFailure.failure&&hostFailure.calls==1&&t.active()&&b.failures==0,"preserve original exception");}
        t.rollback();check(!t.active()&&b.removed==3,"all hook handles removed");System.out.println("MERLIN_HOOK_FIXTURE_PASS checks="+checks);
    }
}
