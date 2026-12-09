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


FIELDS = ["id", "raw", "doi_or_url", "year", "verified_by", "verified_on", "supports", "type"]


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
            continue
        existing[e["id"]] = {
            "id": e["id"],
            "doi_or_url": e["doi_or_url"],
            "verified_by": "pending",
            "supports": "",
            "raw": e["raw"],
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
