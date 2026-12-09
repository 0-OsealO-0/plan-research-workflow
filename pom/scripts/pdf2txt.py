# -*- coding: utf-8 -*-
"""PDF 正文 → 纯文本，供 voice-anchor.py 建声音基线。

- 逐页抽文本，按 REFERENCES / 参考文献 截掉文后部分；
- 去掉孤立页码行与连字符断行；
- 不保留任何版式信息（基线只要文字统计）。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    import pymupdf
except ImportError:  # 兼容旧版 PyMuPDF
    import fitz as pymupdf  # type: ignore

REF_HEAD = re.compile(r"\n\s*(REFERENCES|References|参考文献)\s*\n")


def clean(text: str) -> str:
    m = REF_HEAD.search(text)
    if m:
        text = text[:m.start()]
    text = re.sub(r"-\n(?=[a-z])", "", text)
    lines = [ln for ln in text.splitlines() if not re.fullmatch(r"\s*\d{1,4}\s*", ln)]
    return "\n".join(lines).strip()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="PDF 目录")
    ap.add_argument("--out", required=True, help="txt 输出目录")
    ap.add_argument("--min-chars", type=int, default=3000, help="少于此字符数视为抽取失败")
    a = ap.parse_args(argv)
    src, out = Path(a.src), Path(a.out)
    pdfs = sorted(p for p in src.rglob("*.pdf") if p.is_file())
    if not pdfs:
        print(f"E: {src} 下没有 PDF", file=sys.stderr)
        return 1
    out.mkdir(parents=True, exist_ok=True)
    failed = 0
    for pdf in pdfs:
        try:
            doc = pymupdf.open(pdf)
            text = clean("\n".join(page.get_text("text") for page in doc))
            doc.close()
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL {pdf.name}: {exc}", file=sys.stderr)
            failed += 1
            continue
        if len(text) < a.min_chars:
            print(f"W: {pdf.name} 只有 {len(text)} 字符，跳过", file=sys.stderr)
            failed += 1
            continue
        (out / (pdf.stem[:60] + ".txt")).write_text(text, encoding="utf-8", newline="\n")
        print(f"[OK] {pdf.name} -> {len(text)} chars")
    print(f"{len(pdfs) - failed}/{len(pdfs)} converted")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
