"""V0.6 regression checks, no model or network required."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import archive_project as archive
import projects as lab
import dsh_local


class Trial(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = lab.save(self.root, lab.DEFAULT)
        self.history = self.source / "runs" / lab.stamp()
        self.history.mkdir(parents=True)
        lab.write(self.history / "run.json", {"state":"完成", "groups":[{"window":5}]})
        self.report = self.history / "study" / "workbench.html"
        self.report.parent.mkdir()
        self.report.write_bytes(b"<p>report</p>")
        self.zip = self.root/"研究备份.zip"

    def test_duplicate_restore(self):
        archive.backup(self.source, self.zip)
        for _ in range(2):
            copy = archive.restore(self.root, self.zip)
            self.assertNotEqual(copy, self.source)
            run = lab.runs(copy)[0]
            self.assertEqual(lab.record(run)["groups"], [{"window":5}])
            self.assertEqual((run.parent/"study/workbench.html").read_bytes(), self.report.read_bytes())
        self.assertEqual(len(list(self.root.glob("*/project.json"))), 3)
        with self.assertRaises(ValueError):
            archive.backup(self.source, self.zip)

    def test_corrupt(self):
        archive.backup(self.source, self.zip)
        bad = self.root/"bad.zip"
        with ZipFile(self.zip) as src, ZipFile(bad, "w") as dst:
            for name in src.namelist():
                dst.writestr(name, b"broken" if name.endswith(".html") else src.read(name))
        with self.assertRaises(ValueError):
            archive.restore(self.root, bad)
        self.assertEqual(list(self.root.glob("*/project.json")), [self.source/"project.json"])
        self.assertEqual(self.report.read_bytes(), b"<p>report</p>")

    def test_incomplete_history(self):
        run = self.history/"run.json"
        self.report.unlink()
        self.assertEqual(lab.record(run)["state"], "报告缺失")
        run.write_bytes(b"{")
        self.assertEqual(lab.record(run)["state"], "记录异常")

    def test_offline(self):
        with patch.object(dsh_local, "CLI", self.root/"absent"), patch.object(dsh_local.subprocess, "run") as call:
            with self.assertRaises(RuntimeError):
                dsh_local.ask(dict(files=[]))
            call.assert_not_called()
            self.assertEqual(lab.record(self.history/"run.json")["state"], "完成")


if __name__ == "__main__":
    unittest.main()
