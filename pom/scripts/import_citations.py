# -*- coding: utf-8 -*-
"""从 Word / PDF / 纯文本的参考文献列表批量导入 citations 条目。

目的：学生第一次跑时，I4 不该因为「没迁移引文」把整稿刷红，
而应该给出 56 条待核验清单——verified_by 一律写成 pending，绝不冒充已核验。

用法：
  python import_citations.py --docx 论文.docx --out citations.csv [--pom paper.yaml]
  python import_citations.py --pdf  论文.pdf  --out citations.csv
  python import_citations.py --txt  参考文献.txt --out citations.csv
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

ENTRY_START = re.compile(r"^\s*(?:\[(\d{1,3})\]|(\d{1,3})[.、])\s*(.+)$")
DOI = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+")
URL = re.compile(r"https?://[^\s，,；;）)]+")
JUNK = re.compile(r"本科毕业设计（论文）|毕业设计（论文）|第\s*\d+\s*页|东南大学\s*\d{0,3}")
REF_HEAD = re.compile(r"参\s*考\s*文\s*献|^\s*REFERENCES\s*$", re.M | re.I)
STOP = re.compile(r"附\s*录|致\s*谢|攻读.*学位期间|作者简介", re.M)


def read_docx(path: Path) -> str:
    from docx import Document  # python-docx

    doc = Document(str(path))
    return "\n".join(p.text for p in doc.paragraphs)


def read_pdf(path: Path) -> str:
    try:
        import pymupdf
    except ImportError:  # 旧版
        import fitz as pymupdf  # type: ignore

    doc = pymupdf.open(path)
    # 参考文献一般在后 1/3：从后往前找标题
    pages = [doc[i].get_text() for i in range(doc.page_count)]
    full = "\n".join(pages)
    m = list(REF_HEAD.finditer(full))
    if not m:
        raise SystemExit(f"E: {path.name} 里找不到「参考文献/REFERENCES」标题")
    text = full[m[-1].start():]
    s = STOP.search(text)
    if s:
        text = text[: s.start()]
    return text


def parse_entries(text: str) -> list[dict]:
    entries: list[dict] = []
    cur: dict | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        line = JUNK.sub(" ", line)
        m = ENTRY_START.match(line)
        if m:
            if cur:
                entries.append(cur)
            num = m.group(1) or m.group(2)
            cur = {"id": str(int(num)), "raw": m.group(3).strip()}
        elif cur is not None:
            cur["raw"] += " " + line
    if cur:
        entries.append(cur)

    for e in entries:
        raw = re.sub(r"\s+", " ", e["raw"]).strip()
        e["raw"] = raw
        dm = DOI.search(raw)
        um = URL.search(raw)
        e["doi_or_url"] = dm.group(0).rstrip(".") if dm else (um.group(0) if um else "")
        years = re.findall(r"(?:19|20)\d{2}", raw)
        e["year"] = years[-1] if years else ""
        e["verified_by"] = "pending"
        e["verified_on"] = ""
        e["supports"] = ""
        e["type"] = "unknown"
    return entries


def norm_title(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def fetch_crossref(title: str, year: str, rows: int = 3) -> list[dict]:
    """按标题向 Crossref 反查候选；网络失败返回空列表（不抛异常）。"""
    import json
    import urllib.parse
    import urllib.request

    q = urllib.parse.urlencode({
        "query.bibliographic": title,
        "rows": rows,
        "select": "DOI,title,issued,author,container-title",
    })
    req = urllib.request.Request(
        f"https://api.crossref.org/works?{q}",
        headers={"User-Agent": "plan-research-workflow/0.1 (mailto:research@seu.edu.cn)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as fh:
            data = json.loads(fh.read().decode("utf-8", "replace"))
        return (data.get("message") or {}).get("items") or []
    except Exception:  # noqa: BLE001
        return []


def score_candidate(entry: dict, item: dict) -> float:
    import difflib

    cand_title = " ".join(item.get("title") or [""])
    base = difflib.SequenceMatcher(None, norm_title(entry.get("raw", "")), norm_title(cand_title)).ratio()
    # 条目 raw 里含作者与出处，标题相似度会被稀释：再单独比「标题出现在 raw 中的最长公共片段比例」
    nt, nc = norm_title(entry.get("raw", "")), norm_title(cand_title)
    if nc and nc in nt:
        base = max(base, 0.95)
    year = str(entry.get("year") or "").strip()
    cy = ""
    issued = item.get("issued") or {}
    parts = issued.get("date-parts") or []
    if parts and parts[0] and parts[0][0] is not None:
        cy = str(parts[0][0])
    year_bonus = 0.0
    try:
        y, c = int(year), int(cy)
    except (TypeError, ValueError):
        y = c = None
    if y and c:
        if y == c:
            year_bonus = 0.10
        elif abs(y - c) > 1:
            year_bonus = -0.05
    return round(min(1.0, base * 0.9 + year_bonus), 3)


def enrich(entries: list[dict], min_score: float = 0.80, limit: int = 0, delay: float = 0.3) -> dict:
    """给缺 DOI 的条目按标题反查 Crossref；只写候选与分数，verified_by 保持 pending。"""
    import time

    stats = {"queried": 0, "hit": 0, "miss": 0, "skipped": 0}
    targets = [e for e in entries if not e.get("doi_or_url")]
    if limit:
        targets = targets[:limit]
    stats["skipped"] = len(entries) - len(targets) - sum(1 for e in entries if e.get("doi_or_url"))
    for e in targets:
        stats["queried"] += 1
        items = fetch_crossref(e["raw"][:300], e.get("year", ""))
        best, best_s = None, 0.0
        for it in items:
            s = score_candidate(e, it)
            if s > best_s:
                best, best_s = it, s
        e["match_score"] = best_s
        if best and best_s >= min_score:
            doi = best.get("DOI", "")
            e["doi_or_url"] = f"https://doi.org/{doi}" if doi and not doi.startswith("http") else doi
            e["matched_title"] = " ".join(best.get("title") or [""])
            stats["hit"] += 1
        else:
            stats["miss"] += 1
        time.sleep(delay)
    return stats


FIELDS = ["id", "raw", "doi_or_url", "year", "verified_by", "verified_on", "supports", "type", "match_score", "matched_title"]


def write_csv(entries: list[dict], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for e in entries:
            w.writerow({k: e.get(k, "") for k in FIELDS})


def merge_pom(pom: Path, entries: list[dict]) -> int:
    import yaml

    doc = yaml.safe_load(pom.read_text(encoding="utf-8")) or {}
    existing = {str(c.get("id")): c for c in (doc.get("citations") or [])}
    added = 0
    for e in entries:
        if e["id"] in existing:
            old = existing[e["id"]]
            if e.get("doi_or_url") and not old.get("doi_or_url"):
                old["doi_or_url"] = e["doi_or_url"]
            if e.get("match_score") is not None:
                old["match_score"] = e["match_score"]
            continue
        existing[e["id"]] = {
            "id": e["id"],
            "doi_or_url": e["doi_or_url"],
            "verified_by": "pending",
            "supports": "",
            "raw": e["raw"],
            "match_score": e.get("match_score"),
        }
        added += 1
    doc["citations"] = sorted(existing.values(), key=lambda c: int(str(c["id"])) if str(c["id"]).isdigit() else 0)
    pom.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return added


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--docx")
    src.add_argument("--pdf")
    src.add_argument("--txt")
    ap.add_argument("--out", required=True, help="输出 citations.csv")
    ap.add_argument("--pom", help="可选：把条目合并进 paper.yaml")
    ap.add_argument("--enrich-crossref", action="store_true", help="对缺 DOI 的条目按标题反查 Crossref（仍记 pending）")
    ap.add_argument("--min-score", type=float, default=0.80, help="Crossref 匹配阈值（默认 0.80）")
    ap.add_argument("--limit", type=int, default=0, help="最多查几条（0 = 全部）")
    a = ap.parse_args(argv)

    if a.docx:
        text = read_docx(Path(a.docx))
        m = list(REF_HEAD.finditer(text))
        if not m:
            print("E: 找不到「参考文献」标题", file=sys.stderr)
            return 2
        text = text[m[-1].start():]
    elif a.pdf:
        text = read_pdf(Path(a.pdf))
    else:
        text = Path(a.txt).read_text(encoding="utf-8", errors="replace")

    entries = parse_entries(text)
    if not entries:
        print("E: 没有解析出任何条目（检查编号格式是否为 [1] 或 1.）", file=sys.stderr)
        return 1
    if a.enrich_crossref:
        st = enrich(entries, min_score=a.min_score, limit=a.limit)
        print(f"[enrich] 查询 {st['queried']} 条：命中 {st['hit']}、未命中 {st['miss']}（阈值 {a.min_score}，仍为 pending）")
    write_csv(entries, Path(a.out))
    print(f"[OK] {len(entries)} 条 -> {a.out}（verified_by=pending）")
    with_doi = sum(1 for e in entries if e["doi_or_url"])
    print(f"     其中带 DOI/URL {with_doi} 条；缺 DOI/URL {len(entries) - with_doi} 条（核验时需人工补）")
    if a.pom:
        added = merge_pom(Path(a.pom), entries)
        print(f"[OK] 合并进 {a.pom}：新增 {added} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
