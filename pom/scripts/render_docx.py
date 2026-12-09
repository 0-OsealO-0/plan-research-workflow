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
import subprocess
import sys
from pathlib import Path

from docx.oxml import OxmlElement
from docx.oxml.ns import qn

MD_HEAD = re.compile(r"^(#{1,3})\s+(.+)$")
TOC_TITLE = re.compile(r"^目\s{2,}录$")
TYPE_ZH = {"J": "J", "C": "C", "M": "M", "D": "D", "R": "R", "EB": "EB/OL", "S": "S"}


def md_strip(s: str) -> str:
    """去掉行内 markdown（**粗体**、`代码`），docx 里不该出现星号。"""
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    return s.replace("**", "")


def gbt_entry(row: dict, idx: int) -> str:
    """citations.csv 一行 → 一条 GB/T 7714 风格条目（只拼已有字段，不补编）。"""
    authors = (row.get("authors") or "").replace(";", ",").strip().rstrip(".")
    title = (row.get("title") or "").strip()
    venue = (row.get("venue") or "").strip()
    year = (row.get("year") or "").strip()
    vol = (row.get("volume_issue") or "").strip()
    page = (row.get("page") or "").strip()
    doc_type = TYPE_ZH.get((row.get("type") or "").strip().upper(), "J")
    tail = venue
    if vol:
        tail += f", {vol}"
    if page:
        tail += f": {page}"
    head = f"[{idx}] {authors}. {title}[{doc_type}]. "
    return head + f"{tail}, {year}." if tail else head + f"{year}."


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
    from docx.oxml.ns import qn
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
            # 直接深拷 base.docx 的 w:tbl 会让 Word 报「文件已损坏」（跨文档的 tblPr/网格/合并信息不兼容），
            # 改为按行重建：只保文字，保证结构干净。
            rows = obj._tbl.findall(qn("w:tr"))
            ncols = max((len(r.findall(qn("w:tc"))) for r in rows), default=0)
            if rows and ncols:
                newt = dst.add_table(rows=len(rows), cols=ncols)
                for i, r in enumerate(rows):
                    for j, tc in enumerate(r.findall(qn("w:tc"))):
                        if j < ncols:
                            newt.cell(i, j).text = "".join(tc.itertext()).strip()
        copied += 1
    return copied


def _ensure_toc_field(doc, levels="1-3"):
    """锚点拼接后，若正文里没有 TOC 域，就在「目录」标题后补一个。"""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    xml = doc.element.xml
    if "TOC \\o" in xml or "TOC \\" in xml:
        return False
    idx = None
    for i, p in enumerate(doc.paragraphs):
        if TOC_TITLE.match(p.text.strip()):
            idx = i
            break
    if idx is None:
        return False
    anchor_p = doc.paragraphs[idx]
    new_p = OxmlElement("w:p")
    anchor_p._element.addnext(new_p)
    from docx.text.paragraph import Paragraph
    holder = Paragraph(new_p, anchor_p._parent)
    run = holder.add_run()
    r1 = OxmlElement("w:fldChar"); r1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = f' TOC \\o "{levels}" \\h \\z \\u '
    r2 = OxmlElement("w:fldChar"); r2.set(qn("w:fldCharType"), "separate")
    t = OxmlElement("w:t"); t.text = "（右键 → 更新域 生成目录）"
    r3 = OxmlElement("w:fldChar"); r3.set(qn("w:fldCharType"), "end")
    run._r.append(r1); run._r.append(it); run._r.append(r2); run._r.append(t); run._r.append(r3)
    return True


def add_toc(doc, levels="1-3"):
    """插入 Word 复合域目录（fldChar begin/instrText/separate/end），Word 打开后可一键更新。"""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    par = doc.add_paragraph()

    def _run(child, text=None, attr=None):
        r = OxmlElement("w:r")
        el = OxmlElement(child)
        if attr is not None:
            el.set(qn("w:fldCharType"), attr)
        elif text is not None:
            el.set(qn("xml:space"), "preserve")
            el.text = text
        r.append(el)
        par._p.append(r)

    _run("w:fldChar", attr="begin")
    _run("w:instrText", text=f' TOC \\o "{levels}" \\h \\z \\u ')
    _run("w:fldChar", attr="separate")
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "（右键 → 更新域 生成目录）"
    r.append(t)
    par._p.append(r)
    _run("w:fldChar", attr="end")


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


CAPTION_RE = re.compile(r"(图|表)\s*(\d+)\s*[-–—]\s*(\d+)")



def norm_caption(text):
    """统一图/表编号空格：图1-2 / 图 1—2 → 图 1-2。"""
    return CAPTION_RE.sub(lambda m: f"{m.group(1)} {m.group(2)}-{m.group(3)}", text)


def _fld(par, instr, result):
    r = par.add_run()
    b = OxmlElement("w:fldChar"); b.set(qn("w:fldCharType"), "begin")
    i = OxmlElement("w:instrText"); i.set(qn("xml:space"), "preserve"); i.text = " " + instr.strip() + " "
    s = OxmlElement("w:fldChar"); s.set(qn("w:fldCharType"), "separate")
    tx = OxmlElement("w:t"); tx.text = result
    e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), "end")
    for el in (b, i, s, tx, e):
        r._r.append(el)
    return r


