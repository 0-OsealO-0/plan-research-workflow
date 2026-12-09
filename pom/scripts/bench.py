# -*- coding: utf-8 -*-
"""bench.py — 一条命令跑 pom 的全部检查器，出 PASS/FAIL 表。

用法: python pom/scripts/bench.py
退出码: 0 全绿（允许 report），1 有 block，2 环境错误。
"""
import os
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
STRICT = FIX / "strict"
F5_BAD = FIX / "f5-missing-claim"
F6_UNREF = FIX / "f6-unref"
F6_MISSING = FIX / "f6-missing-script"
SIM_MISSING = FIX / "sim-missing"
SIM_COMPLETE = FIX / "sim-complete"


def run(name, args):
    # 子进程的 stdout 是管道，Windows 下默认按 locale(cp936) 写；这里统一成 UTF-8，
    # 才能和下面的 encoding="utf-8" 对齐，中文片段断言也才成立。
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([PY, *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    out = p.stdout + p.stderr
    return {"name": name, "code": p.returncode, "out": out,
            "blocks": len(re.findall(r"\[BLOCK\]", out)), "reports": len(re.findall(r"\[REPORT\]", out))}


import re  # noqa: E402

# 输出统一 UTF-8：bench 被 PowerShell 捕获（管道/重定向）时中文才不乱码。
# 交互式控制台本来就走 UTF-8（PEP 528），reconfigure 无副作用。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass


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


def regression_bench():
    """回归用例：最近新增/加严的 figcheck strict-claims、F5、F6 与 simcheck 缺项行为。

    注意断言口径：不同检查器的 [BLOCK]/[REPORT] 行第二列含义不同
    （gate 是 `[BLOCK] 规则 主张id:`，figcheck 是 `[BLOCK] 规则 图id:`），
    所以这里同时断言三类东西，避免踩 id 解析的坑：
      1) 精确的退出码；2) [BLOCK]/[REPORT] 的条数；3) 输出里必须出现的片段。
    期望值全部来自脚本当前实现（不是愿望），被检查脚本本身不做任何修改。
    """
    fg = SCRIPTS / "figcheck.py"
    sc = SCRIPTS / "simcheck.py"
    # (名称, 参数, 期望退出码, 期望 BLOCK 数, 期望 REPORT 数, 输出必须包含的片段)
    cases = [
        ("strict default", [fg, STRICT / "paper.yaml", "--base", STRICT], 0, 0, 1,
         ["[REPORT] F5 F1: 图未绑定主张（caption_claim 为空）"]),
        ("strict-claims", [fg, STRICT / "paper.yaml", "--base", STRICT, "--strict-claims"], 1, 1, 0,
         ["[BLOCK] F5 F1: 图未绑定主张（caption_claim 为空）"]),
        ("F5 claim=C99", [fg, F5_BAD / "paper.yaml", "--base", F5_BAD], 1, 1, 0,
         ["[BLOCK] F5 F1: caption_claim=C99 不存在"]),
        ("F6 unref script", [fg, F6_UNREF / "paper.yaml", "--base", F6_UNREF], 0, 0, 1,
         ["[REPORT] F6 F1: 脚本未引用该图文件名: plot.py"]),
        ("F6 missing script", [fg, F6_MISSING / "paper.yaml", "--base", F6_MISSING], 0, 0, 1,
         ["[REPORT] F6 F1: 生成脚本不存在: nope.py"]),
        ("sim missing 1", [sc, SIM_MISSING / "paper.yaml"], 0, 0, 1,
         ["[REPORT] S1 M1: 缺 1 项: ['bc']"]),
        ("sim complete", [sc, SIM_COMPLETE / "paper.yaml"], 0, 0, 0, []),
        ("figspec F8-F11", [fg, FIX / "figspec" / "paper.yaml", "--base", FIX / "figspec"], 0, 0, 4,
         ["F8 spec_bad", "F9 spec_bad", "F10 spec_bad", "F11 spec_bad"]),
    ]
    print(f"\n{'regression':<22}{'exit':>6}{'block':>7}{'report':>8}  result")
    ok_all = True
    for name, args, exp_code, exp_blocks, exp_reports, must in cases:
        r = run(name, args)
        ok = (r["code"] == exp_code and r["blocks"] == exp_blocks
              and r["reports"] == exp_reports and all(m in r["out"] for m in must))
        ok_all &= ok
        print(f"{name:<22}{r['code']:>6}{r['blocks']:>7}{r['reports']:>8}  {'PASS' if ok else 'FAIL'}")
        if not ok:
            print(f"  期望 exit={exp_code} block={exp_blocks} report={exp_reports} 包含={must}")
            for line in r["out"].strip().splitlines():
                print("  | " + line)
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
    reg_ok = regression_bench()
    print("口径: gate 退出码 1 = 有 block；env_errors 必须为 0")
    return 2 if failed else (0 if fx_ok and reg_ok else 1)


if __name__ == "__main__":
    raise SystemExit(main())
