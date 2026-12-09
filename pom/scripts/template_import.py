#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从用户上传的 .docx 模板里抽出可执行的排版规格，写成 template.yaml。

只做「读」：不修改模板、不搬学校模板进仓库（base.docx 由调用方决定是否保留）。

用法：
  python pom/scripts/template_import.py --docx 模板.docx --id seu-thesis-2025 \
      --label "东南大学本科毕业论文（设计）" --out pom/templates/seu-thesis-2025

退出码：0 成功；1 抽不到必需项（页边距/正文样式/一级标题样式）；2 文件或依赖错误。
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROLE_STYLES = {
    "body": ["Normal", "正文"],
    "h1": ["Heading 1", "标题 1", "标题1"],
    "h2": ["Heading 2"],
    "h3": ["Heading 3"],
    "title": ["Title", "标题"],
    "ref": ["参考文献正文", "参考文献", "Bibliography"],
    "caption": ["题注", "Caption", "图注"],
}

MARKERS = {
    "declaration": r"独创性声明",
    "authorization": r"使用授权声明",
    "ai_statement": r"AI\s*工具使用情况",
    "abstract_zh": r"^摘\s*要",
    "abstract_en": r"^(?:ABSTRACT|Abstract)",
    "toc": r"^目\s*录",
    "references": r"^参考文献",
    "acknowledgement": r"^致\s*谢",
    "appendix": r"^附\s*录",
    "keywords": r"^关\s*键\s*词",
    "classification": r"中图分类号",
}
# 学位论文与期刊稿的结构件不同：期刊没有声明/AI 表/目录，但必须有摘要与关键词
# sections 的输出顺序（模板里章节的规范先后），glossary 之外不要随意重排
SECTION_ORDER = {
    "thesis": ("declaration", "authorization", "ai_statement", "abstract_zh", "abstract_en",
               "toc", "references", "acknowledgement", "appendix"),
    "journal": ("abstract_zh", "keywords", "abstract_en", "references"),
}
REQUIRED_BY_KIND = {
    "thesis": ("declaration", "abstract_zh", "abstract_en", "toc", "references"),
    # 期刊模板常不带「参考文献」标题（样稿直接列条目），所以只要求摘要与关键词
    "journal": ("abstract_zh", "keywords"),
}


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def style_spec(style) -> dict:
    from docx.oxml.ns import qn
    from docx.enum.text import WD_ALIGN_PARAGRAPH as A

    ea = None
    rpr = style.element.find(qn("w:rPr"))
    if rpr is not None:
        rf = rpr.find(qn("w:rFonts"))
        if rf is not None:
            ea = rf.get(qn("w:eastAsia"))
    pf = style.paragraph_format
    f = style.font
    al = {A.LEFT: "left", A.CENTER: "center", A.RIGHT: "right", A.JUSTIFY: "justify"}.get(pf.alignment)
    ls = pf.line_spacing
    if ls is None:
        ls_type, ls_val = None, None
    elif hasattr(ls, "pt"):  # Length（固定值），不是倍数
        ls_type, ls_val = "exact_pt", round(ls.pt, 1)
    else:
        ls_type, ls_val = "multiple", float(ls)
    return {
        "style": style.name,
        "latin": f.name,
        "east_asia": ea,
        "size_pt": f.size.pt if f.size else None,
        "bold": f.bold,
        "align": al,
        "line_spacing": {"type": ls_type, "value": ls_val},
        "first_line_indent_cm": round(pf.first_line_indent.cm, 2) if pf.first_line_indent else None,
        "space_before_pt": pf.space_before.pt if pf.space_before else None,
        "space_after_pt": pf.space_after.pt if pf.space_after else None,
    }


