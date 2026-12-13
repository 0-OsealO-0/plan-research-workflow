"""Offline mutation tests, based on the v0.1 fixture."""
import hashlib
import json
import yaml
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

    def experiment(self):
        shutil.copy(GOOD / "draft.md", self.d / "draft.md")
        doc = yaml.safe_load(self.paper.read_text(encoding="utf-8"))
        claim = doc["claims"][0]
        claim["support"] = "experiment"
        claim["evidence"]["results"] = ["R1"]
        (self.d / "raw.txt").write_bytes(b"10 14")
        script = self.d / "mean.py"
        script.write_text(
            "import json, statistics, pathlib\n"
            "values = map(int, pathlib.Path('raw.txt').read_text().split())\n"
            "print(json.dumps({'R1': {'value': statistics.mean(values), 'unit': '分钟'}}))",
            encoding="utf-8")
        output = self.d / "metrics.json"
        for _ in range(2):
            run = self.execute(script)
            self.assertEqual(run.returncode, 0, run.stderr)
            if output.exists():
                self.assertEqual(output.read_bytes(), run.stdout.encode())
            output.write_bytes(run.stdout.encode())
        source = doc["results"][0]["source"]
        for field, file in [("file", "raw.txt"), ("script", "mean.py"), ("metrics", "metrics.json")]:
            source[field] = file
            key = "sha256" if field == "file" else field + "_sha256"
            source[key] = hashlib.sha256((self.d / file).read_bytes()).hexdigest()
        self.paper.write_text(yaml.safe_dump(doc), encoding="utf-8")
        return doc

    def test_evidence_pipeline(self):
        doc = self.experiment()
        (self.d / "notes.txt").write_bytes(b"unrelated")
        r = self.pipeline(0, "PASS", "--evidence", "--mode", "release")
        row = r["findings"]["evidence"]["R1"]
        self.assertEqual(row["claims"], ["C1"])
        self.assertEqual(row["locations"], ["§3"])
        del doc["results"][0]["source"]["sha256"]
        self.paper.write_text(yaml.safe_dump(doc), encoding="utf-8")
        self.pipeline(3, "INCOMPLETE", "--evidence")
        self.pipeline(1, "BLOCK", "--evidence", "--mode", "release")
        (self.d / "mean.py").unlink()
        r = self.pipeline(1, "BLOCK", "--evidence")
        self.assertIn("mean.py", str(r["findings"]["blocks"]))

    def test_evidence_changes(self):
        doc = self.experiment()
        result = doc["results"][0]
        source = result["source"]

        def blocks():
            return [item[2] for item in gate.audit(doc, self.d)[0] if item[0] == "block"]

        result["value"] = 13
        self.assertEqual(blocks(), ["R1"])
        result["value"] = 12
        refs = doc["claims"][0]["evidence"]["results"]
        refs.append("R9")
        self.assertEqual(blocks(), ["C1"])
        refs.pop()
        source["file"] = "../outside"
        self.assertEqual(blocks(), ["R1"])
        source["file"] = "raw.txt"
        doc["results"].append(dict(result, id="R2", locations=["图2"]))
        refs.append("R2")
        output = self.d / "metrics.json"
        values = json.loads(output.read_bytes())
        values["R2"] = values["R1"]
        output.write_bytes(json.dumps(values).encode())
        source["metrics_sha256"] = hashlib.sha256(output.read_bytes()).hexdigest()
        self.assertEqual(blocks(), [])
        (self.d / "raw.txt").write_bytes(b"11 22")
        self.assertEqual(blocks(), ["R1", "R2"])
        issues, rows = gate.audit(doc, self.d)
        self.assertEqual(rows["R2"]["locations"], ["图2"])
        self.assertIn("C1", str(issues))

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
