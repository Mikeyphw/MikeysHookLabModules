"""Independent ChatGPT projection, binary SDK and runtime/UI isolation checks."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
from module_sources import ROOT, manifest, project, ui_project
from sdk_binary import dependency, canonical, UI_MEMBER, verify_bytes, acquire, reviewed_lock
sys.path.insert(0,str(ROOT/'tools'))
import check
from test_sdk_binary import dex_fixture, archive, rebind

class ChatGptPackTests(unittest.TestCase):
    def test_source_manifest_and_ui_abi(self):
        with dependency() as (binary,lock):
            self.assertEqual(lock['version'],'1.1.0')
            self.assertTrue((binary/UI_MEMBER).is_file())
            value=manifest('chatgpt',binary)
            self.assertEqual([h['id'] for h in value['hooks']],['chatgpt.codeblock.copy.probe','chatgpt.codeblock.termux.handoff'])
            self.assertTrue(all(h['package']=='com.openai.chatgpt' for h in value['hooks']))
            catalog=json.loads((binary/'META-INF/hooklab/pack-catalog.json').read_text())
            self.assertEqual(catalog['packs']['chatgpt']['configuration']['schema'],2)
        sources=project('chatgpt');provider,resources=ui_project('chatgpt')
        actual={f'src/{k}':hashlib.sha256(v.encode()).hexdigest() for k,v in sources.items()}
        for p in (provider,resources,ROOT/'modules/chatgpt/manifest.json'):
            actual[p.relative_to(ROOT/'modules/chatgpt').as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(actual,json.loads((ROOT/'modules/chatgpt/evidence/sep05-source.json').read_text())['files'])
        self.assertIn('if(!VerboseLogs.active())return;',sources['ChatGptTermuxHandoff.java'])
        self.assertIn('host.reviewChatGptSettings(ChatGptConfig.defaults())',provider.read_text())

    def test_ui_abi_missing_or_rehashed_replacement_refused(self):
        lock=reviewed_lock();raw=acquire(lock);data=verify_bytes(raw,lock)
        missing=dict(data);missing.pop(UI_MEMBER);bad=archive(missing)
        with self.assertRaises(ValueError):verify_bytes(bad,rebind(bad,lock))
        changed=dict(data);changed[UI_MEMBER]=b'package invalid;';m=json.loads(changed['sdk-manifest.json']);m['files'][UI_MEMBER]={'sha256':hashlib.sha256(changed[UI_MEMBER]).hexdigest(),'size':len(changed[UI_MEMBER])};changed['sdk-manifest.json']=canonical(m);bad=archive(changed)
        with self.assertRaisesRegex(ValueError,'UI ABI source digest mismatch'):verify_bytes(bad,rebind(bad,lock))

    def test_runtime_ui_separate_receipt_and_role_refusal(self):
        with dependency() as (binary,lock),tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);identity={'source_sha':'a'*40,'source_tree':'b'*40}
            runtime=b'Lcom/mikeyphw/hooklab/modules/chatgpt/Entrypoint;';ui=b'Lcom/mikeyphw/hooklab/moduleui/chatgpt/Provider;'
            (out/'classes.dex').write_bytes(dex_fixture([runtime]));(out/'ui.dex').write_bytes(dex_fixture([ui]));(out/'ui-resources.json').write_bytes(ui_project('chatgpt')[1].read_bytes());(out/'manifest.json').write_text(json.dumps(manifest('chatgpt',binary),sort_keys=True,separators=(',',':')))
            def bind(): (out/'receipt.json').write_bytes(canonical(check.receipt(out,lock,identity,'chatgpt')))
            bind(); check.verify_materialized(out,binary,lock,identity,'chatgpt')
            for forbidden in (runtime,b'Lcom/mikeyphw/hooklab/packs/ModuleUiProvider;',b'Lcom/mikeyphw/hooklab/sdk/ChatGptConfig;',b'Landroid/view/View;'):
                (out/'ui.dex').write_bytes(dex_fixture([ui,forbidden]));bind()
                with self.subTest(forbidden=forbidden),self.assertRaises(ValueError):check.verify_materialized(out,binary,lock,identity,'chatgpt')
            (out/'ui.dex').write_bytes(dex_fixture([ui]));(out/'ui-resources.json').write_bytes(b'{}');bind()
            with self.assertRaisesRegex(ValueError,'UI resources differ'):check.verify_materialized(out,binary,lock,identity,'chatgpt')

    def test_actual_debounce_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=ROOT/'modules/chatgpt/src/TermuxOfferGate.java';out=Path(tmp)
            subprocess.run(['javac','--release','17','-d',str(out),str(src),str(ROOT/'scripts/qa/ChatGptOfferChecks.java')],check=True,timeout=60)
            output=subprocess.check_output(['java','-cp',str(out),'com.mikeyphw.hooklab.modules.chatgpt.ChatGptOfferChecks'],text=True,timeout=20)
            self.assertIn('CHATGPT_OFFER_FIXTURE_PASS 9',output)

if __name__=='__main__':unittest.main()
