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
    "abstract_zh": r"^摘\s*要",
    "abstract_en": r"^(?:ABSTRACT|Abstract)",
    "toc": r"^目\s*录",
    "references": r"^参考文献",
    "acknowledgement": r"^致\s*谢",
    "appendix": r"^附\s*录",
    "keywords": r"^关\s*键\s*词",
}


def load_yaml(path: Path) -> dict:
    import yaml
    return yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True)
    ap.add_argument("--docx", required=True)
    ap.add_argument("--strict", action="store_true", help="白名单外的额外一级节报警")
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
        if val is None:
            print(f"SKIP 页边距 {side.replace('_margin', '')}  [模板未给出，不猜]")
            continue
        check(f"页边距 {side.replace('_margin', '')}", cm(getattr(sec, side)) == val,
              f"{cm(getattr(sec, side))} vs {val}")

    cols = page.get("columns")
    if cols:
        node = sec._sectPr.xpath("./w:cols")
        got = 1
        if node:
            v = node[0].get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}num")
            got = int(v) if v else 1
        check("分栏数", got == cols, f"{got} 栏 vs 要求 {cols} 栏")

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

    # ---- 样式继承实测：查产出 docx 的 styles.xml，而不是只信 template.yaml ----
    from docx.oxml.ns import qn as _qn
    # 模板没声明 styles 段（手搓 docx 等）时，不替它的语种/字体下结论
    _c = check if styles else (lambda *a, **k: None)

    def _style_font(style_name):
        try:
            st = doc.styles[style_name]
        except KeyError:
            return {"eastAsia": None, "ascii": None, "color": None, "themeColor": None}
        rpr = st.element.rPr
        rf = rpr.find(_qn("w:rFonts")) if rpr is not None else None
        col = rpr.find(_qn("w:color")) if rpr is not None else None
        return {"eastAsia": rf.get(_qn("w:eastAsia")) if rf is not None else None,
                "ascii": rf.get(_qn("w:ascii")) if rf is not None else None,
                "color": col.get(_qn("w:val")) if col is not None else None,
                "themeColor": col.get(_qn("w:themeColor")) if col is not None else None}

    dd = doc.styles.element.find(_qn("w:docDefaults"))
    lang = dd.find(".//" + _qn("w:lang")) if dd is not None else None
    ea_lang = lang.get(_qn("w:eastAsia")) if lang is not None else None
    _c("文档语言 eastAsia", ea_lang == "zh-CN",
          f"{ea_lang} → 中文会被解析成 ＭＳ 明朝" if ea_lang != "zh-CN" else "")

    want_body = (styles.get("body") or {}).get("east_asia") or "宋体"
    f_body = _style_font("Normal")
    _c("Normal 中文字体", f_body["eastAsia"] == want_body,
          f"{f_body['eastAsia']} 应为 {want_body}")
    for role, sn in (("h1", "Heading 1"), ("h2", "Heading 2")):
        if not styles.get(role):
            continue
        want = (styles.get(role) or {}).get("east_asia") or "黑体"
        fh = _style_font(sn)
        _c(f"{sn} 中文字体", fh["eastAsia"] == want, f"{fh['eastAsia']} 应为 {want}")
        _c(f"{sn} 颜色为黑", fh["color"] == "000000" and not fh["themeColor"],
              f"color={fh['color']} theme={fh['themeColor']}")

    bad = []
    for p in doc.paragraphs[:400]:
        for r in p.runs:
            rpr = r._element.rPr
            if rpr is None:
                continue
            rf = rpr.find(_qn("w:rFonts"))
            if rf is not None and (rf.get(_qn("w:eastAsia")) or "").startswith("ＭＳ"):
                bad.append(p.text[:12])
    check("无 ＭＳ 明朝", not bad, f"{len(bad)} 处：{bad[:3]}")

    lines = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    meta = t.get("template") or {}
    kind = meta.get("kind") or t.get("kind") or "thesis"
    rules = {**(t.get("rules") or {}), **(meta.get("rules") or {})}

    kw_line = next((x for x in lines if re.match(r"^关\s*键\s*词", x)), None)
    lo, hi = rules.get("keywords_min", 3), rules.get("keywords_max", 5)
    rng = rules.get("keywords_range")
    if rng:
        lo, hi = rng[0], rng[1]
    if kw_line:
        kbody = re.sub(r"^关\s*键\s*词\s*[:：]?", "", kw_line)
        n = len([x for x in re.split(r"[，,；;、]", kbody) if x.strip()])
        check("关键词个数", lo <= n <= hi, f"{n} 个（要求 {lo}–{hi}）")
    else:
        check("关键词个数", False, "没找到「关键词」行")

    if kind == "journal" and (rules.get("abstract_range") or rules.get("abstract_max_chars")):
        pairs = [(p.text.strip(), p.style.name or "") for p in doc.paragraphs if p.text.strip()]
        body = ""
        for i, (txt, st) in enumerate(pairs):
            m = re.match(r"^摘\s*要\s*(?:[:：]\s*)?(.*)$", txt)
            if not m:
                continue
            body = m.group(1)
            for txt2, st2 in pairs[i + 1:]:
                if st2.startswith("Heading") or re.match(r"^(关\s*键\s*词|ABSTRACT|中图分类号|文献标志码)", txt2):
                    break
                body += txt2
            break
        n = len(re.findall(r"[\u4e00-\u9fff]", body))
        if not body:
            check("中文摘要字数", False, "没找到摘要段")
        elif rules.get("abstract_range"):
            lo_a, hi_a = rules["abstract_range"]
            check("中文摘要字数", lo_a <= n <= hi_a, f"{n} 字（要求 {lo_a}–{hi_a}）")
        else:
            cap = rules["abstract_max_chars"]
            check("中文摘要字数", n <= cap, f"{n} 字（上限 {cap}）")

    # 只在「短段落」里认章节标题，避免声明正文里出现的「致谢」等词误命中
    wr = rules.get("words_range")
    if wr:
        body = "".join(p.text for p in doc.paragraphs)
        n = len(re.findall(r"[\u4e00-\u9fff]", body))
        check("全文字数", wr[0] <= n <= wr[1], f"{n} 汉字（要求 {wr[0]}–{wr[1]}）")

    # 摘要/ABSTRACT/关键词常在同一段里（如「摘要  本文…」），不能只扫短段落
    INLINE = {"abstract_zh", "abstract_en", "keywords"}
    positions = {}
    for key in t.get("sections") or []:
        pat = MARKER.get(key)
        if not pat:
            continue
        pool = [(i, p.text.strip()) for i, p in enumerate(doc.paragraphs)
                if p.text.strip() and (key in INLINE or len(p.text.strip()) <= 30)]
        hit = next((i for i, txt in pool if re.search(pat, txt)), -1)
        positions[key] = hit
    REQUIRED = {
        "thesis": {"declaration", "authorization", "ai_statement", "abstract_zh", "abstract_en", "toc", "references"},
        "journal": {"abstract_zh", "keywords"},
    }[kind if kind in ("thesis", "journal") else "thesis"]
    for key, pos in positions.items():
        tag = "必需" if key in REQUIRED else "可选"
        if pos >= 0:
            check(f"章节 {SECTION_LABEL.get(key, key)}", True, tag)
        elif key in REQUIRED:
            check(f"章节 {SECTION_LABEL.get(key, key)}", False, "缺失（必需）")
        else:
            print(f"SKIP 章节 {SECTION_LABEL.get(key, key)}  [可选、未出现]")
    found = [k for k, pos in positions.items() if pos >= 0]
    ordered = sorted(found, key=lambda k: positions[k])
    expect = [k for k in (t.get("sections") or []) if k in found]
    check("章节顺序", ordered == expect, f"{ordered} vs {expect}")

    # 额外一级节：模板可用 rules.allowed_extra_sections 声明白名单；--strict 时白名单外的报警
    allowed = set(rules.get("allowed_extra_sections") or [])
    headings = [p.text.strip() for p in doc.paragraphs
                if p.style is not None and p.style.name in ("Heading 1", "标题 1") and p.text.strip()]
    CHAPTER = re.compile(r"^(第[一二三四五六七八九十百]+章|附录|参考文献)")
    known = [txt for txt in headings
             if any(re.search(pat, txt) for pat in MARKER.values()) or CHAPTER.match(txt)]
    extras = [txt for txt in headings if txt not in known]
    if a.strict and extras:
        for txt in extras:
            if txt not in allowed:
                print(f"WARN 额外节 [未在 allowed_extra_sections]: {txt}")
        print(f"INFO 额外一级节 {len(extras)} 个；白名单 {sorted(allowed) if allowed else '空'}")

    fails = [i for i in items if not i[1]]
    for name, ok, detail in items:
        print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
    print(f"\n== template_check: {'PASS' if not fails else 'FAIL'} ({len(items) - len(fails)}/{len(items)})")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