def find_style(doc, names):
    by_name = {s.name: s for s in doc.styles if s.type == 1}
    for n in names:
        if n in by_name:
            return by_name[n]
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", required=True)
    ap.add_argument("--id", required=True)
    ap.add_argument("--label", default="")
    ap.add_argument("--kind", default="thesis", choices=["thesis", "journal"])
    ap.add_argument("--language", default="zh", choices=["zh", "en"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--force", action="store_true", help="覆盖已存在的 base.docx")
    a = ap.parse_args(argv)

    src = Path(a.docx)
    if not src.exists():
        print(f"E: 模板不存在：{src}", file=sys.stderr)
        return 2
    try:
        from docx import Document
    except ImportError:
        print("E: 需要 python-docx", file=sys.stderr)
        return 2

    doc = Document(str(src))
    sec = doc.sections[0]
    page = {
        "width_cm": round(sec.page_width.cm, 2),
        "height_cm": round(sec.page_height.cm, 2),
        "margins_cm": {
            "left": round(sec.left_margin.cm, 2),
            "right": round(sec.right_margin.cm, 2),
            "top": round(sec.top_margin.cm, 2),
            "bottom": round(sec.bottom_margin.cm, 2),
        },
        "header": bool(sec.header.paragraphs and any(p.text.strip() for p in sec.header.paragraphs)),
        "footer": bool(sec.footer.paragraphs and any(p.text.strip() for p in sec.footer.paragraphs)),
    }

    styles = {}
    for role, names in ROLE_STYLES.items():
        st = find_style(doc, names)
        if st is not None:
            styles[role] = style_spec(st)
    if "body" not in styles or "h1" not in styles:
        print("E: 抽不到正文(Normal)或一级标题(Heading 1)样式；可能是扫描件或模板结构特殊", file=sys.stderr)
        return 1

    # 逐段 strip 后再匹配：模板里的摘要/参考文献常带全角空格或前导空格
    lines = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    found = []
    for key, pat in MARKERS.items():
        if any(re.search(pat, line) for line in lines):
            found.append(key)
    required = REQUIRED_BY_KIND[a.kind]
    missing = [k for k in required if k not in found]
    if missing:
        print(f"E: 模板缺少必需章节标记：{missing}", file=sys.stderr)
        return 1

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    full_text = "\n".join(p.text for p in doc.paragraphs)
    journal_rules = {}
    m = re.search(r"不超过\s*(\d{2,4})\s*字", full_text)
    if m:
        journal_rules["abstract_max_chars"] = int(m.group(1))
    m = re.search(r"(\d{3})\s*[~\-－—]\s*(\d{3})\s*字", full_text)
    if m and "abstract_max_chars" not in journal_rules:
        journal_rules["abstract_range"] = [int(m.group(1)), int(m.group(2))]
    m = re.search(r"关键词\s*[（(]?\s*(\d)\s*[~\-—]\s*(\d)\s*个", full_text)
    if m:
        journal_rules["keywords_range"] = [int(m.group(1)), int(m.group(2))]
    base = out / "base.docx"
    if a.force or not base.exists():
        base.write_bytes(src.read_bytes())

    data = {
        "template": {
            "id": a.id,
            "label": a.label or a.id,
            "kind": a.kind,
        "rules": journal_rules,
            "language": a.language,
            "format": "docx",
            "source": {"file": src.name, "sha256": sha256_of(src),
                       "extracted_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
            "base": "base.docx",
        },
        "page": page,
        "styles": styles,
        "sections": [k for k in SECTION_ORDER[a.kind] if k in found],
        "rules": {
            "keywords_min": 3,
            "keywords_max": 5,
            "headings_numbered": True,
            "toc": True,
            "cover": True,
            "note": "rules 只是能从模板里读到/说明书里写明的硬约束；字体缺失项留 null，不猜。",
        },
        "unmapped_roles": [r for r in ROLE_STYLES if r not in styles],
    }
    (out / "template.yaml").write_text(
        json.dumps(data, ensure_ascii=False, indent=2).replace("true", "true"),
        encoding="utf-8",
    )
    print(f"[OK] {out / 'template.yaml'}  page={page['width_cm']}x{page['height_cm']}cm "
          f"styles={sorted(styles)} sections={found}")
    if data["unmapped_roles"]:
        print(f"[WARN] 未映射角色：{data['unmapped_roles']}（渲染时用 body 兜底）")
    print(f"[NOTE] 模板原件副本：{base}（学校模板请勿提交进公开仓库）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
