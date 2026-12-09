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

SUPPORT_FREE = {"assumption", "author"}


def load_pom(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        doc = yaml.safe_load(fh)
    if not isinstance(doc, dict) or "claims" not in doc:
        raise ValueError("paper.yaml 缺少 claims")
    return doc


def cite_ids(text):
    return sorted({m for m in re.findall(r"\[(\d+)\]", text)}, key=int)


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
    by_id = {c["id"]: c for c in citations or []}
    unverified = [c["id"] for c in citations or [] if not (c.get("verified_by") or "").strip()]
    if unverified:
        out.append(("report", "I4", "-", f"{len(unverified)} 条文献无 verified_by: {unverified[:10]}"))
    if draft_text is not None:
        pending = []
        for cid in cite_ids(draft_text):
            if cid not in by_id:
                out.append(("block", "I4", cid, "正文引用在 citations 中不存在"))
            elif (by_id[cid].get("verified_by") or "").strip() == "pending":
                pending.append(cid)
            elif not (by_id[cid].get("verified_by") or "").strip():
                out.append(("block", "I4", cid, "正文引用了未核验文献"))
        if pending:
            head = "、".join(pending[:8]) + ("…" if len(pending) > 8 else "")
            out.append(("block", "I4", "-", f"{len(pending)} 条引文待核验（{head}）：补 DOI 后跑 verify_refs"))
    return out


DIGITS = "零一二三四五六七八九"


def zh_num(n: int) -> str:
    """1..9999 -> 中文数字（够用即可：三、十二、三百）。"""
    if n <= 0:
        return "零"
    if n < 10:
        return DIGITS[n]
    if n < 20:
        return "十" + (DIGITS[n % 10] if n % 10 else "")
    if n < 100:
        return DIGITS[n // 10] + "十" + (DIGITS[n % 10] if n % 10 else "")
    if n < 1000:
        rest = n % 100
        tail = "" if rest == 0 else ("零" + zh_num(rest) if rest < 10 else zh_num(rest))
        return DIGITS[n // 100] + "百" + tail
    rest = n % 1000
    tail = "" if rest == 0 else ("零" + zh_num(rest) if rest < 10 else zh_num(rest))
    return DIGITS[n // 1000] + "千" + tail


def value_forms(value) -> list:
    forms = [str(value)]
    try:
        n = int(float(value))
    except (TypeError, ValueError):
        return forms
    forms.append(zh_num(n))
    return forms


def check_i2(results, draft_text):
    out = []
    if not results:
        out.append(("report", "I2", "-", "未声明 results，数字一致性未检查"))
        return out
    if draft_text is None:
        out.append(("report", "I2", "-", "未给 --draft，数字一致性未检查"))
        return out
    for r in results:
        if not any(f in draft_text for f in value_forms(r.get("value"))):
            out.append(("block", "I2", r["id"], f"正文找不到 {r.get('name')}={r.get('value')}{r.get('unit','')}"))
    return out


def check_numbers(draft_text, results):
    """报“正文里有、但 results 没声明”的数字（只报不拦）。"""
    if draft_text is None:
        return []
    text = re.sub(r"(?m)^\s*#+.*$", " ", draft_text)  # 去掉标题行（含 2.1 这类节号）
    text = re.sub(r"\[[^\]]*\]", " ", text)
    text = re.sub(r"§\s*\d+(?:\.\d+)*", " ", text)
    text = re.sub(r"(图|表)\s*\d+(?:[-–]\d+)?", " ", text)
    text = re.sub(r"1[89]\d{2}|20\d{2}", " ", text)
    text = re.sub(r"10\.\d{4,}", " ", text)
    declared = set()
    for r in results or []:
        for f in value_forms(r.get("value")):
            declared.add(f)
    found = [t for t in re.findall(r"\d+(?:\.\d+)?", text)]
    undeclared = sorted({t for t in found if t not in declared})
    if undeclared:
        return [("report", "I2s", "-", f"正文有 {len(undeclared)} 个未声明数字: {undeclared[:20]}")]
    return []


RULE_DOC = {
    "I1": ("主张必须有可核验证据",
           "claim 的 support 是 literature/experiment 却既无 citations 也无 results，或不可证伪又没写处置。",
           "补证据（文献 DOI/结果 id），或把 support 改成 design_assumption 并在正文写「未验证」。"),
    "I2": ("正文数字必须与 results 一致",
           "results 里声明的数字在草稿里找不到同一数值。",
           "改正文或改 results；两处数字必须来自同一处。"),
    "I3": ("贡献必须挂到主张",
           "contribution 的 claims 为空，或引用了不存在的主张。",
           "把贡献接到已有主张；悬空的主张要么接上，要么写进 redteam 处置表。"),
    "I4": ("引文必须核验且正文存在",
           "正文引用编号在 citations 里没有，或该条 verified_by 为空。",
           "先 import_citations/verify_refs 补核验，再改正文引用。"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pom")
    ap.add_argument("--draft")
    ap.add_argument("--json")
    ap.add_argument("--scan-numbers", action="store_true")
    ap.add_argument("--explain", action="store_true", help="逐条解释每条 block 的判据与修法")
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
            json.dumps({"blocks": blocks, "reports": reports}, ensure_ascii=False, indent=2),
            encoding="utf-8",
            newline="\n",
        )
    return 1 if blocks else 0


if __name__ == "__main__":
    raise SystemExit(main())