def _bmk_start(name, bid):
    el = OxmlElement("w:bookmarkStart"); el.set(qn("w:id"), str(bid)); el.set(qn("w:name"), name)
    return el


def _bmk_end(bid):
    el = OxmlElement("w:bookmarkEnd"); el.set(qn("w:id"), str(bid))
    return el


def _seq_reset_chapters(doc):
    n = 0
    for par in doc.paragraphs:
        try:
            st = par.style.name
        except Exception:  # noqa: BLE001
            continue
        if st.startswith("Heading") and re.match(r"^第[一二三四五六七八九十\d]+章", par.text.strip()):
            _fld(par, "SEQ eq \\r 0 \\h", "")
            n += 1
    return n


def _link_eq_refs(doc, skip, num2bm):
    pat = re.compile(r"（(\d+)-(\d+)）")
    linked = 0
    for par in doc.paragraphs:
        if par._p in skip:
            continue
        for run in list(par.runs):
            txt = run.text or ""
            m = pat.search(txt)
            if not m:
                continue
            key = f"{m.group(1)}-{m.group(2)}"
            if key not in num2bm:
                continue
            before, after = txt[:m.start()], txt[m.end():]
            run.text = before
            hl = OxmlElement("w:hyperlink"); hl.set(qn("w:anchor"), num2bm[key])
            fld = OxmlElement("w:fldSimple"); fld.set(qn("w:instr"), f" REF {num2bm[key]} \\h ")
            r = OxmlElement("w:r"); tx = OxmlElement("w:t"); tx.text = m.group(0); r.append(tx); fld.append(r); hl.append(fld)
            run._r.addnext(hl)
            if after:
                r2 = OxmlElement("w:r"); t2 = OxmlElement("w:t"); t2.text = after; r2.append(t2)
                for rpr in run._r.findall(qn("w:rPr")):
                    r2.insert(0, rpr)
                hl.addnext(r2)
            linked += 1
            break
    return linked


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


def drop_extra_sections(path: str, allowed: set) -> int:
    """按模板白名单剥离额外一级节（校内版去掉期刊附加节）。返回删除段数。"""
    from docx import Document

    doc = Document(path)
    KNOWN = re.compile(r"^(第[一二三四五六七八九十百]+章|附\s*录|参考文献|致谢|后\s*记|结\s*论|总\s*结|目\s*录|摘\s*要|ABSTRACT|独创性声明|使用授权|AI\s*工具|关键词)")

    def is_h1(p):
        return p.style is not None and p.style.name in ("Heading 1", "标题 1") and p.text.strip()

    def keep(text):
        return bool(KNOWN.match(text)) or text.strip() in allowed

    body = doc.element.body
    removed = 0
    while True:
        paras = list(doc.paragraphs)
        hit = next((i for i, p in enumerate(paras) if is_h1(p) and not keep(p.text.strip())), None)
        if hit is None:
            break
        j = hit
        while j < len(paras):
            q = paras[j]
            if j > hit and is_h1(q) and keep(q.text.strip()):
                break
            body.remove(q._p)
            removed += 1
            j += 1
    if removed:
        doc.save(path)
    return removed


def _clear_body(doc):
    from docx.oxml.ns import qn
    """清空正文，保留 sectPr / 页眉页脚 / 样式。"""
    body = doc.element.body
    for child in list(body):
        if child.tag == qn("w:sectPr"):
            continue
        body.remove(child)


def _set_lang_zh(doc, east="zh-CN", latin="en-US"):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    """docDefaults 的语言标记改成 zh-CN，避免 CJK 落进日文字体槽（ＭＳ 明朝）。"""
    st = doc.styles.element
    dd = st.find(qn("w:docDefaults"))
    if dd is None:
        dd = OxmlElement("w:docDefaults")
        st.insert(0, dd)
    rprd = dd.find(qn("w:rPrDefault"))
    if rprd is None:
        rprd = OxmlElement("w:rPrDefault")
        dd.insert(0, rprd)
    rpr = rprd.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        rprd.append(rpr)
    lang = rpr.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang")
        rpr.append(lang)
    lang.set(qn("w:val"), latin)
    lang.set(qn("w:eastAsia"), east)


def _force_font(style, ascii_name, east_name):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    rpr = style.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    if ascii_name:
        rf.set(qn("w:ascii"), ascii_name)
        rf.set(qn("w:hAnsi"), ascii_name)
    if east_name:
        rf.set(qn("w:eastAsia"), east_name)


def _force_black(style):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    rpr = style.element.get_or_add_rPr()
    col = rpr.find(qn("w:color"))
    if col is None:
        col = OxmlElement("w:color")
        rpr.append(col)
    for attr in ("w:themeColor", "w:themeShade", "w:themeTint"):
        if col.get(qn(attr)) is not None:
            del col.attrib[qn(attr)]
    col.set(qn("w:val"), "000000")




def _para_text(doc, el):
    from docx.text.paragraph import Paragraph
    return Paragraph(el, doc).text.strip()


def _find_anchor(doc, pattern, after=-1):
    for i, el in enumerate(list(doc.element.body)):
        if i <= after:
            continue
        if el.tag.endswith("}p"):
            from docx.text.paragraph import Paragraph
            par = Paragraph(el, doc)
            if par.style.name.lower().startswith("toc"):
                continue
            if re.search(pattern, par.text.strip()):
                return i, el
    return None, None


