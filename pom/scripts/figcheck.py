# -*- coding: utf-8 -*-
"""figcheck.py — 图的规范性检查（W3/W4）。

检查 paper.yaml 的 figures[]：
  F1 文件存在；F2 矢量格式（pdf/svg/eps）；F3 PNG 至少 300 dpi（读 pHYs）；F4 caption 非空；
  F5 caption_claim 指向存在的主张；F6 生成脚本可追溯；
  F7 PDF 字体是否嵌入（report）；F8 成图宽度超版心（report）；F9 SVG 最小字号 <7pt（report）；
  F10 SVG 最小线宽 <0.5pt（report）；F11 红绿同图（色盲风险，report）。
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

# 版心：A4 21cm 减两侧 2cm/边距；单栏 90mm，双栏整幅 170mm（工科常见）
DEFAULT_SPEC = {
    "max_width_mm": 170.0,
    "min_font_pt": 7.0,
    "min_stroke_pt": 0.5,
}

_UNIT_MM = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72.0, "px": 25.4 / 96.0, "": 25.4 / 96.0}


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
    """粗略判断 PDF 是否嵌入字体：有 /BaseFont 但无 /FontFile* 视为未嵌入。"""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    has_font = b"/BaseFont" in data or b"/Type /Font" in data or b"/Type/Font" in data
    if not has_font:
        return None
    return bool(b"/FontFile" in data or b"/FontFile2" in data or b"/FontFile3" in data)


def _len_to_mm(raw: str):
    m = re.match(r"\s*([0-9.]+)\s*([a-z%]*)", raw or "", re.I)
    if not m:
        return None
    try:
        v = float(m.group(1))
    except ValueError:
        return None
    unit = m.group(2).lower()
    return v * _UNIT_MM.get(unit, _UNIT_MM["px"])


def svg_width_mm(body: str):
    """优先读 width 属性；只有 viewBox 时按 96dpi 估。返回 (width_mm, height_mm) 或 None。"""
    m = re.search(r"<svg\b[^>]*>", body, re.I | re.S)
    if not m:
        return None
    tag = m.group(0)
    w = re.search(r'\bwidth\s*=\s*"([^"]+)"', tag, re.I)
    h = re.search(r'\bheight\s*=\s*"([^"]+)"', tag, re.I)
    wm = _len_to_mm(w.group(1)) if w else None
    hm = _len_to_mm(h.group(1)) if h else None
    if wm and hm:
        return wm, hm
    vb = re.search(r'viewBox\s*=\s*"([^"]+)"', tag)
    if vb:
        parts = re.split(r"[\s,]+", vb.group(1).strip())
        if len(parts) == 4:
            try:
                return float(parts[2]) * 25.4 / 96.0, float(parts[3]) * 25.4 / 96.0
            except ValueError:
                return None
    return None


def _pt(num: float, unit: str) -> float:
    # matplotlib 的 SVG 把 fontsize=6.4 写成 "6.4px"，在 72dpi 用户单位下 1px 就是 1pt；
    # 按 CSS 的 0.75 折算会把合格图误判成小字，这里 1:1。
    return num


def svg_min_font_pt(body: str):
    sizes = []
    for m in re.finditer(r'font-size\s*[:=]\s*"?([0-9.]+)\s*(px|pt)?"?', body, re.I):
        sizes.append(_pt(float(m.group(1)), m.group(2) or ""))
    return min(sizes) if sizes else None


def svg_min_stroke_pt(body: str):
    widths = []
    for m in re.finditer(r'stroke-width\s*[:=]\s*"?([0-9.]+)', body, re.I):
        widths.append(float(m.group(1)))
    return min(widths) if widths else None


def _rgb(hexs: str):
    h = hexs.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return None
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def svg_color_pairs(body: str):
    """找出红系与绿系并存（色盲风险）。返回 (has_red, has_green, 示例)。"""
    colors = []
    for m in re.finditer(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", body):
        rgb = _rgb(m.group(0))
        if rgb:
            colors.append(rgb)
    reds = [c for c in colors if c[0] > 140 and c[1] < 90 and c[2] < 90]
    greens = [c for c in colors if c[1] > 90 and c[1] - c[0] > 40 and c[1] - c[2] > 30]
    return reds, greens


def check(pom_path, base_dir, strict=False):
    strict_claims = strict
    doc = yaml.safe_load(open(pom_path, "r", encoding="utf-8-sig"))
    spec = dict(DEFAULT_SPEC)
    spec.update((doc.get("figure_spec") or {}))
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
                if dpi:
                    try:
                        px_w = struct.unpack(">I", p.read_bytes()[16:20])[0]
                        mm = px_w / dpi[0] * 25.4
                        if mm > spec["max_width_mm"]:
                            reports.append(("report", "F8", fid,
                                            f"成图宽 {mm:.0f} mm > 版心 {spec['max_width_mm']:.0f} mm"))
                    except Exception:  # noqa: BLE001
                        pass
            else:
                reports.append(("report", "F2", fid, f"栅格图 {ext}，需确认 600dpi"))
        elif ext not in VECTOR:
            blocks.append(("block", "F2", fid, f"非矢量格式 {ext}"))
        if ext == ".pdf":
            emb = pdf_font_embedded(p)
            if emb is False:
                reports.append(("report", "F7", fid, "PDF 未检测到嵌入字体（/FontFile）"))
        if ext == ".svg":
            body = p.read_text(encoding="utf-8", errors="ignore")
            size = svg_width_mm(body)
            if size and size[0] > spec["max_width_mm"]:
                reports.append(("report", "F8", fid,
                                f"成图宽 {size[0]:.0f} mm > 版心 {spec['max_width_mm']:.0f} mm"))
            font = svg_min_font_pt(body)
            if font is not None and font < spec["min_font_pt"]:
                reports.append(("report", "F9", fid,
                                f"最小字号 {font:g} pt < {spec['min_font_pt']:g} pt"))
            stroke = svg_min_stroke_pt(body)
            if stroke is not None and stroke < spec["min_stroke_pt"]:
                reports.append(("report", "F10", fid,
                                f"最小线宽 {stroke:g} pt < {spec['min_stroke_pt']:g} pt"))
            reds, greens = svg_color_pairs(body)
            if reds and greens:
                reports.append(("report", "F11", fid,
                                f"红绿同图（红 {len(reds)} 处、绿 {len(greens)} 处），色盲不可读风险"))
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
        origin = str(f.get("origin") or "script").strip()
        if origin == "generated":
            note = str(f.get("ai_note") or "").strip()
            if not note:
                blocks.append(("block", "F6", fid, "AI 生成图缺 ai_note 声明（写进图注或附录）"))
            else:
                reports.append(("report", "F6", fid, f"AI 生成图，声明：{note}"))
            gen = {}
        gscript = (gen.get("script") or "").strip()
        _prov = None
        if file_:
            _fp = Path(base_dir) / file_
            _cand = _fp.with_suffix(_fp.suffix + ".provenance.json")
            if _cand.exists():
                _prov = _cand
        if _prov is not None:
            reports.append(("report", "F6", fid, f"provenance 就绪：{_prov.name}"))
        elif not gscript and origin != "generated":
            reports.append(("report", "F6", fid, "图无可追溯生成脚本"))
        elif gscript:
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
