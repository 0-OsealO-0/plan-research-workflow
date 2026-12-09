#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 template.yaml 把 draft.md 渲染成 .docx（学校论文模板 / 用户上传模板）。

结构件（封面、独创性声明、授权声明、AI 使用情况说明表、目录域）从模板 base.docx 复制或生成；
正文按 template.yaml 的角色样式套用。渲染不猜版式：模板里没有的项在报告里写明。

用法：
  python pom/scripts/render_docx.py --draft draft.md --template pom/templates/seu-thesis-2025 \
      --out out/论文.docx [--paper paper.yaml] [--cover 0|1]

退出码：0 成功；1 模板规格不全；2 依赖/文件错误。
"""
import argparse
import copy
import re
import sys
from pathlib import Path

MD_HEAD = re.compile(r"^(#{1,3})\s+(.+)$")
TOC_TITLE = re.compile(r"^目\s{2,}录$")


def load_yaml(path: Path) -> dict:
    import yaml
    return yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}


def body_blocks(doc):
    """按文档顺序返回 (kind, obj)；kind ∈ {p, t}。"""
    from docx.oxml.ns import qn
    out = []
    for child in doc.element.body.iterchildren():
        if child.tag == qn("w:p"):
            from docx.text.paragraph import Paragraph
            out.append(("p", Paragraph(child, doc)))
        elif child.tag == qn("w:tbl"):
            from docx.table import Table
            out.append(("t", Table(child, doc)))
    return out


def copy_region(dst, src, start_pat, end_pat):
    """把 src 里从 start_pat 命中段到 end_pat 命中段之前的内容复制进 dst。"""
    blocks = body_blocks(src)
    started, copied = False, 0
    just_started = False
    for kind, obj in blocks:
        text = obj.text if kind == "p" else ""
        if not started:
            if kind == "p" and re.search(start_pat, text):
                started = True
                just_started = True
            else:
                continue
        if kind == "p" and re.search(end_pat, text) and not just_started:
            if copied:
                break
            continue
        just_started = False
        if kind == "p":
            if not text.strip():
                continue
            new_p = dst.add_paragraph()
            new_p.alignment = obj.alignment
            for r in obj.runs:
                nr = new_p.add_run(r.text)
                nr.font.size = r.font.size
                nr.font.bold = r.font.bold
                nr.font.name = r.font.name
        else:
            dst.element.body.append(copy.deepcopy(obj._tbl))
        copied += 1
    return copied


def add_toc(doc, levels="1-3"):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    par = doc.add_paragraph()
    run = par.add_run()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), f' TOC \\o "{levels}" \\h \\z \\u ')
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "（右键 → 更新域 生成目录）"
    r.append(t)
    fld.append(r)
    par._p.append(fld)


def add_page_number_footer(section):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    footer = section.footer
    par = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = par.add_run()
    for tag, attr, text in (("w:fldChar", "begin", None), ("w:instrText", None, " PAGE "), ("w:fldChar", "end", None)):
        el = OxmlElement(tag)
        if attr == "begin":
            el.set(qn("w:fldCharType"), "begin")
        elif attr == "end":
            el.set(qn("w:fldCharType"), "end")
        else:
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._r.append(el)


def set_run_font(run, latin, east_asia, size_pt, bold):
    from docx.oxml.ns import qn
    from docx.shared import Pt
    if size_pt:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.font.bold = bold
    if latin:
        run.font.name = latin
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        from docx.oxml import OxmlElement
        rf = OxmlElement("w:rFonts")
        rpr.append(rf)
    if latin:
        rf.set(qn("w:ascii"), latin)
        rf.set(qn("w:hAnsi"), latin)
    if east_asia:
        rf.set(qn("w:eastAsia"), east_asia)


def set_para(par, spec, fallback_indent=None):
    from docx.shared import Cm, Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH as A
    align = {"left": A.LEFT, "center": A.CENTER, "right": A.RIGHT, "justify": A.JUSTIFY}.get(spec.get("align") or "")
    if align is not None:
        par.alignment = align
    ls = spec.get("line_spacing") or {}
    if ls.get("type") == "multiple" and ls.get("value"):
        par.paragraph_format.line_spacing = float(ls["value"])
    elif ls.get("type") == "exact_pt" and ls.get("value"):
        par.paragraph_format.line_spacing = Pt(ls["value"])
    indent = spec.get("first_line_indent_cm")
    if indent is None:
        indent = fallback_indent
    if indent:
        par.paragraph_format.first_line_indent = Cm(indent)
    if spec.get("space_before_pt"):
        par.paragraph_format.space_before = Pt(spec["space_before_pt"])
    if spec.get("space_after_pt"):
        par.paragraph_format.space_after = Pt(spec["space_after_pt"])


ROLE_TO_STYLE = {"h1": "Heading 1", "h2": "Heading 2", "h3": "Heading 3", "title": "Title"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", required=True)
    ap.add_argument("--template", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--paper")
    ap.add_argument("--cover", type=int, default=1, choices=[0, 1])
    a = ap.parse_args(argv)

    try:
        from docx import Document
        from docx.shared import Cm, Pt
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
    except ImportError:
        print("E: 需要 python-docx", file=sys.stderr)
        return 2

    tdir = Path(a.template)
    spec_path = tdir / "template.yaml"
    if not spec_path.exists():
        print(f"E: 缺 {spec_path}；先跑 template_import.py", file=sys.stderr)
        return 2
    t = load_yaml(spec_path)
    page, styles = t.get("page") or {}, t.get("styles") or {}
    body_spec, h1 = styles.get("body"), styles.get("h1")
    if not body_spec or not h1:
        print("E: template.yaml 缺 body/h1 规格", file=sys.stderr)
        return 1

    draft = Path(a.draft)
    if not draft.exists():
        print(f"E: 找不到 {draft}", file=sys.stderr)
        return 2
    paper = load_yaml(Path(a.paper)) if a.paper else {}
    meta = (paper.get("paper") or {}) if paper else {}

    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(page.get("width_cm", 21.0))
    sec.page_height = Cm(page.get("height_cm", 29.7))
    m = page.get("margins_cm") or {}
    sec.left_margin = Cm(m.get("left", 2.0))
    sec.right_margin = Cm(m.get("right", 2.0))
    sec.top_margin = Cm(m.get("top", 2.0))
    sec.bottom_margin = Cm(m.get("bottom", 2.0))

    normal = doc.styles["Normal"]
    if body_spec.get("size_pt"):
        normal.font.size = Pt(body_spec["size_pt"])
    if body_spec.get("latin"):
        normal.font.name = body_spec["latin"]
    nrpr = normal.element.get_or_add_rPr()
    nrf = nrpr.find(qn("w:rFonts"))
    if nrf is None:
        nrf = OxmlElement("w:rFonts")
        nrpr.append(nrf)
    if body_spec.get("latin"):
        nrf.set(qn("w:ascii"), body_spec["latin"])
        nrf.set(qn("w:hAnsi"), body_spec["latin"])
    if body_spec.get("east_asia"):
        nrf.set(qn("w:eastAsia"), body_spec["east_asia"])

    for role, style_name in ROLE_TO_STYLE.items():
        sp = styles.get(role)
        if not sp:
            continue
        st = doc.styles[style_name]
        if sp.get("size_pt"):
            st.font.size = Pt(sp["size_pt"])
        if sp.get("bold") is not None:
            st.font.bold = sp["bold"]
        if sp.get("latin"):
            st.font.name = sp["latin"]
        srpr = st.element.get_or_add_rPr()
        srf = srpr.find(qn("w:rFonts"))
        if srf is None:
            srf = OxmlElement("w:rFonts")
            srpr.append(srf)
        if sp.get("east_asia"):
            srf.set(qn("w:eastAsia"), sp["east_asia"])

    base_path = tdir / (t.get("template", {}).get("base") or "base.docx")
    base = Document(str(base_path)) if base_path.exists() else None
    copied = 0

    if a.cover:
        for text, size, bold, center in (
            ("东南大学", 26, True, True),
            ("毕业设计（论文）", 22, True, True),
            (meta.get("title") or draft.stem, 18, True, True),
            ("", 12, False, True),
            (f"学号：{meta.get('student_id', '')}", 14, False, True),
            (f"姓名：{meta.get('author', '')}", 14, False, True),
            (f"专业：{meta.get('major', '')}", 14, False, True),
            (f"指导教师：{meta.get('supervisor', '')}", 14, False, True),
            ("", 12, False, True),
            (meta.get("date", ""), 14, False, True),
        ):
            p = doc.add_paragraph()
            if center:
                from docx.enum.text import WD_ALIGN_PARAGRAPH
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(text)
            r.font.size = Pt(size)
            r.font.bold = bold
        doc.add_page_break()

    if base is not None:
        copied += copy_region(doc, base, r"独创性声明", r"使用授权声明")
        copied += copy_region(doc, base, r"使用授权声明", r"AI\s*工具使用情况")
        copied += copy_region(doc, base, r"AI\s*工具使用情况", r"摘\s{2,}要")
        doc.add_page_break()

    in_toc = False
    lines = 0
    for raw in draft.read_text(encoding="utf-8-sig").splitlines():
        line = raw.rstrip()
        mh = MD_HEAD.match(line)
        if mh:
            level, text = len(mh.group(1)), mh.group(2).strip()
            if TOC_TITLE.match(text):
                sp = styles.get("h1") or body_spec
                par = doc.add_paragraph(style="Heading 1")
                r = par.add_run(text)
                set_run_font(r, sp.get("latin"), sp.get("east_asia"), sp.get("size_pt"), sp.get("bold"))
                set_para(par, sp)
                add_toc(doc)
                in_toc = True
                continue
            in_toc = False
            role = {1: "h1", 2: "h2", 3: "h3"}[level]
            sp = styles.get(role) or body_spec
            par = doc.add_paragraph(style=ROLE_TO_STYLE.get(role, "Normal"))
            r = par.add_run(text)
            set_run_font(r, sp.get("latin"), sp.get("east_asia"), sp.get("size_pt"), sp.get("bold"))
            set_para(par, sp)
            continue
        if in_toc or not line.strip():
            continue
        par = doc.add_paragraph(style="Normal")
        r = par.add_run(line.strip())
        set_run_font(r, body_spec.get("latin"), body_spec.get("east_asia"), body_spec.get("size_pt"), None)
        set_para(par, body_spec)
        lines += 1

    add_page_number_footer(sec)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    print(f"[OK] {out}  正文段 {lines}  复制结构件 {copied}")
    print(f"       标题角色：{[r for r in ROLE_TO_STYLE if r in styles]}")
    if not base_path.exists():
        print("[WARN] 无 base.docx：声明/授权/AI 表未复制，需用户补")
    print("[NOTE] 目录是 Word 域，打开后右键「更新域」；页码已加在页脚")
    return 0


if __name__ == "__main__":
    sys.exit(main())
