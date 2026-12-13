"""Offline regression tests for V0.3."""
import math
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import openpyxl

import projects as lab
import series


class Sweep(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = lab.save(self.root, lab.DEFAULT)
        self.data = self.root / "input.csv"
        self.data.write_bytes(b"x,y,private\n1,0,a\n2,1,b\n4,3,c\n8,7,d\n16,15,e\n")
        self.args = (self.project, self.data, series.digest(self.data.read_bytes()), "x")

    def test_paired(self):
        path = series.run(*self.args, "y", "V", "1,3")
        r = lab.read(path)
        self.assertEqual(r["samples"], 3)
        self.assertEqual(r["metrics"][0]["RMSE"]["value"], 1)
        self.assertAlmostEqual(r["metrics"][1]["输出均值"]["value"], 49/9)
        for name in ["figure.png", "figure.svg", "results.json", "workbench.html"]:
            self.assertTrue((path.parent / "study" / name).is_file())
        self.assertNotIn("private", lab.brief(path)["task"])
        self.assertNotIn("private", (path.parent / "data.csv").read_text())
        self.assertNotIn("RMSE", series.moving([1,2,3], None, [{"window":1}], "")[0][0])

    def test_xlsx(self):
        path = self.root / "demo.xlsx"
        book = openpyxl.Workbook()
        book.active.append(["日期", "信号"])
        for i in range(5):
            book.active.append([datetime(2020, 1, i+1), i])
        book.save(path)
        book.close()
        raw, names, rows = series.load(path)
        with self.assertRaises(ValueError):
            series.column(rows, 0, names[0])
        run = series.run(self.project, path, series.digest(raw), names[1], "", "V", "3")
        self.assertEqual(lab.read(run)["metrics"][0]["输出均值"]["value"], 2)

    def test_invalid_values(self):
        for value in [None, "NaN", "inf", "", True, "=2*3"]:
            with self.assertRaises(ValueError):
                series.column([[value]], 0, "x")
        for text in ["0", "2", "3,3", "9", "-1"]:
            with self.assertRaises(ValueError):
                series.params(text, False, 5)
        for rows in [[{}], [{"m":{"unit":"s","value":math.nan}}],
                     [{"m":{"unit":"s","value":1}}, {"m":{"unit":"ms","value":1}}]]:
            with self.assertRaises(ValueError):
                series.validate(rows)
        self.data.write_bytes(b"x,y\n2,1")
        with self.assertRaises(ValueError):
            series.run(*self.args, "y", "V", "1")
        self.assertEqual(lab.read(lab.runs(self.project)[0])["state"], "失败")

    def test_script(self):
        code = Path(__file__).with_name("example_script.py").read_bytes()
        run = series.run(*self.args, "y", "V", '[{"scale":1},{"scale":2}]', code)
        self.assertEqual(lab.read(run)["metrics"][0]["RMSE"]["value"], 1)
        for bad in [b"raise ValueError()", b"print('{}')", b"""print('{"m":{"value":NaN,"unit":"V"}}')"""]:
            with self.assertRaises(ValueError):
                series.run(*self.args, "y", "V", "[{}]", bad)
        self.assertEqual(lab.read(run)["state"], "完成")


if __name__ == "__main__":
    unittest.main()
