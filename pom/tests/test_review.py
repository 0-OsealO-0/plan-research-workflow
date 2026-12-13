from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from experiment import compare


def entry(value, unit="ms", claims=(), locations=()):
    return {"value": value, "unit": unit,
            "claims": list(claims), "locations": list(locations)}


class CompareTests(unittest.TestCase):
    def test_added_and_removed(self):
        before = {"gone": entry(2, claims=["old"], locations=["x"])}
        after = {"new": entry(3, claims=["new"], locations=["y"])}
        self.assertEqual(compare(before, after), [
            {"id": "gone", "kind": "removed", "delta": None, "claims": ["old"], "locations": ["x"]},
            {"id": "new", "kind": "added", "delta": None, "claims": ["new"], "locations": ["y"]},
        ])

    def test_unit_priority(self):
        before = {"m": entry(1, "s", ["a"], ["x"])}
        after = {"m": entry(1000, "ms", ["b"], ["y"])}
        self.assertEqual(compare(before, after), [
            {"id": "m", "kind": "unit", "delta": None, "claims": ["a", "b"], "locations": ["x", "y"]},
        ])

    def test_negative_values(self):
        before = {"m": entry(-5)}
        after = {"m": entry(-2)}
        self.assertEqual(compare(before, after), [
            {"id": "m", "kind": "changed", "delta": 3, "claims": [], "locations": []},
        ])

    def test_no_metric_change(self):
        before = {"m": entry(1, claims=["a"], locations=["x"])}
        after = {"m": entry(1, claims=["b"], locations=["y"])}
        self.assertEqual(compare(before, after), [])

    def test_union_of_claims_and_locations(self):
        before = {"m": entry(1, claims=["b", "a", "a"], locations=["z", "y"])}
        after = {"m": entry(2, claims=["c", "a"], locations=["y", "x"])}
        self.assertEqual(compare(before, after), [
            {"id": "m", "kind": "changed", "delta": 1,
             "claims": ["a", "b", "c"], "locations": ["x", "y", "z"]},
        ])

    def test_sorted_by_id(self):
        before = {"c": entry(1), "a": entry(1), "b": entry(1)}
        after = {"b": entry(2), "c": entry(2), "a": entry(2)}
        self.assertEqual([change["id"] for change in compare(before, after)],
                         ["a", "b", "c"])


class ReplayTests(unittest.TestCase):
    def test_replay_and_impact(self):
        import json
        import shutil
        import subprocess
        import tempfile

        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "case"
            shutil.copytree(root / "fixtures/experiment", work)
            def replay(name, expected, *extra):
                proc = subprocess.run([sys.executable, "-X", "utf8", root / "scripts/experiment.py",
                                       "paper.yaml", "--out", name, *extra], cwd=work,
                                      capture_output=True, encoding="utf-8")
                self.assertEqual(proc.returncode, expected, proc.stderr)
                if expected != 2:
                    return json.loads((work / name / "snapshot.json").read_bytes())

            command = ["--run", "measure.py", "--input", "samples.txt"]
            first = replay("first", 0, *command)
            self.assertEqual(first["seed"], 20260101)
            self.assertEqual(len(first["files"]), 2)
            replay("first", 2, *command)
            replay("invalid", 2, "--run", "../outside.py", "--input", "samples.txt")
            (work / "samples.txt").write_bytes(b"10 18")
            second = replay("second", 1, *command, "--baseline", "first/snapshot.json")
            self.assertEqual(second["changes"], [dict(id="R1", kind="changed", delta=2,
                                                        claims=["C1"], locations=["§3.1", "图2"])])
            again = replay("again", 1, "--metrics", "second/metrics.json",
                           "--baseline", "second/snapshot.json")
            self.assertFalse(again["changes"])
            self.assertEqual(again["paper_changes"], second["changes"])
            self.assertIn("图2", (work / "second/impact.md").read_text(encoding="utf-8"))
            self.assertNotIn("__DATA__", (work / "second/index.html").read_text(encoding="utf-8"))
            self.assertEqual((work / "samples.txt").read_bytes(), b"10 18")


if __name__ == "__main__":
    unittest.main()
