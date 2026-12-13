"""Offline mutation tests, based on the v0.1 fixture."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "pom/scripts"
GOOD = ROOT / "pom/fixtures/good"
sys.path.insert(0, str(SCRIPTS))
import gate


class Measurements(unittest.TestCase):
    def test_injections(self):
        for value, unit, sentence, should_pass in [
            (12, "分钟", "单次耗时十二分钟", True),
            (12, "分钟", "单次耗时120分钟", False),
            (12, "分钟", "单次耗时十二秒", False),
            (12, "分钟", "单次耗时九分钟，样本数为12", False),
            (12, "分钟", "单次耗时九分钟，另一任务耗时12分钟", False),
            (12, "分钟", "单次耗时九分钟", False),
            (12.8, "分钟", "单次耗时十二分钟", False),
            (12.8, "分钟", "单次耗时十二点八分钟", True),
            (12, "分钟", "单次耗时 720 s。", True),
            (12, "分钟", "单次耗时 0.20 h", True),
            (12, "分钟", "单次耗时 720 ms", False),
            (12, "分钟", "单次耗时 12.5 分钟", False),
            (12, "分钟", "单次耗时 -12 分钟", False),
            (12, "分钟", "单次耗时一百一十二分钟", False),
            (0.5, "秒", "单次耗时500毫秒", True),
            (0.5, "秒", "单次耗时零秒", False),
            (12, "", "见图12及引文[12]。", False),
            (12, "%", "单次耗时下降12个百分点", False),
            (12, "%", "单次耗时下降12％", True),
            (12, "分钟", "单次耗时12分钟。\n单次耗时9分钟。", False),
        ]:
            with self.subTest(text=sentence, expected=value):
                r = dict(id="R1", name="单次耗时", value=value, unit=unit)
                self.assertEqual(not gate.check_i2([r], sentence), should_pass)

    def test_grouped_citations(self):
        self.assertEqual(gate.cite_ids("文献 [1, 3–5]"), ["1", "3", "4", "5"])


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.paper = self.d / "paper.yaml"
        shutil.copy(GOOD / "paper.yaml", self.paper)

    def execute(self, *args):
        return subprocess.run([sys.executable, *map(str, args)], cwd=self.d,
                              env=dict(os.environ, PYTHONUTF8="1"),
                              capture_output=True, encoding="utf-8")

    def pipeline(self, code, verdict, *args):
        r = self.execute(SCRIPTS / "pipeline.py", self.paper, *args)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        report = json.loads((self.d / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["verdict"], verdict)
        for ext in ["md", "html"]:
            self.assertIn(verdict, (self.d / ("report." + ext)).read_text(encoding="utf-8"))
        return report

    def test_repeat_missing_and_modes(self):
        for mode, code, expected in [("validate", 3, "INCOMPLETE"), ("validate", 3, "INCOMPLETE"),
                                     ("explore", 0, "INCOMPLETE"), ("release", 1, "BLOCK")]:
            with self.subTest(mode=mode):
                r = self.pipeline(code, expected, "--mode", mode)
                self.assertIsNone(r["draft"])
                self.assertEqual(r["coverage"]["status"], "PARTIAL")
                self.assertIn("I2", r["coverage"]["skipped"])

    def test_good_and_ambiguous(self):
        draft = self.d / "draft.md"
        shutil.copy(GOOD / "draft.md", draft)
        r = self.pipeline(0, "PASS")
        self.assertEqual(r["coverage"]["status"], "COMPLETE")
        shutil.copy(draft, self.d / "正文.md")
        self.pipeline(3, "INCOMPLETE")
        self.pipeline(0, "PASS", "--mode", "release", "--draft", draft)
        self.pipeline(2, "ERROR", "--draft", self.d / "report.md")
        self.pipeline(2, "ERROR", "--draft", self.d / "missing.md")

    def test_empty_explicit_draft(self):
        draft = self.d / "draft.md"
        draft.write_text("   ", encoding="utf-8")
        self.pipeline(2, "ERROR", "--draft", draft)

    def test_injected_and_short_circuit(self):
        draft = self.d / "draft.md"
        draft.write_text("单次耗时120分钟[1]。", encoding="utf-8")
        r = self.pipeline(1, "BLOCK")
        self.assertIn("figcheck", r["coverage"]["skipped"])
        self.assertTrue(r["findings"]["blocks"])
        r = self.pipeline(1, "BLOCK", "--no-short-circuit")
        self.assertNotIn("figcheck", r["coverage"]["skipped"])

    def test_verified_by(self):
        csv = self.d / "citations.csv"
        text = (GOOD / "paper.yaml").read_text(encoding="utf-8")
        for who, expected in [("lead", 0), ("pending", 1), ("PENDING", 1),
                              ("未核验", 1), ("", 1), ("failed", 1), ("manual_review", 1)]:
            with self.subTest(who=who):
                csv.write_text("id,verified_by\n1," + who + "\n", encoding="utf-8")
                self.paper.write_text(text.replace("verified_by: fixture", f'verified_by: "{who}"'),
                                      encoding="utf-8")
                a = self.execute(ROOT / "scripts/check.py", GOOD / "draft.md", "--type",
                                 "generic", "--citations-csv", csv)
                b = self.execute(SCRIPTS / "gate.py", self.paper, "--draft", GOOD / "draft.md")
                self.assertEqual((a.returncode, b.returncode), (expected, expected),
                                 a.stdout + a.stderr + b.stdout + b.stderr)


if __name__ == "__main__":
    unittest.main()
