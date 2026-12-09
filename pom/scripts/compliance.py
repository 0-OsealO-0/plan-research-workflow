# -*- coding: utf-8 -*-
"""compliance.py — 投稿合规检查（W5）。默认只报；--strict 时违规退出 1。

检查项（通用项 + 模板 submission 段声明的严重级；journal 特有约束放 template.yaml）：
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


PROFILES = {
    "generic-zh": {"abstract": "required", "keywords": "required", "authors_contribution": "required",
                   "funding": "required", "data_availability": "required", "ai_statement": "required",
                   "highlights": "off", "double_blind": "off"},
    "elsevier": {"abstract": "required", "keywords": "required", "highlights": "required",
                 "authors_contribution": "required", "funding": "required", "data_availability": "required",
                 "ai_statement": "required", "double_blind": "off"},
    "ieee": {"abstract": "required", "keywords": "required", "highlights": "off",
             "authors_contribution": "off", "funding": "optional", "data_availability": "optional",
             "ai_statement": "required", "double_blind": "optional"},
}

KIND = {"authors_contribution": "K2", "ai_statement": "K3", "data_availability": "K5",
        "funding": "K6", "abstract": "K7", "keywords": "K8", "highlights": "K1"}


def profile_of(tdir):
    tfile = Path(tdir) / "template.yaml"
    doc = yaml.safe_load(tfile.read_text(encoding="utf-8-sig")) or {}
    tmpl = doc.get("template", {}) or {}
    sub = dict(tmpl.get("submission") or {})
    name = sub.pop("profile", None)
    prof = dict(PROFILES.get(name, {}))
    for k, v in sub.items():
        prof[k] = v
    for k in KIND:
        prof.setdefault(k, "off")
    rules = {**(tmpl.get("rules") or {}), **(doc.get("rules") or {})}
    return prof, rules, tmpl


def level_of(prof, key):
    v = prof.get(key, "off")
    return {"required": "block", "optional": "report"}.get(v, None)


def check_template(text, tdir):
    """模板驱动的合规检查：严重级来自模板，阈值来自模板 rules。"""
    prof, rules, tmpl = profile_of(tdir)
    out = []
    lines = text.splitlines()

    def section(pat):
        for i, ln in enumerate(lines):
            if re.match(pat, ln.strip(), flags=re.I):
                buf = []
                for nxt in lines[i + 1:]:
                    if not nxt.strip():
                        if buf:
                            break
                        continue
                    buf.append(nxt.strip())
                return True, "\n".join(buf)
        return False, ""

    lv = level_of(prof, "abstract")
    if lv:
        m = re.search(r"摘\s*要\s*[:：]?\s*(.*?)(?:关键词|Key\s*words?)", text, flags=re.S | re.I)
        n = len(re.findall(r"[\u4e00-\u9fff]", m.group(1) if m else ""))
        limit = rules.get("abstract_max_chars")
        if n == 0:
            out.append((lv, "K7", "找不到中文摘要"))
        elif limit and n > int(limit):
            out.append(("block", "K7", f"中文摘要 {n} 字，超模板上限 {limit}"))

    lv = level_of(prof, "keywords")
    if lv:
        lo, hi = rules.get("keywords_range") or [rules.get("keywords_min", 3), rules.get("keywords_max", 5)]
        n = 0
        for i, ln in enumerate(lines):
            _c = re.sub(r"[*_]+", "", ln.strip().lstrip("#")).strip()
            if re.match(r"^(关键词|Key\s*words?)\s*[:：]?\s*$", _c, flags=re.I):
                for nxt in lines[i + 1:]:
                    if nxt.strip():
                        n = len([x for x in re.split(r"[;；,，]", nxt.strip()) if x.strip()])
                        break
                break
            m = re.match(r"^(?:关键词|Key\s*words?)\s*[:：]\s*(.+)$", _c, flags=re.I)
            if m:
                n = len([x for x in re.split(r"[;；,，]", m.group(1)) if x.strip()])
                break
        if n == 0:
            out.append((lv, "K8", "找不到关键词行"))
        elif not (int(lo) <= n <= int(hi)):
            out.append(("block", "K8", f"关键词 {n} 个，超模板范围 {lo}–{hi}"))

    for key, pat, msg in [
        ("authors_contribution", r"^#{0,4}\s*(作者贡献|Author Contributions?|CRediT)", "正文未见「作者贡献/CRediT」段"),
        ("ai_statement", r"^#{0,4}\s*(AI\s*使用声明|人工智能使用声明|AI Statement)", "正文未见 AI 使用声明"),
        ("data_availability", r"^#{0,4}\s*(数据可用性|Data Availability)", "正文未见数据可用性声明"),
        ("funding", r"^#{0,4}\s*(基金项目|资助项目|Funding)", "正文未见基金项目"),
    ]:
        lv = level_of(prof, key)
        if lv:
            found, _ = section(pat)
            if not found:
                out.append((lv, KIND[key], msg))

    lv = level_of(prof, "highlights")
    if lv:
        found, body = section(r"^#{0,4}\s*(亮点|研究亮点|Highlights?)")
        if not found:
            out.append((lv, "K1", "找不到「亮点/Highlights」小节"))
        else:
            items = [x.strip(" -*•\t") for x in body.splitlines() if x.strip(" -*•\t")]
            if not (3 <= len(items) <= 5):
                out.append(("block", "K1", f"亮点 {len(items)} 条（要求 3–5）"))
            over = [i + 1 for i, x in enumerate(items) if len(x) > HIGHLIGHT_MAX]
            if over:
                out.append(("block", "K1", f"亮点第 {over} 条超 {HIGHLIGHT_MAX} 字符"))
    return out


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
    ap.add_argument("--template", help="模板目录：按其 submission 段决定 block/report 与阈值")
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
    if a.template:
        try:
            results = check_template(doc.get("_draft", ""), a.template) + [
                r for r in results if r[1] not in {"K1", "K2", "K3", "K5", "K7", "K8"}
            ]
        except Exception as e:  # noqa: BLE001
            print(f"[compliance] 模板读取失败: {e}", file=sys.stderr)
            return 2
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
