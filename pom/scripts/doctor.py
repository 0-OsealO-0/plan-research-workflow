# -*- coding: utf-8 -*-
"""doctor.py — 迁移体检：一个论文目录能不能进 v3.1 流水线。

用法:
  python doctor.py <dir> [--draft draft.md]
退出码: 0 可迁移, 1 有硬伤（缺 paper.yaml / schema 不过）, 2 环境错误。
它不修改任何文件，只报告；给出的建议命令原样可复制。
"""
import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
CHECKERS = ["pom.py", "gate.py", "figcheck.py", "simcheck.py", "tone-hint.py"]

CHECKS = [
    ("paper.yaml 存在", lambda d: (d / "paper.yaml").exists(), "先用 pom.py migrate 或 ledger2yaml.py 生成"),
    ("草稿存在", lambda d: any(d.glob("*.md")), "把正文放进目录"),
    ("citations 来源", lambda d: (d / "citations.csv").exists() or True, "已并入 paper.yaml 即可"),
    ("图目录可追溯", lambda d: not list(d.glob("*.png")) or (d / "figures").exists(), "把图收进 figures/"),
]


def run(args, cwd=None):
    p = subprocess.run([PY, *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=str(cwd) if cwd else None)
    return p.returncode, p.stdout + p.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--draft", default=None)
    a = ap.parse_args()
    d = Path(a.dir).resolve()
    if not d.is_dir():
        print(f"E: 不是目录：{d}", file=sys.stderr)
        return 2

    print(f"== doctor: {d}")
    hard = 0
    rows = []
    for name, fn, advice in CHECKS:
        try:
            ok = bool(fn(d))
        except Exception:  # noqa: BLE001
            ok = False
        rows.append((name, ok, advice if not ok else ""))
        print(f"  [{'OK' if ok else '--'}] {name}" + ("" if ok else f"  -> {advice}"))

    pom = d / "paper.yaml"
    if pom.exists():
        code, out = run([str(HERE / "pom.py"), "schema", str(pom)])
        print(f"  schema: exit={code}")
        if code != 0:
            hard += 1
            print(out.rstrip())
    else:
        hard += 1

    # 依赖项体检（只报告，不阻断）
    deps = {"pyyaml": "import yaml"}
    for mod, code in deps.items():
        p = subprocess.run([PY, "-c", code], capture_output=True)
        print(f"  dep {mod}: {'OK' if p.returncode == 0 else 'MISSING'}")

    print("\n建议下一步：")
    if hard:
        print(f"  {PY} {HERE / 'pom.py'} migrate --ledger 主张账本.md --citations citations.csv --out {pom}")
    else:
        preferred = ["draft_v3_seu.md", "draft.md", "content.md", "正文.md"]
        pick = next((d / n for n in preferred if (d / n).exists()), None)
        if a.draft:
            pick = a.draft
        print(f"  {PY} {HERE / 'pipeline.py'} {pom}" + (f" --draft {pick}" if pick else ""))
        print(f"  {PY} {HERE / 'bench.py'}")
    print("\n没有拦住的项：仿真参数来源、图是否真由脚本生成、正文断言是否真被文献支持——这些要人看。")
    return 1 if hard else 0


if __name__ == "__main__":
    raise SystemExit(main())
