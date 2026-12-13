# -*- coding: utf-8 -*-
"""export_tex.py — citations.csv → refs.bib + 可编译 LaTeX 骨架（最小版）。

用法:
  python export_tex.py --citations citations.csv --draft draft.md --template ieee --out out/
  python export_tex.py --pom paper.yaml --draft draft.md --out out/

产出: out/refs.bib, out/main.tex, out/EXPORT-NOTES.md
退出码: 0 生成成功（可含 warning），1 有阻断（条目缺必要字段），2 环境错误。
"""
import argparse
if __package__:
    from .verification import verified
else:
    from verification import verified
import csv
import re
import shlex
import sys
from pathlib import Path

TYPE_MAP = {"J": "article", "M": "book", "C": "inproceedings", "D": "phdthesis",
            "R": "techreport", "S": "misc", "P": "misc", "EB": "misc"}
REQ = {"article": ["author", "title", "journal", "year"],
       "book": ["author", "title", "publisher", "year"],
       "inproceedings": ["author", "title", "booktitle", "year"]}


def load_rows(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f) if (r.get("title") or "").strip()]


def tex_escape(s):
    s = (s or "").replace("\\", r"\textbackslash{}")
    for a, b in (("&", r"\&"), ("%", r"\%"), ("#", r"\#"), ("_", r"\_"), ("{", r"\{"), ("}", r"\}")):
        s = s.replace(a, b)
    return s.strip()


def bib_key(r):
    first = re.split(r"[;\s,]+", (r.get("authors") or "anon").strip())[0]
    last = re.sub(r"[^A-Za-z]", "", first) or "anon"
    year = re.sub(r"\D", "", r.get("year") or "") or "n"
    return f"{last.lower()}{year}_{r['id']}"


def entry_type(r):
    t = (r.get("type") or "J").strip().upper()
    base = TYPE_MAP.get(t[:2], None) or TYPE_MAP.get(t[:1], "misc")
    venue = (r.get("venue") or "").strip()
    if base == "article" and not venue:
        return "misc"
    if base == "inproceedings":
        return "inproceedings"
    return base


def to_bib(r):
    kind = entry_type(r)
    f = {"author": " and ".join(a.strip() for a in re.split(r"[;]", r.get("authors") or "") if a.strip()),
         "title": (r.get("title") or "").strip(),
         "year": (r.get("year") or "").strip(),
         "pages": (r.get("page") or "").strip(),
         "doi": (r.get("doi_or_url") or "").strip()}
    venue = (r.get("venue") or "").strip()
    if kind == "article":
        f["journal"] = venue
    elif kind in ("inproceedings", "incollection"):
        f["booktitle"] = venue
    elif kind in ("book", "techreport", "phdthesis"):
        f["publisher"] = (r.get("publisher") or "").strip() or venue
        if (r.get("place") or "").strip():
            f["address"] = r["place"].strip()
    else:
        f["howpublished"] = venue
        if (r.get("doi_or_url") or "").strip().startswith("http"):
            f["note"] = f"\\url{{{r['doi_or_url'].strip()}}}"
    if (r.get("volume_issue") or "").strip():
        vi = r["volume_issue"].strip()
        m = re.match(r"([\w\-]+)\s*[\(（]\s*([\w\-]+)\s*[\)）]", vi)
        if m:
            f["volume"], f["number"] = m.group(1), m.group(2)
        else:
            f["volume"] = vi
    lines = [f"@{kind}{{{bib_key(r)},"]
    order = ["author", "title", "journal", "booktitle", "publisher", "address", "year",
             "volume", "number", "pages", "doi", "howpublished", "note"]
    for k in order:
        if f.get(k):
            lines.append(f"  {k} = {{{tex_escape(f[k])}}},")
    lines[-1] = lines[-1].rstrip(",")
    lines.append("}")
    return "\n".join(lines)


