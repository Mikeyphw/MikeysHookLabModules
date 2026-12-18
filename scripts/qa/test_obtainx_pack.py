"""Exercise the external ObtainX policy and preview boundary against isolated Android fixtures."""
import os
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from module_sources import ROOT, manifest, project
from sdk_binary import dependency

FIXTURES={
    'android/app/Activity.java':'''package android.app; import android.content.Intent; import android.content.pm.PackageManager;
public class Activity { public int started; public Intent last; public boolean refuse; private final PackageManager pm=new PackageManager();
 public PackageManager getPackageManager(){return pm;} public void startActivity(Intent i){if(refuse)throw new SecurityException();last=i;started++;} }''',
    'android/content/ActivityNotFoundException.java':'''package android.content; public class ActivityNotFoundException extends RuntimeException { private static final long serialVersionUID=1L; }''',
    'android/content/Intent.java':'''package android.content; import android.net.Uri; public class Intent {
 public static final String ACTION_VIEW="android.intent.action.VIEW", CATEGORY_BROWSABLE="android.intent.category.BROWSABLE";
 public final String action; public final Uri uri; public String category,target;
 public Intent(String a,Uri u){action=a;uri=u;} public Intent addCategory(String c){category=c;return this;}
 public Intent setPackage(String p){target=p;return this;} }''',
    'android/content/pm/PackageManager.java':'''package android.content.pm; public class PackageManager {
 public static final int MATCH_DEFAULT_ONLY=65536; public ResolveInfo resolved; public Runnable onResolve;
 public ResolveInfo resolveActivity(android.content.Intent i,int flags){if(onResolve!=null)onResolve.run();return resolved;} }''',
    'android/content/pm/ResolveInfo.java':'''package android.content.pm; public class ResolveInfo { public ActivityInfo activityInfo=new ActivityInfo(); }''',
    'android/content/pm/ActivityInfo.java':'''package android.content.pm; public class ActivityInfo { public String packageName;public boolean exported,enabled; }''',
    'android/net/Uri.java':'''package android.net; public class Uri { public final String raw; private Uri(String s){raw=s;}
 public static Uri parse(String s){return new Uri(s);} public static String encode(String s){return java.net.URLEncoder.encode(s,java.nio.charset.StandardCharsets.UTF_8);}
 public String getScheme(){return java.net.URI.create(raw).getScheme();} public String getHost(){return java.net.URI.create(raw).getHost();} }''',
}

class ObtainXPackTests(unittest.TestCase):
    def test_manifest_and_source_roster(self):
        with dependency() as (binary,lock):
            m=manifest('obtainx',binary)
            self.assertEqual([(h['id'],h['package'],h['min_version'],h['max_version']) for h in m['hooks']],
                [('droidify.obtainx.manual','com.looker.droidify',780,780),('neostore.obtainx.manual','com.machiav3lli.fdroid',1304,1304)])
            self.assertEqual(m['sdk_max'],lock['sdk_version'])
        self.assertEqual(set(project('obtainx')),{'Entrypoint.java','DroidifyHook.java','NeoStoreHook.java','NeoStoreAction.java','ObtainXBridge.java','ObtainXIds.java','SourcePolicy.java','VerboseLogs.java'})
        seed=json.loads((ROOT/'modules/obtainx/evidence/sep04-source.json').read_text())
        sources=project('obtainx')
        self.assertEqual(seed['initial_candidate_sha256'],{k:hashlib.sha256(v.encode()).hexdigest() for k,v in sources.items()})
        self.assertEqual(seed['changed_from_projection'],['DroidifyHook.java','NeoStoreHook.java','ObtainXBridge.java'])
        self.assertEqual(set(seed['projected_sha256']),set(sources))

    def test_real_policy_and_preview_bridge(self):
        with dependency() as (binary,_), tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name,data in FIXTURES.items():
                f=root/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(data)
            src=ROOT/'modules/obtainx/src';classes=root/'classes';classes.mkdir()
            sources=sorted(root.rglob('*.java'))+[src/f for f in ('SourcePolicy.java','ObtainXBridge.java','ObtainXIds.java','VerboseLogs.java')]+[ROOT/'scripts/qa/ObtainXPolicyChecks.java']
            sdk=binary/'hooklab-sdk.jar'
            subprocess.run(['javac','--release','17','-Xlint:all','-Werror','-proc:none','-sourcepath','','-classpath',str(sdk),'-d',str(classes),*map(str,sources)],check=True,timeout=60)
            output=subprocess.check_output(['java','-cp',os.pathsep.join(map(str,(classes,sdk))),'com.mikeyphw.hooklab.modules.obtainx.ObtainXPolicyChecks'],text=True,timeout=30)
            self.assertIn('OBTAINX_POLICY_AND_PREVIEW_FIXTURE_PASS',output);print(output.strip())

    def test_callback_eligibility_guards(self):
        s=project('obtainx')
        for name,method in (('DroidifyHook.java','if(!VerboseLogs.active())return;'),('NeoStoreHook.java','if(!VerboseLogs.active()){stop();return;}')):
            self.assertIn(method,s[name])
        self.assertIn('if(!VerboseLogs.active()){menu.removeItem(ITEM_ID);return true;}',s['DroidifyHook.java'])
        self.assertEqual(s['ObtainXBridge.java'].count('if(!VerboseLogs.active())return Outcome.LAUNCH_REFUSED;'),2)

if __name__=='__main__':unittest.main()
