# -*- coding: utf-8 -*-
"""pom.py — POM v0.1 的视图与回执。

用法:
  python pom.py view   <paper.yaml>
  python pom.py stats  <paper.yaml>
  python pom.py receipt <paper.yaml> --out <dir> [--inputs a.md,b.csv]
退出码: 0 正常, 2 输入错误。
"""
import argparse
if __package__:
    from .verification import verified
else:
    from verification import verified
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    print("missing dependency: pyyaml", file=sys.stderr)
    raise SystemExit(2)

REQUIRED_TOP = ["version", "paper", "claims", "contributions", "results", "citations"]


def load(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        doc = yaml.safe_load(fh)
    if not isinstance(doc, dict):
        raise ValueError("paper.yaml 不是对象")
    missing = [k for k in REQUIRED_TOP if k not in doc]
    if missing:
        raise ValueError(f"缺少必填键: {missing}")
    return doc


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cmd_view(doc):
    print(f"paper: {doc['paper'].get('id')} | {doc['paper'].get('title')}")
    print(f"type: {doc['paper'].get('type')}  language: {doc['paper'].get('language')}")
    print(f"claims={len(doc['claims'])} contributions={len(doc['contributions'])} "
          f"results={len(doc['results'])} figures={len(doc.get('figures') or [])} "
          f"citations={len(doc['citations'])} simulation={len(doc.get('simulation') or [])}")
    print("\nclaims:")
    for c in doc["claims"]:
        ev = c.get("evidence") or {}
        mark = "!" if c.get("falsifiable") is False else " "
        print(f"  {mark}{c['id']:>3} [{c.get('support'):<10}] {c.get('status'):<8} "
              f"cite={len(ev.get('citations') or [])} res={len(ev.get('results') or [])} "
              f"{(c.get('text') or '')[:40]}")
    if doc.get("redteam"):
        print("\nredteam:")
        for r in doc["redteam"]:
            print(f"  {r.get('id'):>3} {r.get('severity_raw')} {r.get('issue')}")
    return 0


def cmd_stats(doc):
    from collections import Counter

    claims = doc["claims"]
    print(f"claims={len(claims)}")
    print("by support:", dict(Counter(c.get("support") for c in claims)))
    print("by status :", dict(Counter(c.get("status") for c in claims)))
    no_ev = [c["id"] for c in claims if not ((c.get("evidence") or {}).get("citations")
                                             or (c.get("evidence") or {}).get("results"))]
    print(f"no citation/result: {len(no_ev)} {no_ev[:10]}")
    unfals = [c["id"] for c in claims if c.get("falsifiable") is False]
    print(f"falsifiable=false: {len(unfals)} {unfals}")
    unver = [c["id"] for c in doc["citations"] if not verified(c)]
    print(f"citations unverified: {len(unver)}")
    return 0


def cmd_receipt(doc, pom_path, out_dir, inputs):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rec = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "paper_id": doc["paper"].get("id"),
        "pom": {"file": str(pom_path), "sha256": sha256_file(Path(pom_path))},
        "inputs": [{"file": p, "sha256": sha256_file(Path(p))} for p in inputs if Path(p).exists()],
        "counts": {
            "claims": len(doc["claims"]),
            "contributions": len(doc["contributions"]),
            "results": len(doc["results"]),
            "citations": len(doc["citations"]),
        },
    }
    target = out_dir / "receipt.json"
    target.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    log = out_dir / "runlog.md"
    line = f"- {rec['generated_at']} receipt sha256={rec['pom']['sha256'][:12]} claims={rec['counts']['claims']}\n"
    with log.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(line)
    print(f"receipt -> {target}")
    print(line.strip())
    return 0