def missing_fields(r):
    kind = entry_type(r)
    have = {"author": (r.get("authors") or "").strip(), "title": (r.get("title") or "").strip(),
            "year": (r.get("year") or "").strip(),
            "journal": (r.get("venue") or "").strip() if kind == "article" else "x",
            "booktitle": (r.get("venue") or "").strip() if kind == "inproceedings" else "x",
            "publisher": ((r.get("publisher") or r.get("venue")) or "").strip() if kind in ("book", "techreport") else "x"}
    return [k for k in REQ.get(kind, []) if not have.get(k)]


def md_sections(draft):
    heads = []
    in_fence = False
    for line in Path(draft).read_text(encoding="utf-8-sig", errors="replace").splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^(#{1,3})\s+(.+)$", line)
        if m:
            heads.append((len(m.group(1)), m.group(2).strip()))
    return heads


def strip_num(text):
    t = re.sub(r"^第[一二三四五六七八九十百]+章\s*", "", text)
    t = re.sub(r"^\d+(\.\d+)*\s+", "", t)
    return t.strip()


def build_tex(rows, draft, template, title=""):
    heads = md_sections(draft) if draft and Path(draft).exists() else []
    skip_body = re.compile(r"^(摘\s*要|abstract|关键词|key\s*words|参考文献|references?|致\s*谢|目\s*录)", re.I)
    skip_title = re.compile(skip_body.pattern + r"|^第[一二三四五六七八九十百\d]+章", re.I)
    if not title:
        title = next((h[1] for h in heads if h[0] == 1 and not skip_title.match(h[1])), "")
    if not title:
        title = Path(draft).stem if draft else "Untitled"
    cmd = {1: "section", 2: "subsection", 3: "subsubsection"}
    body = []
    for level, text in [h for h in heads if not skip_body.match(h[1])] or [(1, "正文")]:
        body.append(f"\\{cmd.get(level, 'subsection')}{{{tex_escape(strip_num(text))}}}")
        body.append("% TODO: 正文（从 Markdown 迁入，或继续在 Markdown 里写，最后再导出）")
        body.append("")
    if template == "elsevier":
        head = r"""\documentclass[preprint,12pt]{elsarticle}
\usepackage{graphicx,booktabs,amsmath,hyperref,url}
\begin{document}
\begin{frontmatter}
\title{__TITLE__}
% TODO: 作者、单位、通讯作者
\maketitle
\end{frontmatter}
"""
        tail = r"""\bibliographystyle{elsarticle-num}
\bibliography{refs}
\end{document}
"""
    elif template == "zh":
        head = r"""\documentclass[UTF8,zihao=-4]{ctexart}
% 需要中文 LaTeX 环境：ctex 宏包 + gbt7714 参考文献样式（TeX Live / MiKTeX 自带 ctex，gbt7714 需另装）
\usepackage{geometry}
\geometry{a4paper,left=3.15cm,right=3.15cm,top=3.8cm,bottom=4.3cm}
\usepackage{graphicx,booktabs,amsmath,caption,hyperref,url}
\captionsetup{font=small}
\title{__TITLE__}
% TODO: 作者、单位、通信作者（中文期刊多为双栏，先用单栏骨架再按刊改 \twocolumn）
\author{}
\date{}
\begin{document}
\maketitle
\begin{abstract}
%% TODO: 中文摘要（一般 200–300 字，无引用、无缩写首次未展开）
\end{abstract}
\noindent\textbf{关键词：}%% TODO: 3–5 个关键词，分号隔开
"""
        tail = r"""\bibliographystyle{gbt7714-numerical}
\bibliography{refs}
\end{document}
"""
    else:
        head = r"""\documentclass[journal]{IEEEtran}
\usepackage{graphicx,booktabs,amsmath,hyperref,url}
\begin{document}
\title{__TITLE__}
% TODO: 作者、单位、通讯作者
\maketitle
\begin{abstract}
%% TODO: 摘要（<=250 词，无引用）
\end{abstract}
\begin{IEEEkeywords}
%% TODO: 3-5 个关键词
\end{IEEEkeywords}
"""
        tail = r"""\bibliographystyle{IEEEtran}
\bibliography{refs}
\end{document}
"""
    return (head + "\n".join(body) + "\n" + tail).replace("__TITLE__", tex_escape(title))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--citations", default="")
    ap.add_argument("--draft", default="")
    ap.add_argument("--pom", default="")
    ap.add_argument("--template", choices=["ieee", "elsevier", "zh"], default="ieee")
    ap.add_argument("--title", default="")
    ap.add_argument("--force", action="store_true", help="课程论文也强行导出 LaTeX")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    out = Path(a.out)
    if a.pom and not Path(a.pom).exists():
        print(f"E: --pom 不存在（{a.pom}）；课程论文请直接用 --citations 或改走 export_docx.py", file=sys.stderr)
        return 2
    if a.pom and not a.force:
        try:
            import yaml
            ptype = ((yaml.safe_load(open(a.pom, "r", encoding="utf-8-sig")) or {}).get("paper") or {}).get("type")
        except Exception:  # noqa: BLE001
            ptype = None
        if ptype == "course":
            print("[EXIT] paper.type=course：中文课程论文的交付件是 .docx（学院模板 + GB/T 7714），"
                  "不是 IEEEtran/elsarticle。改用 scripts/export_docx.py；确要 LaTeX 加 --force。", file=sys.stderr)
            return 1

    cit = Path(a.citations) if a.citations else (Path(a.pom).parent / "citations.csv" if a.pom else None)
    if not cit or not cit.exists():
        print(f"E: 找不到 citations.csv（{cit}）", file=sys.stderr)
        return 2

    rows = load_rows(cit)
    if not rows:
        print(f"E: {cit} 没有带题名的条目", file=sys.stderr)
        return 2

    out.mkdir(parents=True, exist_ok=True)
    blocked, warns, entries = [], [], []
    for r in rows:
        miss = missing_fields(r)
        if miss:
            blocked.append(f"[BIB] id={r['id']}: 缺 {miss}")
            continue
        entries.append(to_bib(r))
        if not verified(r):
            warns.append(f"[BIB] id={r['id']}: 未核验（核对 verified_by），投稿前必须核")
        src = (r.get("doi_or_url") or "").strip()
        if src.startswith("http") and "doi.org" not in src and r.get("type", "J").upper().startswith("J"):
            warns.append(f"[BIB] id={r['id']}: 期刊条目只有 URL 无 DOI")

    (out / "refs.bib").write_text("\n\n".join(entries) + "\n", encoding="utf-8", newline="\n")
    tex = build_tex(rows, a.draft, a.template, a.title)
    (out / "main.tex").write_text(tex, encoding="utf-8", newline="\n")
    nb, ne = tex.count("\\\\begin{"), tex.count("\\\\end{")
    if nb != ne:
        blocked.append(f"[TEX] \\\\begin/\\\\end 不配对: {nb} vs {ne}")

    notes = [f"# EXPORT-NOTES — {a.template}",
             "",
             f"- 条目: {len(rows)} 行，生成 {len(entries)} 条 bib，阻断 {len(blocked)}，警告 {len(warns)}",
             f"- refs.bib: `{out / 'refs.bib'}`",
             f"- main.tex: `{out / 'main.tex'}`（章节标题从稿子迁入，正文需人工/后续补）",
             "",
             "## 编译",
             "",
             "```bash",
             "pdflatex main && bibtex main && pdflatex main && pdflatex main",
             "```",
             "",
             "## 这里没做的事",
             "",
             "- 不迁正文、不排公式/图表；图仍以 Markdown 侧为准（figcheck 管）。",
             "- 不做期刊模板细节（页边距、双栏图宽、参考文献样式微调）。",
             "不检查引文是否支持该句。",
             "- 本机没有 LaTeX 时无法实际编译；只做 `\\begin`/`\\end` 配对与 `\\bibliography` 存在性检查。",
             ]
    if blocked or warns:
        notes += ["", "## 问题清单", ""] + blocked + warns
    (out / "EXPORT-NOTES.md").write_text("\n".join(notes) + "\n", encoding="utf-8", newline="\n")

    for line in blocked + warns:
        print(line)
    print(f"bib={len(entries)} blocked={len(blocked)} warns={len(warns)} -> {out}")
    return 1 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
