# -*- coding: utf-8 -*-
"""gate.py — POM v0.1 门禁：I1–I4。

用法:
  python gate.py <paper.yaml> [--draft <draft.md>] [--json <out.json>]

退出码: 0 = 通过(可能有 report 项), 1 = 有 block 项, 2 = 输入/解析错误。
"""
import argparse
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("missing dependency: pyyaml", file=sys.stderr)
    raise SystemExit(2)

if __package__:
    from .evidence import audit
    from .measurements import check_i2, body_text, NUMBER, number, normalize, unit_after, matches
    from .verification import parse_citations, verified
else:
    from evidence import audit
    from measurements import check_i2, body_text, NUMBER, number, normalize, unit_after, matches
    from verification import parse_citations, verified

SUPPORT_FREE = {"assumption", "author"}


def load_pom(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        doc = yaml.safe_load(fh)
    if not isinstance(doc, dict) or "claims" not in doc:
        raise ValueError("paper.yaml 缺少 claims")
    return doc


def cite_ids(text):
    return [str(n) for n in sorted(parse_citations(text))]


def check_i1(claims):
    out = []
    for c in claims:
        cid, sup = c["id"], c.get("support")
        ev = c.get("evidence") or {}
        nonempty = bool(ev.get("citations")) or bool(ev.get("results")) or bool(ev.get("sections"))
        fals = c.get("falsifiable")
        if sup in SUPPORT_FREE:
            if fals is None:
                out.append(("block", "I1", cid, f"support={sup} 但 falsifiable 未显式声明"))
            elif fals is False and not (c.get("disposition") or "").strip():
                out.append(("block", "I1", cid, "不可证伪且无处置说明"))
        elif sup in ("literature", "hypothesis", "analogy"):
            # 强支撑类型：只写“§x”不算证据，必须给引用或结果
            if not (ev.get("citations") or ev.get("results")):
                out.append(("block", "I1", cid, f"support={sup} 但没有 citations/results（仅章节不算证据）"))
        elif not nonempty:
            out.append(("block", "I1", cid, f"support={sup} 但无证据（citations/results/sections 全空）"))
    return out


def check_i3(contributions, claims, redteam):
    out = []
    cids = {c["id"] for c in claims}
    used = set()
    for k in contributions or []:
        for cid in k.get("claims") or []:
            used.add(cid)
            if cid not in cids:
                out.append(("block", "I3", k["id"], f"引用了不存在的主张 {cid}"))
        if not (k.get("claims") or []):
            out.append(("report", "I3", k["id"], "贡献没有挂任何主张"))
    for c in claims:
        if c["id"] not in used:
            out.append(("report", "I3", c["id"], "orphan：没有被任何贡献引用"))
    return out


def check_i4(citations, draft_text):
    out = []
    by_id = {}
    for c in citations or []:
        cid = str(c["id"])
        if cid in by_id:
            out.append(("block", "I4", cid, "重复引用 id"))
        by_id[cid] = c
    cited = set(cite_ids(draft_text or ""))
    pending = []
    for cid in sorted(cited, key=int):
        if cid not in by_id:
            out.append(("block", "I4", cid, "正文引用在 citations 中不存在"))
        elif str(by_id[cid].get("verified_by")).strip().casefold() == "pending":
            pending.append(cid)
        elif not verified(by_id[cid]):
            out.append(("block", "I4", cid, "正文引用了未核验文献，核对 verified_by"))
    if pending:
        out.append(("block", "I4", "-", f"{len(pending)} 条引文待核验：{'、'.join(pending)}"))
    for cid in sorted(by_id.keys() - cited):
        if not verified(by_id[cid]):
            out.append(("report", "I4", cid, "未核验文献"))
    return out


def check_numbers(draft_text, results):
    """报“正文里有、但 results 没声明”的数字（只报不拦）。"""
    if draft_text is None:
        return []
    text = body_text(draft_text)
    declared = [(number(normalize(r.get("value"))), normalize(r.get("unit") or "").strip())
                for r in results or []]
    undeclared = set()
    for m in NUMBER.finditer(text):
        raw = m.group()
        if not re.search(r"\d", raw) or re.fullmatch(r"(?:1[89]|20)\d\d|10\.\d{4,}", raw):
            continue
        value = number(raw)
        tail = text[m.end():m.end()+64]
        if not any(matches(value, unit_after(tail, u), v, u) for v, u in declared):
            undeclared.add(raw)
    undeclared = sorted(undeclared)
    if undeclared:
        return [("report", "I2s", "-", f"正文有 {len(undeclared)} 个未声明数字: {undeclared[:20]}")]
    return []


RULE_DOC = {
    "I1": ("主张必须有可核验证据",
           "claim 的 support 是 literature/experiment 却既无 citations 也无 results，或不可证伪又没写处置。",
           "补证据（文献 DOI/结果 id），或把 support 改成 design_assumption 并在正文写「未验证」。"),
    "I2": ("正文数字必须与 results 一致",
           "指标附近的数值或单位不符，或草稿里找不到对应量。",
           "改正文或改 results；两处数字必须来自同一处。"),
    "I3": ("贡献必须挂到主张",
           "contribution 的 claims 为空，或引用了不存在的主张。",
           "把贡献接到已有主张；悬空的主张要么接上，要么写进 redteam 处置表。"),
    "I4": ("引文必须核验且正文存在",
           "正文引用编号缺失或重复，或核验状态未通过。",
           "先 import_citations/verify_refs 补核验，再改正文引用。"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pom")
    ap.add_argument("--draft")
    ap.add_argument("--json")
    ap.add_argument("--scan-numbers", action="store_true")
    ap.add_argument("--explain", action="store_true", help="逐条解释每条 block 的判据与修法")
    ap.add_argument("--evidence", action="store_true", help="核对实验输入、脚本、输出与主张")
    a = ap.parse_args()

    try:
        doc = load_pom(a.pom)
    except Exception as e:  # noqa: BLE001
        print(f"E: {e}", file=sys.stderr)
        return 2

    draft_text = None
    if a.draft:
        dp = Path(a.draft)
        if not dp.exists():
            print(f"E: draft 不存在 {dp}", file=sys.stderr)
            return 2
        raw = dp.read_bytes()
        try:
            draft_text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            draft_text = raw.decode("gbk", errors="replace")

    claims = doc.get("claims") or []
    findings = []
    findings += check_i1(claims)
    findings += check_i2(doc.get("results"), draft_text)
    findings += check_i3(doc.get("contributions"), claims, doc.get("redteam"))
    findings += check_i4(doc.get("citations"), draft_text)
    if a.scan_numbers:
        findings += check_numbers(draft_text, doc.get("results"))

    traces = None
    if a.evidence:
        evidence, traces = audit(doc, Path(a.pom).parent)
        findings.extend(evidence)
    blocks = [f for f in findings if f[0] == "block"]
    reports = [f for f in findings if f[0] == "report"]

    print(f"pom: {a.pom}")
    print(f"claims={len(claims)} contributions={len(doc.get('contributions') or [])} "
          f"citations={len(doc.get('citations') or [])} results={len(doc.get('results') or [])}")
    for sev, rule, rid, msg in findings:
        print(f"[{sev.upper()}] {rule} {rid}: {msg}")
    print(f"--- {len(blocks)} block / {len(reports)} report")
    if a.explain and blocks:
        print("\n== 判据与修法（--explain）")
        seen = []
        for _, rule, _, _ in blocks:
            if rule in seen or rule not in RULE_DOC:
                continue
            seen.append(rule)
            head, why, fix = RULE_DOC[rule]
            print(f"  {rule} {head}")
            print(f"    判据：{why}")
            print(f"    修法：{fix}")
        print()

    if a.json:
        Path(a.json).write_text(
            json.dumps({"evidence": traces, "blocks": blocks, "reports": reports,
                        "has_results": bool(doc.get("results")),
                        "paper_type": doc.get("paper", {}).get("type")}, ensure_ascii=False, indent=2),
            encoding="utf-8",
            newline="\n",
        )
    return 1 if blocks else 0


if __name__ == "__main__":
    raise SystemExit(main())
