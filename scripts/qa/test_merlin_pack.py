"""Source-bound detection-state checks; no claim of live third-party runtime acceptance."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from module_sources import ROOT, manifest, project
from sdk_binary import dependency


class MerlinPackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ctx=dependency()
        cls.binary,cls.lock=ctx.__enter__()
        cls.addClassCleanup(ctx.__exit__,None,None,None)


    def test_manifest(self):
        m = manifest('merlin',self.binary)
        self.assertEqual(m['hooks'], [{'id': 'merlin.soundid.new_species', 'package': 'com.labs.merlinbirdid.app', 'min_version': 4030276, 'max_version': 4030276}])
        self.assertEqual(m['entrypoint'], 'com.mikeyphw.hooklab.modules.merlin.Entrypoint')
        sources = project('merlin')
        self.assertEqual(set(sources), {'DetectionTracker.java', 'Entrypoint.java', 'MerlinDetectionNotice.java'})
        for name, source in sources.items():
            self.assertEqual(source, (ROOT / 'modules/merlin/src' / name).read_text())

    def test_exact_render_contract(self):
        evidence=json.loads((ROOT/'modules/merlin/evidence/merlin-4030276.json').read_text())
        self.assertEqual(evidence['apk_sha256'],'b0f962dad499d7a642c9855c28d95de12533a2c96239a89203dd3b8fc57325a8')
        render=next(row for row in evidence['method_evidence'] if row['class']=='Lesa;' and row['name']=='b')
        java=(ROOT/'modules/merlin/src/MerlinDetectionNotice.java').read_text()
        names=re.search(r'String\[\] names = \{([^}]+)\}',java).group(1)
        descriptor='('+''.join('L'+name+';' for name in re.findall(r'"([^"]+)"',names))+'I)V'
        self.assertEqual(descriptor,render['descriptor'])
        self.assertIn('params[names.length] = int.class;',java)

    def test_session_observation_contract(self):
        policy = json.loads((ROOT / "modules/merlin/evidence/mfk01a-observation-policy.json").read_text())
        self.assertEqual(policy["time_origin"], "first_valid_foreground_observation")
        self.assertEqual(policy["clock"], "elapsedRealtime")
        self.assertFalse(policy["persists_species"])
        self.assertFalse(policy["acoustic_event_timestamp"])

    def test_detection_state(self):
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(['javac', '--release', '17', '-Xlint:all', '-Werror', '-d', td, str(ROOT/'modules/merlin/src/DetectionTracker.java'), str(ROOT/'scripts/qa/MerlinDetectionChecks.java')], check=True, timeout=30)
            subprocess.run(['java', '-cp', td, 'com.mikeyphw.hooklab.modules.merlin.MerlinDetectionChecks'], check=True, timeout=30)

    def test_real_entrypoint_and_transaction(self):
        # These Android and Merlin types are deliberately synthetic. This exercises
        # actual pack registration and callback logic without claiming device/ART proof.
        evidence = json.loads((ROOT / 'modules/merlin/evidence/merlin-4030276.json').read_text())
        render = next(row for row in evidence['method_evidence'] if row['class'] == 'Lesa;' and row['name'] == 'b')
        types = re.findall(r'L([^;]+);', render['descriptor'])
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fixtures = {
                'android/app/Activity.java': 'package android.app; public class Activity { public boolean focused=true; public boolean isFinishing(){return false;} public boolean isDestroyed(){return false;} public boolean hasWindowFocus(){return focused;} protected void onPostResume(){} protected void onPause(){} }',
                'android/os/Looper.java': 'package android.os; public class Looper { public static boolean main=true; private static final Looper LOOP=new Looper(); public static Looper getMainLooper(){return LOOP;} public static Looper myLooper(){return main?LOOP:null;} }',
                'android/os/SystemClock.java': 'package android.os; public class SystemClock { public static long now; public static long elapsedRealtime(){return now;} }',
                'android/widget/Toast.java': 'package android.widget; public class Toast { public static final int LENGTH_SHORT=0; public static int shown,cancelled; public static String last; private String text; public static Toast makeText(android.app.Activity a,CharSequence s,int time){Toast t=new Toast();t.text=s.toString();return t;} public void show(){shown++;last=text;} public void cancel(){cancelled++;} }',
                'j$/time/LocalDateTime.java': 'package j$.time; public class LocalDateTime {}',
                'fsa.java': 'public class fsa { public boolean a,b; public java.util.List<cyg> i; public j$.time.LocalDateTime j; }',
                'cyg.java': 'public class cyg { public ie1 b; public cyg(String s){b=new ie1(s);} }',
                'ie1.java': 'public class ie1 { public String b; public ie1(String s){b=s;} }',
            }
            for name in set(types) - {'fsa'}:
                fixtures[name + '.java'] = f'public class {name} {{}}'
            args = ','.join(f'{name} a{i}' for i, name in enumerate(types))
            fixtures['esa.java'] = f'public class esa {{ public static void b({args},int mask){{}} }}'
            for name, source in fixtures.items():
                file = base / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(source, encoding='utf-8')
            classes = base / 'classes'
            classes.mkdir()
            sources = sorted(base.rglob('*.java')) + sorted(ROOT.glob('modules/merlin/src/*.java')) + [ROOT/'scripts/qa/MerlinHookChecks.java']
            import os
            sdk_jar=self.binary/'hooklab-sdk.jar'
            testkit=self.binary/'hooklab-jvm-testkit.jar'
            subprocess.run(['javac','--release','17','-Xlint:all','-Werror','-proc:none','-sourcepath','',
                            '-classpath',os.pathsep.join(map(str,(sdk_jar,testkit))),'-d',str(classes),*map(str,sources)],check=True,timeout=60)
            out=subprocess.check_output(['java','-cp',os.pathsep.join(map(str,(classes,sdk_jar,testkit,self.binary))),
                                         'MerlinHookChecks'],text=True,timeout=30)
            self.assertIn('MERLIN_HOOK_FIXTURE_PASS',out)
            print(out.strip())
