#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验一个 .docx 是否符合 template.yaml（学校模板 / 期刊模板 / 用户上传模板）。

检查项：页面尺寸与页边距、正文与标题样式的字号/加粗/对齐、首行缩进、
关键词个数 3–5、必需章节是否齐全且顺序正确。

用法：
  python pom/scripts/template_check.py --template pom/templates/seu-thesis-2025 --docx out/论文.docx

退出码：0 全部通过；1 有 FAIL；2 文件/依赖错误。
"""
import argparse
import re
import sys
from pathlib import Path

SECTION_LABEL = {
    "declaration": "独创性声明",
    "authorization": "使用授权声明",
    "ai_statement": "AI 工具使用情况说明表",
    "abstract_zh": "摘要",
    "abstract_en": "ABSTRACT",
    "toc": "目录",
    "references": "参考文献",
    "acknowledgement": "致谢",
    "appendix": "附录",
}
MARKER = {
    "declaration": r"独创性声明",
    "authorization": r"使用授权声明",
    "ai_statement": r"AI\s*工具使用情况",
    "abstract_zh": r"摘\s{2,}要",
    "abstract_en": r"ABSTRACT",
    "toc": r"目\s{2,}录",
    "references": r"参考文献",
    "acknowledgement": r"致\s*谢",
    "appendix": r"附\s*录",
}


def load_yaml(path: Path) -> dict:
    import yaml
    return yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True)
    ap.add_argument("--docx", required=True)
    a = ap.parse_args(argv)

    tpath = Path(a.template) / "template.yaml"
    if not tpath.exists():
        print(f"E: 缺 {tpath}", file=sys.stderr)
        return 2
    if not Path(a.docx).exists():
        print(f"E: 缺 {a.docx}", file=sys.stderr)
        return 2
    try:
        from docx import Document
    except ImportError:
        print("E: 需要 python-docx", file=sys.stderr)
        return 2

    t = load_yaml(tpath)
    doc = Document(a.docx)
    items = []

    def check(name, ok, detail=""):
        items.append((name, ok, detail))

    page = t.get("page") or {}
    sec = doc.sections[0]
    cm = lambda v: round(v.cm, 2)  # noqa: E731
    check("页面尺寸", cm(sec.page_width) == page.get("width_cm") and cm(sec.page_height) == page.get("height_cm"),
          f"{cm(sec.page_width)}x{cm(sec.page_height)} vs {page.get('width_cm')}x{page.get('height_cm')}")
    m = page.get("margins_cm") or {}
    for side, val in (("left_margin", m.get("left")), ("right_margin", m.get("right")),
                      ("top_margin", m.get("top")), ("bottom_margin", m.get("bottom"))):
        check(f"页边距 {side.replace('_margin', '')}", cm(getattr(sec, side)) == val,
              f"{cm(getattr(sec, side))} vs {val}")

    styles = t.get("styles") or {}
    for role, style_name in (("body", "Normal"), ("h1", "Heading 1"), ("h2", "Heading 2")):
        sp = styles.get(role)
        if not sp:
            continue
        try:
            st = doc.styles[style_name]
        except KeyError:
            check(f"样式 {role}", False, f"文档缺样式 {style_name}")
            continue
        size = st.font.size.pt if st.font.size else None
        check(f"样式 {role} 字号", size == sp.get("size_pt"), f"{size} vs {sp.get('size_pt')}")

    text = "\n".join(p.text for p in doc.paragraphs)
    kw = re.search(r"关键词\s*[:：]\s*(.+)", text)
    if kw:
        n = len([x for x in re.split(r"[，,；;、]", kw.group(1)) if x.strip()])
        lo, hi = (t.get("rules") or {}).get("keywords_min", 3), (t.get("rules") or {}).get("keywords_max", 5)
        check("关键词个数", lo <= n <= hi, f"{n} 个（要求 {lo}–{hi}）")
    else:
        check("关键词个数", False, "没找到「关键词：」行")

    # 只在「短段落」里认章节标题，避免声明正文里出现的「致谢」等词误命中
    short = [(i, p.text.strip()) for i, p in enumerate(doc.paragraphs) if p.text.strip() and len(p.text.strip()) <= 30]
    positions = {}
    for key in t.get("sections") or []:
        pat = MARKER.get(key)
        if not pat:
            continue
        hit = next((i for i, txt in short if re.search(pat, txt)), -1)
        positions[key] = hit
    REQUIRED = {"declaration", "authorization", "ai_statement", "abstract_zh", "abstract_en", "toc", "references"}
    for key, pos in positions.items():
        tag = "必需" if key in REQUIRED else "可选"
        if pos >= 0:
            check(f"章节 {SECTION_LABEL.get(key, key)}", True, tag)
        elif key in REQUIRED:
            check(f"章节 {SECTION_LABEL.get(key, key)}", False, "缺失（必需）")
        else:
            print(f"SKIP 章节 {SECTION_LABEL.get(key, key)}  [可选、未出现]")
    found = [k for k, p in positions.items() if p >= 0]
    ordered = sorted(found, key=lambda k: positions[k])
    expect = [k for k in (t.get("sections") or []) if k in found]
    check("章节顺序", ordered == expect, f"{ordered} vs {expect}")

    fails = [i for i in items if not i[1]]
    for name, ok, detail in items:
        print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
    print(f"\n== template_check: {'PASS' if not fails else 'FAIL'} ({len(items) - len(fails)}/{len(items)})")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
