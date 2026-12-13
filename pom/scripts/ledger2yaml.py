# -*- coding: utf-8 -*-
"""ledger2yaml.py — build paper.yaml (POM v0.1) from an existing 主张账本.md + citations.csv.

Read-only on inputs; writes one file. This is the slice-runner for D1.
Usage: python ledger2yaml.py <ledger.md> <citations.csv> <out.yaml>
"""
import csv
import re
import sys
from pathlib import Path


if __package__:
    from .verification import verified
else:
    from verification import verified

SUPPORT_MAP = [
    ("文献", "literature"),
    ("推导", "derivation"),
    ("假定", "assumption"),
    ("假说", "hypothesis"),
    ("类比", "analogy"),
    ("推演", "walkthrough"),
    ("发散", "author"),
    ("自述", "author"),
]


def map_support(raw: str) -> str:
    for key, val in SUPPORT_MAP:
        if key in raw:
            # '文献(间接)' 仍是 literature，但保留原值到 note
            return val
    return "author"


def parse_claims(md: str):
    claims, redteam = [], []
    section = None
    for line in md.splitlines():
        s = line.strip()
        if s.startswith("#"):
            section = s
            continue
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        cid = cells[0]
        if re.fullmatch(r"C\d+", cid) and len(cells) >= 6:
            text, sup, ev, risk, disp = cells[1], cells[2], cells[3], cells[4], cells[5]
            cites = re.findall(r"\[(\d+)\]", sup + " " + ev)
            secs = re.findall(r"§[\d.]+", ev)
            falsifiable = "不可证伪" not in disp and "不可证伪" not in risk
            status = "dropped" if disp.startswith("删") else "resolved"
            claims.append(
                {
                    "id": cid,
                    "text": text,
                    "support": map_support(sup),
                    "support_note": sup,
                    "evidence": {"citations": cites, "sections": secs, "results": []},
                    "falsifiable": falsifiable,
                    "status": status,
                    "disposition": disp,
                }
            )
        elif re.fullmatch(r"R\d+", cid) and len(cells) >= 4:
            redteam.append(
                {"id": cid, "severity": None, "issue": cells[1], "severity_raw": cells[2], "claims": cells[3], "status": "resolved"}
            )
    return claims, redteam


def parse_citations(path: Path):
    out = []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            if not row.get("id"):
                continue
            verifier = (row.get("verified_by") or "").strip()
            if verified(row):
                verifier = verifier or "verified"
            elif verifier and verified({"verified_by": verifier}):
                verifier = "unverified"
            out.append(
                {
                    "id": str(row["id"]).strip(),
                    "doi_or_url": (row.get("doi_or_url") or "").strip(),
                    "verified_by": verifier,
                    "supports": (row.get("supports") or "").strip(),
                }
            )
    return out


def yaml_quote(v: str) -> str:
    v = str(v).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{v}"'


def dump(paper, claims, redteam, citations):
    L = []
    L.append("version: 0.1")
    L.append("paper:")
    for k, v in paper.items():
        L.append(f"  {k}: {v if isinstance(v, (int, float)) or v is None else yaml_quote(v)}")
    L.append("meta:")
    L.append("  updated: 2026-12-09")
    L.append("  updated_by: lead")
    L.append("claims:")
    for c in claims:
        L.append(f"  - id: {c['id']}")
        L.append(f"    text: {yaml_quote(c['text'])}")
        L.append(f"    support: {c['support']}")
        L.append(f"    support_note: {yaml_quote(c['support_note'])}")
        L.append("    evidence:")
        L.append("      citations: [" + ", ".join(yaml_quote(x) for x in c["evidence"]["citations"]) + "]")
        L.append("      sections: [" + ", ".join(yaml_quote(x) for x in c["evidence"]["sections"]) + "]")
        L.append("      results: []")
        L.append(f"    falsifiable: {'true' if c['falsifiable'] else 'false'}")
        L.append(f"    status: {c['status']}")
        L.append(f"    disposition: {yaml_quote(c['disposition'])}")
    L.append("contributions: []")
    L.append("results: []")
    L.append("figures: []")
    L.append("citations:")
    for c in citations:
        L.append(f"  - id: {yaml_quote(c['id'])}")
        L.append(f"    doi_or_url: {yaml_quote(c['doi_or_url'])}")
        L.append(f"    verified_by: {yaml_quote(c['verified_by'])}")
        L.append(f"    supports: {yaml_quote(c['supports'])}")
    L.append("simulation: []")
    L.append("redteam:")
    for r in redteam:
        L.append(f"  - id: {r['id']}")
        L.append(f"    severity_raw: {yaml_quote(r['severity_raw'])}")
        L.append(f"    issue: {yaml_quote(r['issue'])}")
        L.append(f"    claims_raw: {yaml_quote(r['claims'])}")
        L.append(f"    status: {r['status']}")
    L.append("voice:")
    L.append("  hints_off: false")
    L.append("  metrics: {sent_len_cv: null, digit_density: null}")
    L.append("  human_percentiles: {sent_len_cv: [0.42, 0.56, 0.71], digit_density: [13.2, 27.7, 41.0]}")
    return "\n".join(L) + "\n"


def suggest_contributions(draft: str, out_md: Path, limit: int = 6):
    """从摘要/引言抽“本文提出/主张/给出”类句子，作为 contributions 候选（人工确认）。"""
    body = re.sub(r"(?m)^\s*#+.*$", "", draft)
    sents = re.split(r"(?<=[。！？])", body)
    picked = [s.strip() for s in sents if re.search(r"(本文|本方案|笔者).{0,40}(提出|主张|给出|设计|建立)", s)]
    seen, rows = set(), []
    for s in picked:
        key = s[:24]
        if key in seen or len(s) < 12:
            continue
        seen.add(key)
        rows.append(s[:120])
        if len(rows) >= limit:
            break
    if not rows:
        return 0
    lines = ["# contributions 候选（自动抽取，需人工确认后写入 paper.yaml）", ""]
    lines += [f"- K{i+1}（候选）：{s}" for i, s in enumerate(rows)]
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return len(rows)


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    ledger, cites_csv, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    draft_path = Path(sys.argv[4]) if len(sys.argv) > 4 else None
    raw = ledger.read_bytes()
    try:
        md = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        md = raw.decode("gbk", errors="replace")
    claims, redteam = parse_claims(md)
    citations = parse_citations(cites_csv)
    paper = {
        "id": "evtol-trust",
        "title": "无人客舱中的信任设计：以环境节律替代信息呈现",
        "type": "design",
        "venue": None,
        "language": "zh",
        "deadline": None,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(dump(paper, claims, redteam, citations), encoding="utf-8", newline="\n")
    msg = f"claims={len(claims)} redteam={len(redteam)} citations={len(citations)} -> {out}"
    if draft_path and draft_path.exists():
        draw = draft_path.read_bytes()
        try:
            dtext = draw.decode("utf-8-sig")
        except UnicodeDecodeError:
            dtext = draw.decode("gbk", errors="replace")
        n = suggest_contributions(dtext, out.parent / "contrib-candidates.md")
        msg += f" | contributions 候选 {n} 条 -> {out.parent / 'contrib-candidates.md'}"
    print(msg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
