"""Independent compile-independent policy and real pure-Java layout regression."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'modules/mcc/src'


class MccPresentationTests(unittest.TestCase):
    def test_source_boundary(self):
        self.assertEqual({p.name for p in SRC.iterdir()},
                         {'MccDiamondPlacement.java', 'MccDiamondPresentation.java'})
        for p in SRC.iterdir():
            self.assertTrue(p.is_file() and not p.is_symlink())
            source = p.read_text()
            self.assertEqual(re.findall(r'^package ([\w.]+);', source, re.M),
                             ['com.mikeyphw.hooklab.modules.mcc'])
            for imported in re.findall(r'^import ([\w.]+);', source, re.M):
                self.assertTrue(imported.startswith(('android.', 'java.')))
            for forbidden in ('ProcessBuilder', 'Runtime.getRuntime', 'startActivity',
                              'MccRefill', 'MccControlActivity', 'Intent', 'libxposed'):
                self.assertNotIn(forbidden, source)
        presentation = (SRC / 'MccDiamondPresentation.java').read_text()
        self.assertEqual(presentation.count('openControl.run()'), 1)
        self.assertIn('setOnClickListener(v -> openControl.run())', presentation)
        self.assertIn('openControl == null', presentation)
        self.assertIn('findViewWithTag(MARKER)', presentation)

    def test_real_placement(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(['javac', '--release', '17', '-proc:none', '-d', tmp,
                            str(SRC / 'MccDiamondPlacement.java'),
                            str(ROOT / 'scripts/qa/MccPlacementChecks.java')],
                           check=True, timeout=30)
            result = subprocess.check_output(
                ['java', '-cp', tmp, 'com.mikeyphw.hooklab.modules.mcc.MccPlacementChecks'],
                text=True, timeout=15)
            self.assertIn('MCC_PLACEMENT_PASS', result)
