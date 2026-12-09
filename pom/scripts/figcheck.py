# -*- coding: utf-8 -*-
"""figcheck.py — 图的规范性检查（W3）。

检查 paper.yaml 的 figures[]：
  F1 文件存在；F2 矢量格式（pdf/svg/eps）；F3 PNG 至少 300 dpi（读 pHYs）；F4 caption 非空；
  F5 caption_claim 指向存在的主张；F6 生成脚本可追溯（generator.script 非空 → report）。
退出码: 0 无 block，1 有 block，2 输入错误。
"""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

import yaml

VECTOR = {".pdf", ".svg", ".eps"}
RASTER = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}


def png_dpi(path: Path):
    """读 PNG pHYs chunk，返回 (dpi_x, dpi_y) 或 None。"""
    with path.open("rb") as fh:
        if fh.read(8) != b"\x89PNG\r\n\x1a\n":
            return None
        while True:
            head = fh.read(8)
            if len(head) < 8:
                return None
            length, ctype = struct.unpack(">I4s", head)
            if ctype == b"pHYs":
                data = fh.read(length)
                px, py, unit = struct.unpack(">IIB", data[:9])
                if unit == 1:  # meters
                    return (round(px * 0.0254, 1), round(py * 0.0254, 1))
                return None
            fh.seek(length + 4, 1)


def pdf_font_embedded(path: Path):
    """粗略判断 PDF 是否嵌入字体：有 /BaseFont 但无 /FontFile* 视为未嵌入。

    返回 True/False/None（None=看不出，例如压缩流里没出现字体字典）。
    """
    try:
        data = path.read_bytes()
    except OSError:
        return None
    has_font = b"/BaseFont" in data or b"/Type /Font" in data or b"/Type/Font" in data
    if not has_font:
        return None
    return bool(b"/FontFile" in data or b"/FontFile2" in data or b"/FontFile3" in data)


def check(pom_path, base_dir, strict=False):
    strict_claims = strict
    doc = yaml.safe_load(open(pom_path, "r", encoding="utf-8-sig"))
    blocks, reports = [], []
    claim_ids = {c["id"] for c in doc.get("claims") or []}
    for f in doc.get("figures") or []:
        fid = f.get("id")
        file_ = f.get("file")
        p = Path(base_dir) / file_ if file_ else None
        if not file_ or not p or not p.exists():
            blocks.append(("block", "F1", fid, f"图文件不存在: {file_}"))
            continue
        ext = p.suffix.lower()
        if ext in RASTER:
            if ext == ".png":
                dpi = png_dpi(p)
                if dpi and min(dpi) < 300:
                    blocks.append(("block", "F3", fid, f"PNG dpi={dpi} < 300"))
                elif dpi is None:
                    reports.append(("report", "F3", fid, "PNG 无 pHYs，无法确认 dpi"))
            else:
                reports.append(("report", "F2", fid, f"栅格图 {ext}，需确认 600dpi"))
        elif ext not in VECTOR:
            blocks.append(("block", "F2", fid, f"非矢量格式 {ext}"))
        if ext == ".pdf":
            emb = pdf_font_embedded(p)
            if emb is False:
                reports.append(("report", "F7", fid, "PDF 未检测到嵌入字体（/FontFile）"))
        if not (f.get("caption") or "").strip():
            blocks.append(("block", "F4", fid, "缺 caption"))
        cc = f.get("caption_claim")
        if not cc:
            msg = "图未绑定主张（caption_claim 为空）"
            if strict_claims:
                blocks.append(("block", "F5", fid, msg))
            else:
                reports.append(("report", "F5", fid, msg))
        elif cc not in claim_ids:
            blocks.append(("block", "F5", fid, f"caption_claim={cc} 不存在"))
        gen = f.get("generator") or {}
        gscript = (gen.get("script") or "").strip()
        if not gscript:
            reports.append(("report", "F6", fid, "图无可追溯生成脚本"))
        else:
            gp = Path(base_dir) / gscript
            if not gp.exists():
                reports.append(("report", "F6", fid, f"生成脚本不存在: {gscript}"))
            else:
                body = gp.read_text(encoding="utf-8", errors="ignore")
                stem = Path(file_).stem
                if stem not in body and Path(file_).name not in body:
                    reports.append(("report", "F6", fid, f"脚本未引用该图文件名: {gscript}"))
    return blocks, reports


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pom")
    ap.add_argument("--base", default=".")
    ap.add_argument("--json")
    ap.add_argument("--strict-claims", action="store_true", help="图未绑定主张视为 block")

    a = ap.parse_args()
    try:
        blocks, reports = check(a.pom, a.base, strict=a.strict_claims)
    except Exception as e:  # noqa: BLE001
        print(f"E: {e}", file=sys.stderr)
        return 2
    for sev, rule, fid, msg in blocks + reports:
        print(f"[{sev.upper()}] {rule} {fid}: {msg}")
    print(f"--- {len(blocks)} block / {len(reports)} report")
    if a.json:
        Path(a.json).write_text(json.dumps({"blocks": blocks, "reports": reports}, ensure_ascii=False, indent=2),
                                encoding="utf-8", newline="\n")
    return 1 if blocks else 0


if __name__ == "__main__":
    sys.exit(main())