def cmd_schema(doc, path):
    """结构校验：必填键、类型、id 唯一、引用可解析。"""
    errs = []
    for k in REQUIRED_TOP:
        if k not in doc:
            errs.append(f"缺顶层键 {k}")
    if errs:
        for e in errs:
            print(f"[ERR] {e}")
        return 1

    def need(obj, keys, where):
        for k in keys:
            if k not in obj:
                errs.append(f"{where} 缺 {k}")

    ids = set()
    for c in doc["claims"]:
        need(c, ["id", "text", "support", "evidence", "falsifiable", "status"], f"claim {c.get('id')}")
        if c.get("id") in ids:
            errs.append(f"claim id 重复: {c.get('id')}")
        ids.add(c.get("id"))
        if not isinstance(c.get("evidence"), dict):
            errs.append(f"claim {c.get('id')} evidence 不是对象")
    cids = {c.get("id") for c in doc["claims"]}
    for k in doc["contributions"]:
        need(k, ["id", "text", "claims"], f"contribution {k.get('id')}")
        for cid in k.get("claims") or []:
            if cid not in cids:
                errs.append(f"contribution {k.get('id')} 引用不存在的主张 {cid}")
    for k in doc["contributions"]:
        if not (k.get("claims") or []):
            errs.append(f"contribution {k.get('id')} 没挂主张（v0.2 起必填）")
    for r in doc["results"]:
        need(r, ["id", "name", "value"], f"result {r.get('id')}")
    for c in doc["citations"]:
        need(c, ["id", "verified_by"], f"citation {c.get('id')}")
    for f in doc.get("figures") or []:
        need(f, ["id", "file", "caption"], f"figure {f.get('id')}")

    for e in errs:
        print(f"[ERR] {e}")
    print(f"--- schema: {len(errs)} error(s)")
    return 1 if errs else 0


def cmd_migrate(a):
    """把旧资产（主张账本.md + citations.csv）转成 paper.yaml。"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import ledger2yaml  # noqa: E402

    ledger, cites = Path(a.ledger), Path(a.citations)
    if not ledger.exists() or not cites.exists():
        print(f"E: 缺输入 {ledger} / {cites}", file=sys.stderr)
        return 2
    md = ledger.read_bytes().decode("utf-8-sig", errors="replace")
    claims, redteam = ledger2yaml.parse_claims(md)
    citations = ledger2yaml.parse_citations(cites)
    paper = {
        "id": a.id or Path(a.pom).parent.name,
        "title": a.title or "",
        "type": a.type,
        "venue": None,
        "language": "zh",
        "deadline": None,
    }
    out = Path(a.pom)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(ledger2yaml.dump(paper, claims, redteam, citations), encoding="utf-8", newline="\n")
    msg = f"claims={len(claims)} redteam={len(redteam)} citations={len(citations)} -> {out}"
    if a.draft and Path(a.draft).exists():
        dtext = Path(a.draft).read_bytes().decode("utf-8-sig", errors="replace")
        n = ledger2yaml.suggest_contributions(dtext, out.parent / "contrib-candidates.md")
        msg += f" | contributions 候选 {n} 条 -> {out.parent / 'contrib-candidates.md'}"
    print(msg)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["view", "stats", "receipt", "schema", "migrate"])
    ap.add_argument("pom", nargs="?")
    ap.add_argument("--out", default=".")
    ap.add_argument("--inputs", default="")
    ap.add_argument("--ledger", default="")
    ap.add_argument("--citations", default="")
    ap.add_argument("--draft", default="")
    ap.add_argument("--id", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--type", default="design")
    a = ap.parse_args()
    if a.cmd == "migrate":
        a.pom = a.pom or a.out
        return cmd_migrate(a)
    if not a.pom:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        doc = load(a.pom)
    except Exception as e:  # noqa: BLE001
        print(f"E: {e}", file=sys.stderr)
        return 2
    if a.cmd == "view":
        return cmd_view(doc)
    if a.cmd == "stats":
        return cmd_stats(doc)
    if a.cmd == "schema":
        return cmd_schema(doc, a.pom)
    inputs = [x.strip() for x in a.inputs.split(",") if x.strip()]
    return cmd_receipt(doc, a.pom, a.out, inputs)


if __name__ == "__main__":
    raise SystemExit(main())