def _strip_comments(path):
    """模板自带的批注会在页面右侧显示批注框，定稿前清掉（正文不变）。"""
    import shutil
    import zipfile
    tmp = Path(str(path) + ".tmp.docx")
    drop = ("word/comments.xml", "word/commentsExtended.xml", "word/commentsIds.xml", "word/people.xml")
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            if item.filename in drop:
                continue
            data = zin.read(item.filename)
            _is_xml = item.filename == "[Content_Types].xml" or (
                item.filename.startswith("word/") and item.filename.lower().endswith(".xml"))
            if _is_xml:
                text = data.decode("utf-8", "ignore")
                for tag in ("commentRangeStart", "commentRangeEnd", "commentReference"):
                    text = re.sub(r"<w:" + tag + r"[^>]*/>", "", text)
                    text = re.sub(r"<w:" + tag + r"[^>]*>.*?</w:" + tag + r">", "", text, flags=re.S)
                data = text.encode("utf-8")
            zout.writestr(item, data)
    shutil.move(str(tmp), str(path))
    return True


def _repair_after_word(path):
    """Word 存盘会把 Normal 的中文字体改写掉，这里补回来（只动样式，不动内容）。"""
    from docx import Document as _Doc
    d = _Doc(str(path))
    try:
        st = d.styles["Normal"]
        _force_font(st, "Times New Roman", "宋体")
        for name, font in (("Heading 1", "黑体"), ("Heading 2", "黑体"), ("Heading 3", "黑体")):
            try:
                _force_font(d.styles[name], "Times New Roman", font)
            except KeyError:
                pass
        d.save(str(path))
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[WARN] Word 存盘后样式修复失败：{e}")
        return False


def _remap_rels(el, src_part, dst_part):
    """把从 scratch 复制过来的元素上的 r:id/r:embed 关系改绑到 target 的 part，否则图片丢。"""
    from docx.oxml.ns import qn as _qn
    for node in el.iter():
        for attr in (_qn("r:embed"), _qn("r:link"), _qn("r:id")):
            rid = node.get(attr)
            if not rid or rid not in src_part.rels:
                continue
            rel = src_part.rels[rid]
            if rel.is_external:
                new = dst_part.relate_to(rel.target_ref, rel.reltype, is_external=True)
            else:
                new = dst_part.relate_to(rel.target_part, rel.reltype)
            node.set(attr, new)


def _splice_zones(target, scratch):
    """把 scratch 里 摘要/ABSTRACT/目录/正文/参考文献 五个区段的元素搬进 target 的同名区段。"""
    import copy as _copy
    zones = [
        (r"^摘[\s\u3000]*要", r"^ABSTRACT", False),
        (r"^ABSTRACT", r"^目[\s\u3000]*录", False),
        (r"^目[\s\u3000]*录", r"^第[一二三四五六七八九十]+章", False),
        (r"^第[一二三四五六七八九十]+章", r"^参考文献", True),
        (r"^参考文献", r"^附\s*录", False),
    ]
    moved = 0
    for pat_a, pat_b, replace_anchor in zones:
        ta, _ = _find_anchor(target, pat_a)
        tb, eb = _find_anchor(target, pat_b, ta if ta is not None else -1)
        sa, _ = _find_anchor(scratch, pat_a)
        sb, _ = _find_anchor(scratch, pat_b, sa if sa is not None else -1)
        if None in (ta, tb):
            continue
        lo = ta if replace_anchor else ta + 1
        W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        for el in list(target.element.body)[lo:tb]:
            if el.find(f".//{W}sectPr") is not None:
                continue  # 承载分节符的段落必须保留，否则页眉/页码会跟着丢
            el.getparent().remove(el)
        if sa is None or sb is None:
            continue
        _start = sa if replace_anchor else sa + 1
        for el in list(scratch.element.body)[_start:sb]:
            new = _copy.deepcopy(el)
            _remap_rels(new, scratch.part, target.part)
            eb.addprevious(new)
            moved += 1
    return moved


def _drop_empty_headings(doc):
    """底版里用作分隔的空标题会在目录里生成空条目，删掉。"""
    n = 0
    for p in list(doc.paragraphs):
        try:
            style = p.style.name if p.style is not None else ""
        except Exception:  # noqa: BLE001
            continue
        if style.startswith("Heading") and not p.text.strip():
            p._p.getparent().remove(p._p)
            n += 1
    return n


def _trim_tail(doc, keep_appendix=False):
    """源稿没有附录/致谢时，删掉底版里的样例内容，只留下可识别的占位。"""
    from docx.text.paragraph import Paragraph

    ai, ea = _find_anchor(doc, r"^附\s*录")
    ti, et = _find_anchor(doc, r"^致\s{2,}谢")
    if ai is not None and ti is not None and ai < ti:
        for el in list(doc.element.body)[ai + 1:ti]:
            el.getparent().remove(el)
        if not keep_appendix:
            ea.getparent().remove(ea)
            ph = doc.add_paragraph("（本论文无附录）", style="Normal")
            doc.element.body.append(ph._element)
    ti, et = _find_anchor(doc, r"^致\s{2,}谢")
    if ti is None:
        return
    for el in list(doc.element.body)[ti + 1:]:
        if el.tag.endswith("}sectPr"):
            break
        if el.tag.endswith("}p"):
            txt = Paragraph(el, doc).text.strip()
            style = Paragraph(el, doc).style.name
            if style.startswith("Heading"):
                break
            if txt in ("（致谢）", ""):
                continue
            el.getparent().remove(el)
    par = doc.add_paragraph("（致谢）", style="Normal")
    et.addnext(par._element)


