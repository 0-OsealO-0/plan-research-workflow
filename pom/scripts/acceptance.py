# -*- coding: utf-8 -*-
"""acceptance.py — repo 内一条命令验收 pom 子包。

用法: python pom/scripts/acceptance.py [--json out.json]
覆盖: 冒烟 / bench / 文档一致性 / doctor / pipeline(good fixture) / migrate(fixture) / schema
退出码: 0 全 PASS, 1 有 FAIL, 2 环境错误。
"""
import argparse
import json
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
    p = subprocess.run([PY, *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout + p.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="pom-accept-"))
    rows, all_ok = [], True

    def case(name, args, expect):
        code, out = run(args)
        ok = code == expect
        rows.append({"name": name, "exit": code, "expect": expect, "pass": ok})
        return ok, out

    ok, out = case("smoke", [ROOT / "tests" / "run_smoke.py"], 0)
    all_ok &= ok and bool(re.search(r"\d+ passed", out))

    ok, out = case("bench", [SCRIPTS / "bench.py"], 0)
    all_ok &= ok and "env_errors=0" in out and "good" in out and "bad" in out

    ok, _ = case("doc_check", [SCRIPTS / "doc_check.py"], 0)
    all_ok &= ok

    ok, _ = case("doctor(good)", [SCRIPTS / "doctor.py", GOOD], 0)
    all_ok &= ok

    ok, out = case("pipeline(good)", [SCRIPTS / "pipeline.py", GOOD / "paper.yaml",
                                      "--draft", GOOD / "draft.md", "--out", tmp, "--no-html"], 0)
    rep = tmp / "report.md"
    all_ok &= ok and rep.exists() and "未通过项与修复命令" in rep.read_text(encoding="utf-8")
    all_ok &= (tmp / "results-candidates.md").exists()

    ok, out = case("migrate(fixture)", [SCRIPTS / "pom.py", "migrate",
                                        "--ledger", MIG / "主张账本.md", "--citations", MIG / "citations.csv",
                                        "--draft", MIG / "draft.md", "--out", tmp / "mig" / "paper.yaml",
                                        "--id", "fixture", "--title", "验收"], 0)
    all_ok &= ok and "claims=2" in out
    ok, _ = case("schema(migrated)", [SCRIPTS / "pom.py", "schema", tmp / "mig" / "paper.yaml"], 0)
    all_ok &= ok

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


if __name__ == "__main__":
    raise SystemExit(main())
