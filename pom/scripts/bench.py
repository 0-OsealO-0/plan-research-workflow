# -*- coding: utf-8 -*-
"""bench.py — 一条命令跑 pom 的全部检查器，出 PASS/FAIL 表。

用法: python pom/scripts/bench.py
退出码: 0 全绿（允许 report），1 有 block，2 环境错误。
"""
import subprocess
import sys
import tempfile
from pathlib import Path

PY = sys.executable
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
GOOD = ROOT / "fixtures" / "good"
BAD = ROOT / "fixtures" / "bad"
FIX = ROOT / "fixtures"


def run(name, args):
    p = subprocess.run([PY, *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = p.stdout + p.stderr
    return {"name": name, "code": p.returncode, "out": out,
            "blocks": len(re.findall(r"\[BLOCK\]", out)), "reports": len(re.findall(r"\[REPORT\]", out))}


import re  # noqa: E402


def fixture_bench():
    expect = {"good": (0, set()), "bad": (1, {"1", "C1", "C2", "K1", "R1"})}
    print(f"\n{'fixture':<10}{'exit':>6}{'blocks':>8}  result")
    ok_all = True
    for name, (exp_code, exp_ids) in expect.items():
        d = FIX / name
        if not (d / "paper.yaml").exists():
            print(f"{name:<10}  E: fixture 缺失 {d}")
            ok_all = False
            continue
        r = run(name, [SCRIPTS / "gate.py", d / "paper.yaml", "--draft", d / "draft.md"])
        ids = set(re.findall(r"\[BLOCK\] \w+ (\w+)", r["out"]))
        ok = r["code"] == exp_code and (ids >= exp_ids if exp_ids else not ids)
        ok_all &= ok
        print(f"{name:<10}{r['code']:>6}{r['blocks']:>8}  {'PASS' if ok else 'FAIL'} "
              f"(期望 exit={exp_code}, ids={sorted(ids)})")
    return ok_all


def main():
    tmp = tempfile.mkdtemp(prefix="pom-bench-")
    cases = [
        ("doctor", [SCRIPTS / "doctor.py", GOOD]),
        ("pipeline", [SCRIPTS / "pipeline.py", GOOD / "paper.yaml", "--draft", GOOD / "draft.md",
                      "--out", tmp, "--no-html"]),
        ("gate(I1-I4)", [SCRIPTS / "gate.py", GOOD / "paper.yaml", "--draft", GOOD / "draft.md"]),
        ("gate(+scan)", [SCRIPTS / "gate.py", GOOD / "paper.yaml", "--draft", GOOD / "draft.md", "--scan-numbers"]),
        ("figcheck", [SCRIPTS / "figcheck.py", GOOD / "paper.yaml", "--base", GOOD]),
        ("simcheck", [SCRIPTS / "simcheck.py", GOOD / "paper.yaml"]),
        ("tone-hint", [SCRIPTS / "tone-hint.py", GOOD / "draft.md"]),
        ("numbers2res", [SCRIPTS / "numbers2results.py", GOOD / "draft.md", "--out", Path(tmp) / "cand.md"]),
        ("export_tex", [SCRIPTS / "export_tex.py", "--citations", GOOD / "citations.csv",
                        "--draft", GOOD / "draft.md", "--title", "good", "--out", Path(tmp) / "tex"]),
        ("doc_check", [SCRIPTS / "doc_check.py"]),
        ("pom schema", [SCRIPTS / "pom.py", "schema", GOOD / "paper.yaml"]),
        ("pom view", [SCRIPTS / "pom.py", "view", GOOD / "paper.yaml"]),
    ]
    rows, failed = [], 0
    for name, args in cases:
        r = run(name, args)
        failed += 1 if r["code"] == 2 else 0
        rows.append(r)
    print(f"{'check':<14}{'exit':>6}{'block':>7}{'report':>8}")
    for r in rows:
        print(f"{r['name']:<14}{r['code']:>6}{r['blocks']:>7}{r['reports']:>8}")
    blocks = sum(r["blocks"] for r in rows)
    print(f"\n== blocks={blocks} env_errors={failed}")
    fx_ok = fixture_bench()
    print("口径: gate 退出码 1 = 有 block；env_errors 必须为 0")
    return 2 if failed else (0 if fx_ok else 1)


if __name__ == "__main__":
    raise SystemExit(main())