def _fill_cover(doc, title, spec, meta):
    if not title or not doc.tables:
        return
    cell = doc.tables[0].rows[0].cells[0]
    cell.text = ""
    par = cell.paragraphs[0]
    par.alignment = 1
    par.add_run("")
    r = par.runs[0]
    r.text = title
    set_run_font(r, None, "黑体", 22.0, True)
    labels = {"学号": "学", "姓名": "姓", "学院": "学\u9662", "专业": "专", "指导教师": "指导", "起止日期": "起止"}
    fields = (spec or {}).get("fields") or {}
    if len(doc.tables) < 2:
        return
    for row in doc.tables[1].rows:
        lab = row.cells[0].text.strip().replace(" ", "")
        for key, prefix in labels.items():
            if not lab.startswith(prefix):
                continue
            val = str(fields.get(key) or meta.get(key) or "").strip()
            if not val:
                continue
            c = row.cells[1]
            c.text = ""
            rr = c.paragraphs[0].add_run(val)
            set_run_font(rr, "Times New Roman", "宋体", 12.0, None)
            break


def _fix_pagination(doc, rules=None):
    """分页整洁（可用 template.rules.pagination 关闭单项）：
    标题不落页底、图与图注同页、表格行不跨页、表头跨页重复、寡行控制。"""
    import re as _re
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    pg = (rules or {}).get("pagination") or {}

    def _flag(pPr, tag):
        if pPr.find(qn(tag)) is not None:
            return
        el = OxmlElement(tag)
        anchor = pPr.find(qn("w:pStyle"))
        pos = list(pPr).index(anchor) + 1 if anchor is not None else 0
        pPr.insert(pos, el)

    if pg.get("keep_headings", True) or pg.get("keep_figures", True):
        for p in doc.paragraphs:
            name = (p.style.name or "").lower()
            pPr = p._p.get_or_add_pPr()
            if pg.get("keep_headings", True) and name.startswith("heading"):
                _flag(pPr, "w:keepNext")
                _flag(pPr, "w:keepLines")
            if pg.get("keep_figures", True) and p._p.findall(".//" + qn("w:drawing")):
                _flag(pPr, "w:keepNext")          # 图与图注同页
            if pg.get("keep_figures", True) and _re.match(r"^\s*(图|表)\s*\d+-\d+", p.text or ""):
                _flag(pPr, "w:keepLines")

    if pg.get("table_rows", True):
        for tbl in doc.tables:
            for i, row in enumerate(tbl.rows):
                trPr = row._tr.get_or_add_trPr()
                if trPr.find(qn("w:cantSplit")) is None:
                    trPr.insert(0, OxmlElement("w:cantSplit"))
                if pg.get("repeat_table_header", True) and i == 0 \
                        and trPr.find(qn("w:tblHeader")) is None:
                    trPr.insert(1, OxmlElement("w:tblHeader"))

    if pg.get("widow_control", True):
        try:
            norm = doc.styles["Normal"].element.get_or_add_pPr()
            if norm.find(qn("w:widowControl")) is None:
                norm.insert(0, OxmlElement("w:widowControl"))
        except KeyError:
            pass

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", required=True)
    ap.add_argument("--template", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--paper")
    ap.add_argument("--citations", help="citations.csv；有则据此生成参考文献，不编造")
    ap.add_argument("--title", help="封面题名；缺省用 paper.yaml 的 title，再缺省用稿件首行小标题")
    ap.add_argument("--cover", type=int, default=None, choices=[0, 1])
    ap.add_argument("--keywords", default=None,
                    help="源稿缺「关键词」行时，渲染时补这一行（如 \"a；b；c\"）")
    ap.add_argument("--drop-extra", action="store_true", help="按模板 rules.allowed_extra_sections 剥离额外一级节")
    ap.add_argument("--no-normalize-captions", action="store_true", help="不统一图/表编号空格（默认统一为「图 1-1」）")
    ap.add_argument("--strip-comments", action="store_true", help="清掉模板自带批注（右侧批注框）")
    ap.add_argument("--update-toc", action="store_true", help="渲染后用 Word COM 更新目录与域（需已安装 Word）")
    ap.add_argument("--skip-toc", action="store_true", help="不插目录域（调试用）")
    ap.add_argument("--math", choices=["auto", "text", "office"], default="auto",
                    help="公式转换策略：auto=内置子集（默认）；office=latex2mathml+Office XSL；text=纯文本")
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

    DEFAULT_DROP = {"作者贡献", "数据可用性", "利益冲突", "基金资助", "Highlights", "Graphical abstract"}
    STRUCT_HEAD = re.compile(r"^(第[一二三四五六七八九十]+章|摘[\s\u3000]*要|ABSTRACT|目[\s\u3000]*录|参考文献|附[\s\u3000]*录|致[\s\u3000]*谢|关键词|Key\s*words)")

    draft = Path(a.draft)
    if not draft.exists():
        print(f"E: 找不到 {draft}", file=sys.stderr)
        return 2
    paper = load_yaml(Path(a.paper)) if a.paper else {}
    _fig_origin = {}
    for _f in (paper.get("figures") or []):
        _fp = str(_f.get("file") or _f.get("path") or "")
        if _fp:
            _fig_origin[Path(_fp).name] = _f.get("origin")
    meta = (paper.get("paper") or {}) if paper else {}
    draft_text = draft.read_text(encoding="utf-8-sig")
    if a.drop_extra:
        allowed = set(((t.get("rules") or {}).get("allowed_extra_sections") or []))
        drop_set = set(((t.get("rules") or {}).get("drop_sections") or [])) | DEFAULT_DROP
        drop_set -= allowed
        kept, dropped = [], []
        for block in re.split(r"(?m)^(?=# )", draft_text):
            m = re.match(r"#\s+(.+)", block)
            title = m.group(1).strip() if m else ""
            if title and title in drop_set:
                dropped.append(title)
                continue
            kept.append(block)
        draft_text = "".join(kept)
        if dropped:
            print(f"[drop-extra] 源稿剥离（渲染前）：{dropped}")
    sections = t.get("sections") or []
    rules = {**(t.get("rules") or {}), **((t.get("template") or {}).get("rules") or {})}
    want_cover = a.cover if a.cover is not None else (1 if rules.get("cover", True) else 0)
    has_toc_src = bool(re.search(r"^#{1,3}\s*目\s{2,}录\s*$", draft_text, re.M))
    has_refs_src = bool(re.search(r"^#{1,3}\s*参考文献\s*$", draft_text, re.M))
    need_toc = ("toc" in sections or bool((t.get("rules") or {}).get("toc"))) and not has_toc_src
    need_refs = "references" in sections and not has_refs_src
    cit_rows = []
    if a.citations and Path(a.citations).exists():
        import csv
        with open(a.citations, encoding="utf-8-sig", newline="") as f:
            cit_rows = [{k.strip(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]

    base_path = tdir / (t.get("template", {}).get("base") or "base.docx")
    base = Document(str(base_path)) if base_path.exists() else None
    doc = Document(str(base_path)) if base_path.exists() else Document()
    if base_path.exists():
        _clear_body(doc)
    _set_lang_zh(doc)
    sec = doc.sections[0]
    sec.page_width = Cm(page.get("width_cm", 21.0))
    sec.page_height = Cm(page.get("height_cm", 29.7))
    m = page.get("margins_cm") or {}
    sec.left_margin = Cm(m.get("left", 2.0))
    sec.right_margin = Cm(m.get("right", 2.0))
    sec.top_margin = Cm(m.get("top", 2.0))
    sec.bottom_margin = Cm(m.get("bottom", 2.0))

    _force_font(doc.styles["Normal"], body_spec.get("latin") or "Times New Roman",
                body_spec.get("east_asia") or "宋体")
    for _r, _s in (("h1", "Heading 1"), ("h2", "Heading 2"), ("h3", "Heading 3")):
        if _s in [x.name for x in doc.styles]:
            _sp = styles.get(_r) or {}
            _force_font(doc.styles[_s], _sp.get("latin"), _sp.get("east_asia") or "黑体")
            _force_black(doc.styles[_s])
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

    copied = 0

    def inject_keywords(text: str) -> bool:
        """源稿没有「关键词」行时，插到摘要段之后、下一个标题之前。"""
        ps = doc.paragraphs
        start = None
        for i, p in enumerate(ps):
            t = p.text.strip()
            if re.match(r"^摘\s*要\s*$", t) or t.startswith("摘要"):
                start = i
                break
        if start is None:
            return False
        j = start + 1
        while j < len(ps):
            st = ps[j].style.name if ps[j].style is not None else ""
            t = ps[j].text.strip()
            if st.startswith("Heading") or re.match(r"^(第[一二三四五六七八九十]+章|ABSTRACT)", t):
                break
            j += 1
        par = doc.add_paragraph(style="Normal")
        r = par.add_run(text)
        set_run_font(r, body_spec.get("latin"), body_spec.get("east_asia"), body_spec.get("size_pt"), None)
        set_para(par, body_spec)
        if j < len(ps):
            ps[j]._p.addprevious(par._p)
        return True

    def add_md_table(block_lines, spec):
        """Markdown 竖线表 → 三线表：上下粗线、表头下细线、无竖线、五号字。"""
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        def cells(t):
            return [c.strip() for c in t.strip().strip("|").split("|")]

        rows = [cells(b) for b in block_lines]
        rows = [r for r in rows if not all(re.fullmatch(r":?-{2,}:?", c or "-") for c in r)]
        if not rows:
            return
        ncol = max(len(r) for r in rows)
        tbl = doc.add_table(rows=len(rows), cols=ncol)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        borders = OxmlElement("w:tblBorders")
        for edge, sz in (("top", 12), ("bottom", 12)):
            el = OxmlElement("w:" + edge)
            el.set(qn("w:val"), "single"); el.set(qn("w:sz"), str(sz))
            el.set(qn("w:color"), "000000"); el.set(qn("w:space"), "0")
            borders.append(el)
        for edge in ("left", "right", "insideV", "insideH"):
            el = OxmlElement("w:" + edge)
            el.set(qn("w:val"), "none")
            borders.append(el)
        tbl._tbl.tblPr.append(borders)
        for ri, row in enumerate(rows):
            for ci in range(ncol):
                cell = tbl.cell(ri, ci)
                cell.text = ""
                par = cell.paragraphs[0]
                run = par.add_run(row[ci] if ci < len(row) else "")
                set_run_font(run, spec.get("latin"), spec.get("east_asia"), 10.5, True if ri == 0 else None)
                par.alignment = WD_ALIGN_PARAGRAPH.CENTER if ri == 0 else WD_ALIGN_PARAGRAPH.LEFT
        for ci in range(ncol):
            tcpr = tbl.cell(0, ci)._tc.get_or_add_tcPr()
            tcb = OxmlElement("w:tcBorders")
            el = OxmlElement("w:bottom")
            el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "6"); el.set(qn("w:color"), "000000")
            tcb.append(el)
            tcpr.append(tcb)

    def add_h1_block(text):
        sp = h1
        par = doc.add_paragraph(style="Heading 1")
        r = par.add_run(text)
        set_run_font(r, sp.get("latin"), sp.get("east_asia"), sp.get("size_pt"), sp.get("bold"))
        set_para(par, sp)
        return par

    cover_title = a.title or meta.get("title")
    if not cover_title:
        cover_title = "（题名待填）"
        print("[WARN] 封面题名缺失：请用 --title 或 paper.yaml 的 title", file=sys.stderr)

    if want_cover:
        for text, size, bold, center in (
            ("东南大学", 26, True, True),
            ("毕业设计（论文）", 22, True, True),
            (cover_title, 18, True, True),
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
            r.font.name = "黑体" if bold else "宋体"
            rr = r._element.get_or_add_rPr()
            rf = rr.find(qn("w:rFonts"))
            if rf is None:
                rf = OxmlElement("w:rFonts")
                rr.insert(0, rf)
            rf.set(qn("w:eastAsia"), "黑体" if bold else "宋体")
        doc.add_page_break()

    if base is not None:
        copied += copy_region(doc, base, r"独创性声明", r"使用授权声明")
        copied += copy_region(doc, base, r"使用授权声明", r"AI\s*工具使用情况")
        copied += copy_region(doc, base, r"AI\s*工具使用情况", r"摘\s{2,}要")
        doc.add_page_break()

    pending_toc = need_toc
    pending_refs = need_refs
    in_toc = False
    lines = 0

    def emit_refs():
        doc.add_page_break()
        add_h1_block("参考文献")
        if cit_rows:
            for i, row in enumerate(cit_rows, 1):
                par = doc.add_paragraph(style="Normal")
                r = par.add_run(gbt_entry(row, i))
                set_run_font(r, body_spec.get("latin"), body_spec.get("east_asia"), body_spec.get("size_pt"), None)
                set_para(par, body_spec)
        else:
            par = doc.add_paragraph(style="Normal")
            r = par.add_run("（参考文献待补：draft 无「参考文献」节，且未提供 --citations）")
            set_run_font(r, body_spec.get("latin"), body_spec.get("east_asia"), body_spec.get("size_pt"), None)
            print("[WARN] 参考文献缺失：draft 无该节且未给 --citations", file=sys.stderr)

    EQ_RE = re.compile(r"^\$\$(?:\[([A-Za-z0-9_\-]+)\])?\s*(.+?)\s*\$\$$")
    EQ_REF = re.compile(r"@eq:([A-Za-z0-9_\-]+)")
    CH_RE = re.compile(r"^第([一二三四五六七八九十\d]+)章")

    def _ch_num(txt):
        s = CH_RE.match(txt)
        if not s:
            return None
        v = s.group(1)
        cn = "零一二三四五六七八九十"
        if v.isdigit():
            return int(v)
        if v == "十":
            return 10
        if "十" in v:
            a, b = v.split("十")
            return (cn.index(a) if a else 1) * 10 + (cn.index(b) if b else 0)
        return cn.index(v)

    eq_map, eq_seq, eq_live, cur_ch = {}, {}, {}, [0]
    num2bm, _eq_paras = {}, []
    for _ln in draft_text.splitlines():
        _lm = MD_HEAD.match(_ln)
        if _lm and len(_lm.group(1)) == 1:
            _c = _ch_num(md_strip(_lm.group(2).strip()))
            if _c:
                cur_ch[0] = _c
            continue
        _em = EQ_RE.match(_ln.strip())
        if _em:
            _k = cur_ch[0] or 1
            eq_seq[_k] = eq_seq.get(_k, 0) + 1
            if _em.group(1):
                eq_map[_em.group(1)] = f"{_k}-{eq_seq[_k]}"

    def _eqref(txt):
        return EQ_REF.sub(lambda m: f"（{eq_map[m.group(1)]}）" if m.group(1) in eq_map else m.group(0), txt)

    raw_lines = draft_text.splitlines()
    _i = 0
    while _i < len(raw_lines):
        raw = raw_lines[_i]
        _i += 1
        line = raw.rstrip()
        mh = MD_HEAD.match(line)
        if mh:
            level, text = len(mh.group(1)), md_strip(mh.group(2).strip())
            if TOC_TITLE.match(text):
                sp = styles.get("h1") or body_spec
                par = doc.add_paragraph(style="Heading 1")
                r = par.add_run(text)
                set_run_font(r, sp.get("latin"), sp.get("east_asia"), sp.get("size_pt"), sp.get("bold"))
                set_para(par, sp)
                if not a.skip_toc:
                    add_toc(doc)
                in_toc = True
                continue
            in_toc = False
            if pending_toc and level == 1 and not re.match(r"^(摘\s*要|ABSTRACT)$", text, re.I):
                add_h1_block("目录")
                if not a.skip_toc:
                    add_toc(doc)
                doc.add_page_break()
                pending_toc = False
            if pending_refs and level == 1 and re.match(r"^附\s*录", text):
                emit_refs()
                pending_refs = False
            if level == 1:
                if _ch_num(text):
                    cur_ch[0] = _ch_num(text)
            role = {1: "h1", 2: "h2", 3: "h3"}[level]
            sp = styles.get(role) or body_spec
            par = doc.add_paragraph(style=ROLE_TO_STYLE.get(role, "Normal"))
            r = par.add_run(text)
            set_run_font(r, sp.get("latin"), sp.get("east_asia"), sp.get("size_pt"), sp.get("bold"))
            set_para(par, sp)
            continue
        if in_toc or not line.strip():
            continue
        if line.strip().startswith("|") and _i < len(raw_lines) and re.match(r"^\s*\|[\s:\-|]+\|\s*$", raw_lines[_i]):
            block = [line.strip()]
            while _i < len(raw_lines) and raw_lines[_i].strip().startswith("|"):
                block.append(raw_lines[_i].strip())
                _i += 1
            add_md_table(block, body_spec)
            lines += 1
            if _i < len(raw_lines) and re.match(r"^\s*注\s*[:：]", raw_lines[_i]):
                note = raw_lines[_i].strip()
                _i += 1
                npar = doc.add_paragraph(style="Normal")
                nr = npar.add_run(note if a.no_normalize_captions else norm_caption(note))
                set_run_font(nr, body_spec.get("latin"), body_spec.get("east_asia"), 9.0, None)
                npar.paragraph_format.first_line_indent = Pt(0)
                npar.paragraph_format.space_before = Pt(0)
                npar.alignment = 0
                lines += 1
            continue
        mi = re.match(r"^!\[[^\]]*\]\(([^)]+)\)\s*$", line.strip())
        if mi:
            from docx.shared import Mm
            img = Path(mi.group(1))
            if not img.is_absolute():
                img = draft.parent / img
            if img.exists():
                wmm = float(((t.get("rules") or {}).get("figure_width_mm")) or 140)
                doc.add_picture(str(img), width=Mm(wmm))
                if _fig_origin.get(img.name) == "generated" and rules.get("declare_generated_figures", True):
                    _note = doc.add_paragraph(style="Normal")
                    _nr = _note.add_run("注：本图为 AI 生成示意图，非实测数据。")
                    set_run_font(_nr, body_spec.get("latin"), body_spec.get("east_asia"), 9.0, None)
                    _note.paragraph_format.first_line_indent = Pt(0)
                lines += 1
            else:
                print(f"[WARN] 图缺失，跳过：{img}", file=sys.stderr)
            continue
        meq = EQ_RE.match(line.strip())
        if meq:
            from docx.enum.text import WD_TAB_ALIGNMENT
            _k = cur_ch[0] or 1
            eq_live[_k] = eq_live.get(_k, 0) + 1
            _label = (meq.group(1) or "").strip()
            _bm = ("eq_" + re.sub(r"[^A-Za-z0-9_]", "_", _label)) if _label else f"eq_n{_k}_{eq_live[_k]}"
            num = f"{_k}-{eq_live[_k]}"
            if _label:
                num2bm[num] = _bm
            par = doc.add_paragraph(style="Normal")
            pf = par.paragraph_format
            pf.first_line_indent = Pt(0)
            cw = int(sec.page_width - sec.left_margin - sec.right_margin)
            pf.tab_stops.add_tab_stop(cw // 2, WD_TAB_ALIGNMENT.CENTER)
            pf.tab_stops.add_tab_stop(cw, WD_TAB_ALIGNMENT.RIGHT)
            _expr = meq.group(2)
            _omml = None
            if a.math == "office" and "\\" in _expr:
                try:
                    from omml import to_omml_office
                    from docx.oxml import parse_xml as _px
                    from docx.oxml.ns import nsdecls as _nd
                    _omml = _px("<m:oMath %s>%s</m:oMath>" % (_nd("m"), to_omml_office(_expr)))
                except Exception as _e:  # noqa: BLE001
                    print(f"[math] office 转换失败，回退内置子集：{_e}", file=sys.stderr)
            if _omml is None and "\\" in _expr:
                try:
                    import sys as _sys
                    from omml import to_omml
                    from docx.oxml import parse_xml as _px
                    from docx.oxml.ns import nsdecls as _nd
                    _inner, _bad = to_omml(_expr)
                    if _bad:
                        print(f"[math] 未支持命令 {sorted(_bad)}：该公式按纯文本保留（不猜）", file=_sys.stderr)
                    else:
                        _omml = _px('<m:oMath %s>%s</m:oMath>' % (_nd("m"), _inner))
                except Exception as _e:  # noqa: BLE001
                    print(f"[math] 公式转换失败，按纯文本保留：{_e}", file=_sys.stderr)
            if _omml is not None:
                par.add_run("\t")
                par._p.append(_omml)
            else:
                r1 = par.add_run("\t" + _expr)
                set_run_font(r1, body_spec.get("latin"), body_spec.get("east_asia"), body_spec.get("size_pt"), None)
            _bid = 70000 + len(_eq_paras) + 1
            par._p.append(_bmk_start(_bm, _bid))
            rp = par.add_run("\t（" + f"{_k}-")
            set_run_font(rp, body_spec.get("latin"), body_spec.get("east_asia"), body_spec.get("size_pt"), None)
            rf = _fld(par, "SEQ eq \\* ARABIC \\* MERGEFORMAT", str(eq_live[_k]))
            set_run_font(rf, body_spec.get("latin"), body_spec.get("east_asia"), body_spec.get("size_pt"), None)
            rc = par.add_run("）")
            set_run_font(rc, body_spec.get("latin"), body_spec.get("east_asia"), body_spec.get("size_pt"), None)
            par._p.append(_bmk_end(_bid))
            _eq_paras.append(par._p)
            lines += 1
            continue
        par = doc.add_paragraph(style="Normal")
        text = _eqref(md_strip(line.strip()))
        r = par.add_run(text if a.no_normalize_captions else norm_caption(text))
        set_run_font(r, body_spec.get("latin"), body_spec.get("east_asia"), body_spec.get("size_pt"), None)
        set_para(par, body_spec)
        lines += 1

    if pending_refs:
        emit_refs()

    if a.keywords and "关键词" not in draft.read_text(encoding="utf-8-sig"):
        ok = inject_keywords(f"关键词：{a.keywords}")
        print(f"[keywords] 源稿缺关键词行，已渲染补入：{a.keywords}" if ok else "[WARN] 没找到摘要段，关键词未补")

    anchored = False
    if base_path.exists():
        try:
            probe = Document(str(base_path))
            need = (r"^摘[\s\u3000]*要", r"^ABSTRACT", r"^参考文献")
            if (all(_find_anchor(probe, p)[0] is not None for p in need)
                    and all(_find_anchor(doc, p)[0] is not None for p in need)):
                tgt = Document(str(base_path))
                _set_lang_zh(tgt)
                _force_font(tgt.styles["Normal"], body_spec.get("latin") or "Times New Roman",
                            body_spec.get("east_asia") or "宋体")
                if body_spec.get("size_pt"):
                    tgt.styles["Normal"].font.size = Pt(body_spec["size_pt"])
                for _r, _s in (("h1", "Heading 1"), ("h2", "Heading 2"), ("h3", "Heading 3")):
                    if _s in [x.name for x in tgt.styles]:
                        _sp = styles.get(_r) or {}
                        _force_font(tgt.styles[_s], _sp.get("latin"), _sp.get("east_asia") or "黑体")
                        _force_black(tgt.styles[_s])
                _fill_cover(tgt, cover_title, t.get("cover") or {}, meta)
                n = _splice_zones(tgt, doc)
                _trim_tail(tgt, keep_appendix=False)
                doc = tgt
                sec = doc.sections[0]
                anchored = True
                if need_toc:
                    _ensure_toc_field(doc)
                    for _p in doc.paragraphs:
                        if TOC_TITLE.match(_p.text.strip()):
                            _p.style = doc.styles["Normal"]
                            break
                print(f"[anchored] 保留模板前置件，拼接 {n} 个正文元素")
        except Exception as e:  # noqa: BLE001
            print(f"[WARN] anchored 拼接失败，退回整篇重建：{e}", file=sys.stderr)

    if not anchored:
        add_page_number_footer(sec)
    _drop_empty_headings(doc)
    _fix_pagination(doc, rules)
    _nreset = _seq_reset_chapters(doc)
    _nlink = _link_eq_refs(doc, set(_eq_paras), num2bm)
    if num2bm:
        print(f"[math] 章节复位 {_nreset} 处，公式引用内链 {_nlink} 处")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    if getattr(a, "strip_comments", False):
        _strip_comments(out)
        print("[clean] 已清除模板批注")
    if a.update_toc:
        script = Path(__file__).with_name("update_toc.ps1")
        import os as _os
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                            "-File", str(script)],
                           env={**_os.environ, "TOC_DOC": str(out)},
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        print("[toc] " + ((r.stdout or r.stderr).strip()[-200:] or f"exit {r.returncode}"))
        if r.returncode == 0:
            _repair_after_word(out)
    if a.drop_extra and not anchored:
        allowed = set(((t.get("rules") or {}).get("allowed_extra_sections") or []))
        n = drop_extra_sections(str(out), allowed)
        print(f"[drop-extra] 剥离额外一级节 {n} 段（白名单 {sorted(allowed) if allowed else '空'}）")
    print(f"[OK] {out}  正文段 {lines}  复制结构件 {copied}")
    print(f"       标题角色：{[r for r in ROLE_TO_STYLE if r in styles]}")
    if not base_path.exists():
        print("[WARN] 无 base.docx：声明/授权/AI 表未复制，需用户补")
    if a.update_toc:
        print("[NOTE] 目录已由 Word 生成（含页码），打开即为成品；页码在页脚")
    else:
        print("[NOTE] 目录是 Word 域，打开后右键「更新域」，或渲染时加 --update-toc 自动生成")
    return 0


if __name__ == "__main__":
    sys.exit(main())






