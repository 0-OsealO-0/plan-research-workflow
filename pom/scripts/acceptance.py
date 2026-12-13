# -*- coding: utf-8 -*-
"""acceptance.py — repo 内一条命令验收 pom 子包。

用法: python pom/scripts/acceptance.py [--json out.json]
覆盖: 冒烟 / 一致性 / bench / 文档一致性 / doctor / pipeline(good fixture) / migrate(fixture) / schema
退出码: 0 全 PASS, 1 有 FAIL, 2 环境错误。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PY = sys.executable
ROOT = Path(__file__).resolve().parents[1]          # pom/
SCRIPTS = ROOT / "scripts"
GOOD = ROOT / "fixtures" / "good"
MIG = ROOT / "fixtures" / "migrate"


def run(args):
    p = subprocess.run([PY, *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8"))
    return p.returncode, p.stdout + p.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="pom-accept-") as tmp:
        rows = checks(Path(tmp))
    all_ok = all(row["pass"] for row in rows)
    print(f"{'case':<18}{'exit':>6}{'expect':>8}  result")
    for r in rows:
        print(f"{r['name']:<18}{r['exit']:>6}{r['expect']:>8}  {'PASS' if r['pass'] else 'FAIL'}")
    print(f"\n== acceptance: {'PASS' if all_ok else 'FAIL'} ({sum(r['pass'] for r in rows)}/{len(rows)} cases)")

    if a.json:
        jp = Path(a.json)
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps({"pass": all_ok, "cases": rows}, ensure_ascii=False, indent=2),
                      encoding="utf-8", newline="\n")
    return 0 if all_ok else 1


def checks(tmp):
    rows = []

    def case(name, args, validate=None):
        code, out = run(args)
        try:
            ok = code == 0 and (validate is None or bool(validate(out)))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            ok = False
            out += str(exc)
        rows.append({"name": name, "exit": code, "expect": 0, "pass": ok})
        if not ok:
            print(f"{name} failed exit or output checks: {out[-1200:]}", file=sys.stderr)

    def reports_ok(_):
        report = json.loads((tmp / "report.json").read_text(encoding="utf-8"))
        return (report["verdict"] == "PASS" and report["coverage"]["status"] == "COMPLETE"
                and "未通过项与修复命令" in (tmp / "report.md").read_text(encoding="utf-8")
                and (tmp / "results-candidates.md").is_file())

    case("smoke", [ROOT / "tests" / "run_smoke.py"], lambda out: re.search(r"\b[1-9]\d* passed", out))
    case("integrity", [ROOT / "tests" / "test_integrity.py"])
    case("experiment", [ROOT / "tests" / "test_review.py"])
    case("bench", [SCRIPTS / "bench.py"], lambda out: all(x in out for x in ("env_errors=0", "good", "bad")))
    case("doc_check", [SCRIPTS / "doc_check.py"])
    case("doctor(good)", [SCRIPTS / "doctor.py", GOOD])
    case("pipeline(good)", [SCRIPTS / "pipeline.py", GOOD / "paper.yaml",
                            "--draft", GOOD / "draft.md", "--out", tmp, "--no-html"], reports_ok)
    migrated = tmp / "mig" / "paper.yaml"
    case("migrate(fixture)", [SCRIPTS / "pom.py", "migrate", "--ledger", MIG / "主张账本.md",
                              "--citations", MIG / "citations.csv", "--draft", MIG / "draft.md",
                              "--out", migrated, "--id", "fixture", "--title", "验收"],
         lambda out: "claims=2" in out and migrated.is_file())
    case("schema(migrated)", [SCRIPTS / "pom.py", "schema", migrated])
    return rows


if __name__ == "__main__":
    raise SystemExit(main())
