#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""regress.py — W6 合流回归：在真实稿上跑「门禁 + 合规 + 图检查」，把结果冻结成快照，
之后每次改动与此快照比对，漂移即退出码 1。

设计取舍：
- 稿子与模板路径写在 case 文件里（可指向本机工作目录），快照只存数字，不存正文，
  因此仓库里不会带学生论文原文。
- 只冻结「可重复的计数」：block/report 数、检查器自身的退出码；不冻结提示文案，
  改文案不该惊动回归。

用法：
    python regress.py --case chen --pom <paper.yaml> --draft <正文.txt> --template <模板目录> --record
    python regress.py --case chen --pom ... --draft ... --template ... --check
    python regress.py --all                        # 按 regress-cases.yaml 逐条 --check

退出码：0 与快照一致；1 漂移；2 输入错误。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
SNAP = HERE.parent / "tests" / "regression"
CASES = SNAP / "regress-cases.yaml"


def run(script: Path, *args: str) -> tuple[int, str]:
    p = subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def tail_counts(out: str) -> dict:
    """从「X block / Y report」这类收尾行取计数；取最后一次出现。"""
    m = list(re.finditer(r"(\d+)\s*block\s*/\s*(\d+)\s*report", out))
    if not m:
        m = list(re.finditer(r"---\s*(\d+)\s*block\s*/\s*(\d+)\s*report", out))
    if not m:
        return {"block": None, "report": None}
    return {"block": int(m[-1].group(1)), "report": int(m[-1].group(2))}


def measure(pom: Path, draft: Path, template: Path | None, docx: Path | None = None) -> dict:
    snap = {"pom": str(pom), "draft": str(draft), "template": str(template) if template else None}
    rc, out = run(HERE / "gate.py", str(pom), "--draft", str(draft))
    snap["gate"] = {"exit": rc, **tail_counts(out)}

    if template:
        rc, out = run(HERE / "compliance.py", str(draft), "--template", str(template))
        snap["compliance"] = {"exit": rc, **tail_counts(out)}
    if template and docx:
        rc, out = run(HERE / "template_check.py", "--template", str(template), "--docx", str(docx))
        snap["template_check"] = {"exit": rc, "line": (out.strip().splitlines() or [""])[-1][:120]}
    return snap


def key_of(snap: dict) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(snap.get("pom", ""))).strip("-")[-48:] or "case"


def check_one(name: str, pom: Path, draft: Path, template: Path | None, record: bool,
              docx: Path | None = None) -> bool:
    cur = measure(pom, draft, template, docx)
    ref_path = SNAP / f"{name}.json"
    if record:
        ref_path.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[record] {name} -> {ref_path.name}: gate {cur['gate']}, compliance {cur.get('compliance')}")
        return True
    if not ref_path.exists():
        print(f"[ERROR] {name}: 没有快照，先跑 --record", file=sys.stderr)
        return False
    ref = json.loads(ref_path.read_text(encoding="utf-8"))
    drift = []
    for k in ("gate", "compliance"):
        if k in ref and ref.get(k) != cur.get(k):
            drift.append(f"{k}: 快照 {ref.get(k)} / 现在 {cur.get(k)}")
    if drift:
        print(f"[DRIFT] {name}")
        for d in drift:
            print(f"   {d}")
        return False
    print(f"[ok] {name}: gate {cur['gate']}, compliance {cur.get('compliance')}")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="W6 合流回归")
    ap.add_argument("--case", help="用例名（快照文件名）")
    ap.add_argument("--pom")
    ap.add_argument("--draft")
    ap.add_argument("--template")
    ap.add_argument("--docx", help="可选：已渲染的 docx，给了才跑 template_check")
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--all", action="store_true", help="按 regress-cases.yaml 全部 --check")
    a = ap.parse_args()

    SNAP.mkdir(parents=True, exist_ok=True)
    if a.all:
        if not CASES.exists():
            print(f"E: 缺少 {CASES}", file=sys.stderr)
            return 2
        cases = yaml.safe_load(CASES.read_text(encoding="utf-8")) or {}
        ok = True
        for name, c in (cases.get("cases") or {}).items():
            ok &= check_one(name, Path(c["pom"]), Path(c["draft"]),
                            Path(c["template"]) if c.get("template") else None, record=False,
                            docx=Path(c["docx"]) if c.get("docx") else None)
        return 0 if ok else 1

    if not (a.case and a.pom and a.draft):
        print("E: 需要 --case/--pom/--draft（或用 --all）", file=sys.stderr)
        return 2
    mode_record = a.record or not a.check
    ok = check_one(a.case, Path(a.pom), Path(a.draft), Path(a.template) if a.template else None,
                   mode_record, Path(a.docx) if a.docx else None)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
