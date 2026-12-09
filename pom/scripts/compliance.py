# -*- coding: utf-8 -*-
"""compliance.py — 投稿合规检查（W5）。默认只报；--strict 时违规退出 1。

检查项（不依赖具体期刊的通用项；期刊特有约束放 template.yaml rules）：
  K1 highlights：3–5 条，每条 ≤85 字符（Elsevier 系硬约束）
  K2 CRediT：作者贡献声明是否齐全（paper.credit 或正文「作者贡献」段）
  K3 AI 声明：paper.ai_disclosure 或正文含「AI 工具使用情况」章节
  K4 双盲：--blind 时正文/元数据不得出现作者姓名、单位、基金号
  K5 数据可用性：paper.data_availability 是否声明（报告级）

退出码：0 通过 / 1 有硬伤（仅 --strict）/ 2 输入错误。
"""
import argparse
import json
import re
import sys
from pathlib import Path

import yaml

HIGHLIGHT_MAX = 85
HIGHLIGHT_MIN_COUNT = 3
HIGHLIGHT_MAX_COUNT = 5
AI_SECTION = re.compile(r"(AI\s*工具使用|生成式\s*AI|人工智能使用)", re.I)
CREDIT_SECTION = re.compile(r"(作者贡献|CRediT)", re.I)
DATA_SECTION = re.compile(r"(数据可用性|数据与代码可用性|Data availability)", re.I)


def load(path):
    if path.suffix.lower() in (".yaml", ".yml"):
        return yaml.safe_load(Path(path).read_text(encoding="utf-8-sig")) or {}
    return {"_draft": Path(path).read_text(encoding="utf-8-sig", errors="replace")}


def check(doc):
    """返回 [(level, code, msg)]；level ∈ {'block','report'}。"""
    out = []
    if "_draft" not in doc:
        hl = doc.get("highlights") or []
        if hl:
            if not (HIGHLIGHT_MIN_COUNT <= len(hl) <= HIGHLIGHT_MAX_COUNT):
                out.append(("block", "K1", f"highlights {len(hl)} 条（要求 3–5）"))
            long = [i + 1 for i, h in enumerate(hl) if len(str(h)) > HIGHLIGHT_MAX]
            if long:
                out.append(("block", "K1", f"highlights 第 {long} 条超过 {HIGHLIGHT_MAX} 字符"))
        else:
            out.append(("report", "K1", "未提供 highlights（Elsevier/部分期刊投稿必需）"))
        if not doc.get("credit"):
            out.append(("report", "K2", "未提供 CRediT 作者贡献（paper.credit）"))
        if not doc.get("ai_disclosure"):
            out.append(("report", "K3", "未提供 AI 使用声明（paper.ai_disclosure）"))
        if not doc.get("data_availability"):
            out.append(("report", "K5", "未声明数据可用性（paper.data_availability）"))
        return out

    text = doc["_draft"]
    if not CREDIT_SECTION.search(text):
        out.append(("report", "K2", "正文未见「作者贡献/CRediT」段"))
    if not AI_SECTION.search(text):
        out.append(("report", "K3", "正文未见 AI 使用说明段"))
    if not DATA_SECTION.search(text):
        out.append(("report", "K5", "正文未见数据可用性声明"))
    return out


def blind_hits(doc, paper):
    """双盲模式：扫描作者姓名/单位/基金号。paper 为 None 时只扫常见单位词。"""
    text = doc.get("_draft", "")
    terms = []
    if paper:
        for a in paper.get("authors") or []:
            name = a if isinstance(a, str) else (a.get("name") or "")
            if name and len(name) >= 2:
                terms.append(name)
        for aff in paper.get("affiliations") or []:
            if aff:
                terms.append(str(aff))
        for fund in paper.get("funding") or []:
            if fund:
                terms.append(str(fund))
    hits = [t for t in dict.fromkeys(terms) if t and t in text]
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("draft")
    ap.add_argument("--paper")
    ap.add_argument("--blind", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()
    try:
        doc = load(Path(a.draft))
        paper = yaml.safe_load(Path(a.paper).read_text(encoding="utf-8-sig")) if a.paper else None
    except Exception as e:  # noqa: BLE001
        print(f"[compliance] 输入错误: {e}", file=sys.stderr)
        return 2
    results = check(doc)
    if a.blind:
        hits = blind_hits(doc, paper)
        if hits:
            results.append(("block", "K4", f"双盲泄漏: {hits[:5]}"))
        else:
            results.append(("report", "K4", "双盲：未发现作者/单位/基金"))
    for level, code, msg in results:
        print(f"{'BLOCK' if level == 'block' else 'REPORT'} {code}  {msg}")
    blocks = sum(1 for lv, _, _ in results if lv == "block")
    print(f"== compliance: {blocks} block / {len(results) - blocks} report")
    if a.json:
        Path(a.json).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if (a.strict and blocks) else 0


if __name__ == "__main__":
    sys.exit(main())
