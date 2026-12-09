# -*- coding: utf-8 -*-
"""run_smoke.py — pom 子包冒烟测试（不依赖 pytest）。

用法: python pom/tests/run_smoke.py；退出码 0 全绿，1 有失败。
"""
import csv
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PY = sys.executable
ROOT = Path(__file__).resolve().parents[1]      # pom/
SCRIPTS = ROOT / "scripts"
GOOD = ROOT / "fixtures" / "good"
MIG = ROOT / "fixtures" / "migrate"


def run(*args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    p = subprocess.run([PY, *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p


def t_gate_blocks_bad(tmp):
    p = run(SCRIPTS / "gate.py", ROOT / "fixtures" / "bad" / "paper.yaml", "--draft", ROOT / "fixtures" / "bad" / "draft.md")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "C1" in p.stdout and "K1" in p.stdout


def t_gate_clean_good(tmp):
    p = run(SCRIPTS / "gate.py", GOOD / "paper.yaml", "--draft", GOOD / "draft.md")
    assert p.returncode == 0, p.stdout + p.stderr


def t_pom_view_and_receipt(tmp):
    p = run(SCRIPTS / "pom.py", "view", GOOD / "paper.yaml")
    assert p.returncode == 0, p.stderr
    d = Path(tmp) / "r"
    p = run(SCRIPTS / "pom.py", "receipt", GOOD / "paper.yaml", "--out", d)
    assert p.returncode == 0, p.stderr
    assert (d / "receipt.json").exists()


def t_figcheck_simcheck(tmp):
    p = run(SCRIPTS / "figcheck.py", GOOD / "paper.yaml", "--base", GOOD)
    assert p.returncode == 0, p.stdout + p.stderr
    p = run(SCRIPTS / "simcheck.py", GOOD / "paper.yaml")
    assert p.returncode == 0, p.stdout + p.stderr


def t_tone_hint(tmp):
    p = run(SCRIPTS / "tone-hint.py", GOOD / "draft.md")
    assert p.returncode == 0, p.stdout + p.stderr


def t_schema(tmp):
    out = Path(tmp) / "paper.yaml"
    p = run(SCRIPTS / "pom.py", "migrate", "--ledger", MIG / "主张账本.md", "--citations", MIG / "citations.csv",
            "--draft", MIG / "draft.md", "--out", out, "--id", "t", "--title", "t")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "claims=2" in p.stdout
    p = run(SCRIPTS / "pom.py", "schema", out)
    assert p.returncode == 0, p.stdout + p.stderr


def t_pipeline_end_to_end(tmp):
    out = Path(tmp) / "pipe"
    p = run(SCRIPTS / "pipeline.py", GOOD / "paper.yaml", "--draft", GOOD / "draft.md", "--out", out, "--no-html")
    assert p.returncode == 0, p.stdout + p.stderr
    assert (out / "report.md").exists() and "未通过项与修复命令" in (out / "report.md").read_text(encoding="utf-8")
    assert (out / "results-candidates.md").exists()


def t_pdf_font_and_sim_template(tmp):
    pom = Path(tmp) / "p.yaml"
    pom.write_text(
        "version: 0.1\npaper: {id: t, title: t, type: course, language: zh, venue: null, deadline: null}\n"
        "claims: []\ncontributions: []\nresults: []\ncitations: []\nterms: {}\nrisks: []\n"
        "figures:\n  - {id: F1, file: f1.pdf, caption: 示意}\n"
        "simulation:\n  - id: M1\n"
        "    solver: {name: COMSOL, version: '6.2'}\n"
        "    model: {file: m.mph}\n"
        "    mesh: {independence: true}\n"
        "    bc: [inlet, outlet]\n"
        "    convergence: {criterion: 1e-6, achieved: true}\n"
        "    params_source: 手册\n"
        "    repro: {script: run.sh}\n",
        encoding="utf-8")
    (Path(tmp) / "f1.pdf").write_bytes(b"%PDF-1.4\n1 0 obj << /Type /Font /BaseFont /SimSun >> endobj\n%%EOF\n")
    p = run(SCRIPTS / "figcheck.py", pom, "--base", tmp)
    assert "嵌入" in p.stdout, p.stdout
    p = run(SCRIPTS / "simcheck.py", pom)
    assert "S3" in p.stdout and p.returncode == 0, p.stdout + p.stderr


def t_numbers2results(tmp):
    out = Path(tmp) / "cand.md"
    p = run(SCRIPTS / "numbers2results.py", MIG / "draft.md", "--out", out)
    assert p.returncode == 0, p.stdout + p.stderr
    txt = out.read_text(encoding="utf-8")
    assert "候选" in txt and "MPa" in txt, txt[:200]


def t_export_tex(tmp):
    out = Path(tmp) / "tex"
    p = run(SCRIPTS / "export_tex.py", "--citations", MIG / "citations.csv", "--draft", MIG / "draft.md",
            "--title", "t", "--out", out)
    assert p.returncode == 0, p.stdout + p.stderr
    bib = (out / "refs.bib").read_text(encoding="utf-8")
    assert bib.count("@article") == 2, bib
    assert "verified_by 空" in p.stdout or "未核验" in p.stdout, p.stdout
    tex = (out / "main.tex").read_text(encoding="utf-8")
    assert "\\documentclass" in tex and "\\bibliography{refs}" in tex and "\\title{t}" in tex, tex[:300]
    assert (out / "EXPORT-NOTES.md").exists()


def t_export_tex_zh(tmp):
    out = Path(tmp) / "tex-zh"
    p = run(SCRIPTS / "export_tex.py", "--citations", MIG / "citations.csv", "--draft", MIG / "draft.md",
            "--template", "zh", "--title", "中文题名", "--out", out)
    assert p.returncode == 0, p.stdout + p.stderr
    tex = (out / "main.tex").read_text(encoding="utf-8")
    assert "ctexart" in tex and "gbt7714-numerical" in tex and "\\title{中文题名}" in tex, tex[:300]


def t_doc_check(tmp):
    p = run(SCRIPTS / "doc_check.py")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "OK" in p.stdout


def t_doc_check_negative(tmp):
    bad = Path(tmp) / "bad-doc.md"
    bad.write_text("跑 `python scripts/无人.py --假的` 就行\n", encoding="utf-8")
    p = run(SCRIPTS / "doc_check.py", bad)
    assert p.returncode == 1, p.stdout
    assert "不存在" in p.stdout


def t_help_data(tmp):
    d = Path(tmp) / "data-entry"
    d.mkdir()
    (d / "data.csv").write_text("x,y\n1,2\n", encoding="utf-8")
    p = run(SCRIPTS / "help.py", "--data", d)
    assert p.returncode == 0, p.stdout + p.stderr
    pom = d / "paper.yaml"
    assert pom.exists() and "version: 0.1" in pom.read_text(encoding="utf-8")
    p = run(SCRIPTS / "pom.py", "schema", pom)
    assert p.returncode == 0, p.stdout + p.stderr


def t_walkthrough(tmp):
    """按迁移指南在临时副本上走一遍（合成样例，不碰任何真实稿）。"""
    d = Path(tmp) / "walk"
    d.mkdir()
    for f in ("主张账本.md", "citations.csv", "draft.md"):
        shutil.copy2(MIG / f, d / f)
    steps = [
        ("help", [SCRIPTS / "help.py", "--dir", d], 0),
        ("doctor", [SCRIPTS / "doctor.py", d], 1),
        ("migrate", [SCRIPTS / "pom.py", "migrate", "--ledger", d / "主张账本.md", "--citations", d / "citations.csv",
                     "--draft", d / "draft.md", "--out", d / "paper.yaml", "--id", "walk", "--title", "走查"], 0),
        ("schema", [SCRIPTS / "pom.py", "schema", d / "paper.yaml"], 0),
        ("gate", [SCRIPTS / "gate.py", d / "paper.yaml", "--draft", d / "draft.md"], 1),
        ("pipeline", [SCRIPTS / "pipeline.py", d / "paper.yaml", "--draft", d / "draft.md",
                      "--out", d / "out", "--no-html"], 1),
    ]
    for name, args, expect in steps:
        p = run(*args)
        assert p.returncode == expect, f"{name}: exit {p.returncode} != {expect}\n{p.stdout}{p.stderr}"



def t_tone_report(d):
    draft = d / "draft.md"
    draft.write_text(
        "# 标题\n\n"
        "通过引入多源数据融合与自适应门控，系统在复杂工况下保持了较高的稳定性（样本 1 240 组，误差 2.3%）。\n\n"
        "结论很清楚：不是数据不够，而是清洗口径不一致。\n\n"
        "重建成本高——标注周期长——复现困难，团队最终放弃。\n\n"
        "现有研究已经说明问题，但并没有说明为什么。\n",
        encoding="utf-8")
    p = run(SCRIPTS / "tone-report.py", "--draft", draft)
    assert p.returncode == 0, p.stderr
    out = p.stdout
    assert "句式定位" in out and "段首零主语" in out and "翻案腔" in out, out
    assert "每千字" in out, out
    assert "不给分数" in out or "不用于判定" in out, out


def t_tone_report_voice(d):
    voice = d / "voice"
    voice.mkdir()
    (voice / "old.md").write_text("实验采用三组对照。每组重复五次。结果相差约百分之三。", encoding="utf-8")
    draft = d / "draft.md"
    draft.write_text("本文提出一种方法。方法分为两个阶段。第一阶段是采集。", encoding="utf-8")
    p = run(SCRIPTS / "tone-report.py", "--draft", draft, "--voice", voice)
    assert p.returncode == 0, p.stderr
    assert "作者旧稿" in p.stdout, p.stdout



def t_pipeline_report(d):
    good = SCRIPTS.parent / "fixtures" / "good"
    out = d / "out"
    r = run(SCRIPTS / "pipeline.py", good / "paper.yaml", "--draft", good / "draft.md", "--out", out,
            "--no-html", "--report")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (out / "language-report.md").exists(), "缺 language-report.md"



def t_voice_anchor(d):
    src = d / "corpus"
    src.mkdir()
    text = ("本文围绕柔性天线展开研究。实验采用三组对照，每组重复五次。结果表明，增益提升约百分之十二，"
            "带宽保持在百分之八以上；损耗低于零点五 dB。进一步分析发现，弯折半径对谐振频率影响有限。"
            "这一结果与已有报道一致，但样本量仍然偏小，后续需要更多工况验证。\n\n")
    for i in range(3):
        (src / f"p{i}.txt").write_text(text * 3, encoding="utf-8")
    out = d / "voice.yaml"
    r = run(SCRIPTS / "voice-anchor.py", "--src", src, "--out", out, "--label", "合成基线")
    assert r.returncode == 0, r.stderr
    data = __import__("yaml").safe_load(out.read_text(encoding="utf-8"))
    assert data["language"] == "zh" and data["metrics"]["sentence_len"]["p50"] > 0, data
    # 少于 3 篇应失败
    (src / "p2.txt").unlink()
    (src / "p1.txt").unlink()
    r2 = run(SCRIPTS / "voice-anchor.py", "--src", src, "--out", d / "x.yaml")
    assert r2.returncode == 1, r2.stdout


def t_tone_report_anchor(d):
    src = d / "corpus"
    src.mkdir()
    text = ("实验采用三组对照，每组重复五次。结果表明增益提升约百分之十二，带宽保持在百分之八以上。"
            "损耗低于零点五 dB，与已有报道一致。弯折半径对谐振频率影响有限，后续需更多工况验证。\n\n")
    for i in range(3):
        (src / f"p{i}.txt").write_text(text * 2, encoding="utf-8")
    yaml_path = d / "voice.yaml"
    assert run(SCRIPTS / "voice-anchor.py", "--src", src, "--out", yaml_path).returncode == 0
    draft = d / "draft.md"
    draft.write_text("本文提出一种柔性天线设计。实测增益提升百分之十二。带宽保持在百分之八以上。", encoding="utf-8")
    r = run(SCRIPTS / "tone-report.py", "--draft", draft, "--voice-yaml", yaml_path)
    assert r.returncode == 0, r.stderr
    assert "与领域基线对照" in r.stdout, r.stdout



def t_pdf2txt(d):
    try:
        import pymupdf
    except ImportError:
        import fitz as pymupdf  # type: ignore
    pdf = d / "a.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "This paper reports a flexible antenna. Gain is 12 dBi at 28 GHz.")
    doc.save(pdf)
    doc.close()
    r = run(SCRIPTS / "pdf2txt.py", "--src", d, "--out", d / "txt", "--min-chars", "10")
    assert r.returncode == 0, r.stderr
    txt = (d / "txt" / "a.txt").read_text(encoding="utf-8")
    assert "flexible antenna" in txt, txt
    r2 = run(SCRIPTS / "pdf2txt.py", "--src", d / "nope", "--out", d / "x")
    assert r2.returncode == 1



def t_render_docx(d):
    from docx import Document
    root = SCRIPTS.parent
    tpl = root / "templates" / "seu-thesis-2025"
    if not (tpl / "base.docx").exists():
        return
    draft = d / "draft.md"
    draft.write_text(
        "# 摘\u3000要\n\n摘要正文：低空经济与无人客舱。\n\n"
        "**关键词**：无人客舱；环境叙事；信任设计；低空经济；城市空中交通\n\n"
        "# ABSTRACT\n\nEnglish abstract body.\n\n"
        "**KEY WORDS**: cabin; trust; design; low-altitude; UAM\n\n"
        "# 第一章 引言\n\n正文第一段，带一个数字 12 与中文标点。\n\n"
        "# 附录A 说明\n\n附录内容。\n",
        encoding="utf-8",
    )
    csv = d / "c.csv"
    csv.write_text(
        "id,authors,year,title,venue,doi_or_url,page,type,volume_issue\n"
        "1,Jiang Y; et al.,2025,ISAC for Low Altitude Economy,IEEE Communications Magazine,10.1109/x,72-78,J,63(12)\n",
        encoding="utf-8",
    )
    out = d / "out.docx"
    r = run(SCRIPTS / "render_docx.py", "--draft", draft, "--template", tpl,
            "--citations", csv, "--title", "测试题名", "--out", out)
    assert r.returncode == 0, r.stdout + r.stderr
    assert out.exists()
    c = run(SCRIPTS / "template_check.py", "--docx", out, "--template", tpl)
    assert c.returncode == 0, c.stdout + c.stderr
    assert "PASS" in c.stdout
    doc = Document(str(out))
    text = "\n".join(x.text for x in doc.paragraphs)
    assert "第一章 引言" in text, "第一章标题被拼接吞掉"
    assert not [x for x in doc.paragraphs
                if x.style.name.startswith("Heading") and not x.text.strip()], "存在空标题段"



def t_render_tables(d):
    """Markdown 表格必须渲染成 docx 表格（三线表），不能留竖线原文。"""
    from docx import Document

    root = SCRIPTS.parent
    tpl = root / "templates" / "seu-thesis-2025"
    if not (tpl / "base.docx").exists():
        return
    draft = d / "draft.md"
    draft.write_text(
        "# 第一章 引言\n\n正文一段。\n\n"
        "表1-1\u3000示例表\n\n"
        "| 维度 | 权重 | 说明 |\n"
        "| --- | --- | --- |\n"
        "| 功能 | 0.4 | 主功能 |\n"
        "| 形态 | 0.3 | 形体语言 |\n",
        encoding="utf-8",
    )
    out = d / "out.docx"
    r = run(SCRIPTS / "render_docx.py", "--draft", draft, "--template", tpl, "--out", out)
    assert r.returncode == 0, r.stdout + r.stderr
    doc = Document(str(out))
    body_tables = [t for t in doc.tables if t.rows and t.cell(0, 0).text == "维度"]
    assert len(body_tables) == 1, f"期望 1 张正文表（模板自带封面表不计），实际 {len(body_tables)}"
    tbl = body_tables[0]
    assert len(tbl.rows) == 3, f"期望 3 行，实际 {len(tbl.rows)}"
    assert tbl.cell(2, 2).text == "形体语言"
    body = "\n".join(x.text for x in doc.paragraphs)
    assert "| --- " not in body and "| 维度" not in body, "表体仍以竖线原文残留"
    assert "tblBorders" in tbl._tbl.xml


def t_figcheck_strict_claims(tmp):
    d = Path(tmp) / "fig"
    d.mkdir()
    (d / "a.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
    pom = d / "paper.yaml"
    pom.write_text("claims:\n- id: C1\nfigures:\n- id: f1\n  file: a.svg\n  caption: 图1 示意\n  caption_claim: null\n",
                   encoding="utf-8")
    p = run(SCRIPTS / "figcheck.py", pom, "--base", d)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "F5" in p.stdout and "0 block" in p.stdout, p.stdout
    p = run(SCRIPTS / "figcheck.py", pom, "--base", d, "--strict-claims")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "1 block" in p.stdout, p.stdout


def t_pipeline_strict_claims(tmp):
    d = Path(tmp) / "proj"
    shutil.copytree(GOOD, d)
    (d / "a.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
    pom = d / "paper.yaml"
    pom.write_text(pom.read_text(encoding="utf-8") + "\nfigures:\n- id: f1\n  file: a.svg\n  caption: 图1 示意\n",
                   encoding="utf-8")
    p = run(SCRIPTS / "pipeline.py", pom, "--no-html", "--out", d / "o1")
    assert p.returncode == 0, p.stdout + p.stderr
    p = run(SCRIPTS / "pipeline.py", pom, "--no-html", "--strict-claims", "--out", d / "o2")
    assert p.returncode == 1, p.stdout + p.stderr


def t_drop_extra(d):
    """--drop-extra：SEU 版剥掉期刊附加节，AAS 版白名单内不剥。"""
    src = d / "d.md"
    src.write_text(
        "# 第一章 引言\n\n正文。\n\n# 作者贡献\n\n甲：建模。\n\n"
        "# 数据可用性\n\n数据存于仓库。\n\n# 结论\n\n结。\n",
        encoding="utf-8",
    )
    from docx import Document

    aas = SCRIPTS.parent / "templates" / "aas"
    out1 = d / "aas.docx"
    r = run(SCRIPTS / "render_docx.py", "--draft", src, "--template", aas,
            "--out", out1, "--drop-extra")
    assert r.returncode == 0, r.stdout + r.stderr
    t1 = "\n".join(p.text for p in Document(str(out1)).paragraphs)
    assert "作者贡献" in t1 and "数据可用性" in t1, t1

    seu = SCRIPTS.parent / "templates" / "seu-thesis-2025"
    if not (seu / "base.docx").exists():
        return
    out2 = d / "seu.docx"
    r2 = run(SCRIPTS / "render_docx.py", "--draft", src, "--template", seu,
             "--out", out2, "--drop-extra")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    t2 = "\n".join(p.text for p in Document(str(out2)).paragraphs)
    assert "作者贡献" not in t2 and "数据可用性" not in t2, t2
    assert "引言" in t2 and "结论" in t2, t2


def t_template_extra_sections(tmp):
    from docx import Document
    tp = tmp / "tpl"
    tp.mkdir()
    (tp / "template.yaml").write_text(
        "template: {id: t, kind: journal, language: zh, format: docx}\n"
        "page: {width_cm: 21.59, height_cm: 27.94, margins_cm: {left: 3.17, right: 3.17, top: 2.54, bottom: 2.54}}\n"
        "rules: {allowed_extra_sections: [作者贡献], keywords_min: 3, keywords_max: 5}\n", encoding="utf-8")
    d = Document()
    d.add_paragraph("摘要")
    d.add_paragraph("关键词：设计；信任；低空")
    d.add_paragraph("作者贡献", style="Heading 1")
    d.add_paragraph("数据可用性", style="Heading 1")
    dp = tmp / "d.docx"
    d.save(dp)
    p = run(SCRIPTS / "template_check.py", "--docx", dp, "--template", tp, "--strict")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "WARN 额外节 [未在 allowed_extra_sections]: 数据可用性" in p.stdout, p.stdout
    assert "作者贡献" not in [ln for ln in p.stdout.splitlines() if ln.startswith("WARN")], p.stdout


def t_compliance(tmp):
    good = tmp / "good.yaml"
    good.write_text(
        "highlights:\n- 三通道以最慢为准切换\n- 参数区间由设计决策而非实测给出\n- 五组参数有出处\n"
        "credit:\n  a: 构思\nai_disclosure: 本文使用 AI 辅助润色\ndata_availability: 数据可向作者索取\n",
        encoding="utf-8")
    p = run(SCRIPTS / "compliance.py", good, "--strict")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "0 block" in p.stdout
    bad = tmp / "bad.yaml"
    bad.write_text(
        "highlights:\n" + "".join(f"- {'长' * 90}{i}\n" for i in range(6)),
        encoding="utf-8")
    p = run(SCRIPTS / "compliance.py", bad, "--strict")
    assert p.returncode == 1, p.stdout
    assert "K1" in p.stdout
    draft = tmp / "d.md"
    draft.write_text("[分析设计说明] 作者：张三 单位：东南大学\n", encoding="utf-8")
    paper = tmp / "p.yaml"
    paper.write_text("authors: [张三]\naffiliations: [东南大学]\n", encoding="utf-8")
    p = run(SCRIPTS / "compliance.py", draft, "--paper", paper, "--blind", "--strict")
    assert p.returncode == 1, p.stdout
    assert "K4" in p.stdout


def t_replay(tmp):
    """要点复现：独立写稿 PASS；照抄原文 FAIL（LCS 兜底）。"""
    d = Path(tmp) / "replay"
    d.mkdir()
    (d / "spec.yaml").write_text(
        "claims:\n- id: K1\n  keywords: [alpha, beta]\n  conditions: gamma\n"
        "key_numbers:\n- {value: 12.5}\n"
        "sections: [Abstract, Results]\n",
        encoding="utf-8",
    )
    (d / "draft.md").write_text(
        "# Abstract\n\nalpha beta findings about landing pads (gamma condition).\n\n# Results\n\nValue 12.5 seconds.\n",
        encoding="utf-8",
    )
    (d / "orig.txt").write_text(
        "# Abstract\n\nCompletely different prose about vertiports and queueing dynamics. " * 40,
        encoding="utf-8",
    )
    r = run(SCRIPTS / "replay.py", "compare", "--spec", d / "spec.yaml",
            "--draft", d / "draft.md", "--original", d / "orig.txt")
    assert r.returncode == 0, r.stdout + r.stderr
    # 照抄原文 → 必须 FAIL
    (d / "copy.md").write_text((d / "orig.txt").read_text(encoding="utf-8"), encoding="utf-8")
    r2 = run(SCRIPTS / "replay.py", "compare", "--spec", d / "spec.yaml",
             "--draft", d / "copy.md", "--original", d / "orig.txt")
    assert r2.returncode == 1, r2.stdout + r2.stderr
    assert "FAIL" in r2.stdout


def t_repro_init(tmp):
    d = tmp / "proj"
    d.mkdir()
    (d / "paper.yaml").write_text("claims: []\n", encoding="utf-8")
    p = run(SCRIPTS / "repro_init.py", "--dir", d)
    assert p.returncode == 0, p.stdout + p.stderr
    for name in ("README.md", "env.txt", "run.sh", "run.ps1", "seeds.py", "manifest.json"):
        assert (d / "repro" / name).exists(), f"缺 {name}"
    assert (d / "repro" / "out").is_dir() and (d / "repro" / "logs").is_dir()
    p2 = run(SCRIPTS / "repro_init.py", "--dir", d)
    assert p2.returncode == 2, "无 --force 时不应覆盖"
    p3 = run(SCRIPTS / "repro_init.py", "--dir", d, "--force")
    assert p3.returncode == 0, p3.stdout + p3.stderr


def t_replay_spec_check(d: Path):
    """spec-check：缺复现条件判 INCOMPLETE（第五轮教训）。"""
    good = d / "good.yaml"
    good.write_text(
        "claims:\n- {id: K1, keywords: [a]}\n- {id: K2, keywords: [b]}\n- {id: K3, keywords: [c]}\n"
        "sections: [引言, 方法, 结论]\nkey_numbers: ['1', '2', '3', '4', '5']\n"
        "figures: [{no: 1}]\ntables: [{no: 1}]\n"
        "conditions: ['CPML 吸收层 10 个网格', 'Xeon 处理器与内存', 'MPI 与编译器 GCC', '平面波入射、极化', '探针位置']\n",
        encoding="utf-8")
    bad = d / "bad.yaml"
    bad.write_text("claims: [{id: K1, keywords: [a]}]\nsections: [引言]\n", encoding="utf-8")
    r = run(SCRIPTS / "replay.py", "spec-check", "--spec", str(good))
    assert r.returncode == 0, r.stdout + r.stderr
    r = run(SCRIPTS / "replay.py", "spec-check", "--spec", str(bad))
    assert r.returncode == 1 and "INCOMPLETE" in r.stdout, r.stdout + r.stderr


def t_import_citations(d):
    refs = d / "refs.txt"
    refs.write_text(
        "[1] LaRose D, Bayouth J. Transgraph: 2D/3D registration[C]//SPIE. 2000, 3979: 385-396.\n"
        "[2] Miao S, Wang Z J. Real-time 2D/3D registration via CNN regression[J]. TMI, 2016, 35(5): 1-12. doi:10.1109/TMI.2016.1234567\n"
        "[3] 王某, 李某. 骨科手术导航[M]. 北京: 科学出版社, 2020. https://example.org/book\n",
        encoding="utf-8",
    )
    csv_out = d / "citations.csv"
    r = run(SCRIPTS / "import_citations.py", "--txt", str(refs), "--out", str(csv_out))
    assert r.returncode == 0, r.stdout + r.stderr
    rows = list(csv.DictReader(csv_out.open(encoding="utf-8")))
    assert len(rows) == 3, rows
    assert all(x["verified_by"] == "pending" for x in rows), rows
    assert rows[1]["doi_or_url"].startswith("10.1109/TMI"), rows[1]
    assert rows[2]["doi_or_url"].startswith("https://example.org"), rows[2]
    # 合并进 pom 后 gate 把 pending 聚合成一条 block，而不是逐条刷屏
    pom = d / "paper.yaml"
    pom.write_text("version: 0.1\npaper: {id: t, title: t, type: experimental, language: zh}\nclaims: []\ncontributions: []\nresults: []\ncitations: []\n", encoding="utf-8")
    r = run(SCRIPTS / "import_citations.py", "--txt", str(refs), "--out", str(csv_out), "--pom", str(pom))
    assert r.returncode == 0, r.stdout + r.stderr
    draft = d / "draft.md"
    draft.write_text("本文方法见[1]，精度见[2]。\n", encoding="utf-8")
    r = run(SCRIPTS / "gate.py", str(pom), "--draft", str(draft))
    assert r.returncode == 1 and "条引文待核验" in r.stdout, r.stdout + r.stderr
    assert r.stdout.count("[BLOCK] I4") == 1, r.stdout


def t_import_citations_score(d):
    sys.path.insert(0, str(SCRIPTS))
    import import_citations as ic

    entry = {"raw": "Miao S, Wang Z J. Real-time 2D/3D registration via CNN regression[C]//ISBI. 2016.", "year": "2016"}
    hit = {"title": ["Real-time 2D/3D registration via CNN regression"], "issued": {"date-parts": [[2016]]}}
    miss = {"title": ["Brain tumor segmentation"], "issued": {"date-parts": [[2021]]}}
    noyear = {"title": ["Real-time 2D/3D registration via CNN regression"], "issued": {"date-parts": [[None]]}}
    assert ic.score_candidate(entry, hit) >= 0.9
    assert ic.score_candidate(entry, miss) < 0.4
    assert 0.0 <= ic.score_candidate(entry, noyear) <= 1.0  # 年份为 None 不得抛异常


def t_check_dois_pure(d):
    import importlib.util

    spec = importlib.util.spec_from_file_location("check_dois", SCRIPTS / "check_dois.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.doi_of("https://doi.org/10.1109/TMI.2016.1") == "10.1109/TMI.2016.1"
    assert mod.doi_of("10.1000/xyz") == "10.1000/xyz"
    assert mod.doi_of("https://example.org/x") == ""
    assert mod.title_ratio("Miao S. Real-time 2D/3D registration via CNN regression[J].", "Real-Time 2D/3D Registration via CNN Regression") == 1.0
    assert mod.title_ratio("其他内容", "Real-Time Registration") < 0.5


def t_compliance_bold_keywords(d):
    """Markdown 粗体「**关键词**：…」不能被判成缺关键词行。"""
    p = d / "bold.md"
    p.write_text("摘  要\n本文做了一件事。\n\n**关键词**：甲；乙；丙\n\n第一章 绪论\n正文。\n", encoding="utf-8")
    r = subprocess.run([PY, str(SCRIPTS / "compliance.py"), str(p), "--template",
                        str(SCRIPTS.parent / "templates" / "seu-thesis-2025")],
                       capture_output=True, text=True, encoding="utf-8")
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 0 and "0 block" in out, out


def t_start_draft(d):
    """start.py --stage draft：出 paper.yaml 骨架且能过 schema。"""
    w = d / "sd"
    w.mkdir()
    (w / "正文.md").write_text("# 引言\n本文研究一个问题，数字 12 分钟。\n## 方法\n用 3 组实验。\n", encoding="utf-8")
    r1 = subprocess.run([PY, str(SCRIPTS / "start.py"), "--stage", "draft", "--dir", str(w), "--title", "T"],
                        capture_output=True, text=True, encoding="utf-8")
    out = (r1.stdout or "") + (r1.stderr or "")
    assert r1.returncode == 0, out
    assert (w / "paper.yaml").exists() and (w / "起步.md").exists(), out
    r2 = subprocess.run([PY, str(SCRIPTS / "pom.py"), "schema", str(w / "paper.yaml")],
                        capture_output=True, text=True, encoding="utf-8")
    assert r2.returncode == 0, (r2.stdout or "") + (r2.stderr or "")


def t_start_data(d):
    """start.py --stage data：出 data-card 与骨架，缺失率被统计。"""
    w = d / "sdata"
    w.mkdir()
    (w / "a.csv").write_text("x,y\n1,2\n3,\n5,6\n", encoding="utf-8")
    r1 = subprocess.run([PY, str(SCRIPTS / "start.py"), "--stage", "data", "--dir", str(w), "--title", "T"],
                        capture_output=True, text=True, encoding="utf-8")
    out = (r1.stdout or "") + (r1.stderr or "")
    assert r1.returncode == 0, out
    card = (w / "起步.md").read_text(encoding="utf-8")
    assert "行 3" in card and "缺失" in card, card


def t_start_none(d):
    """未实现阶段只出引导卡，不生成 paper.yaml。"""
    w = d / "snone"
    w.mkdir()
    r1 = subprocess.run([PY, str(SCRIPTS / "start.py"), "--stage", "none", "--dir", str(w)],
                        capture_output=True, text=True, encoding="utf-8")
    assert r1.returncode == 0, (r1.stdout or "") + (r1.stderr or "")
    assert (w / "起步.md").exists() and not (w / "paper.yaml").exists()


def t_compliance_template(d):
    tmpl = ROOT.parent / "pom" / "templates" / "aas"
    good = ROOT / "fixtures" / "submission" / "good.md"
    bad = ROOT / "fixtures" / "submission" / "bad.md"
    r1 = subprocess.run([PY, str(SCRIPTS / "compliance.py"), str(good), "--template", str(tmpl), "--strict"],
                        capture_output=True, text=True, encoding="utf-8")
    assert r1.returncode == 0, (r1.stdout or "") + (r1.stderr or "")
    assert "0 block" in r1.stdout, r1.stdout
    r2 = subprocess.run([PY, str(SCRIPTS / "compliance.py"), str(bad), "--template", str(tmpl), "--strict"],
                        capture_output=True, text=True, encoding="utf-8")
    assert r2.returncode == 1, (r2.stdout or "") + (r2.stderr or "")
    assert "K2" in r2.stdout and "K3" in r2.stdout, r2.stdout


def t_pipeline_short_circuit(tmp):
    """致命阻断时只跑前置，报告写明已短路。"""
    import subprocess
    bad = ROOT / "fixtures" / "bad"
    o = tmp / "sc"
    r = subprocess.run([str(PY), str(SCRIPTS / "pipeline.py"), str(bad / "paper.yaml"),
                        "--draft", str(bad / "draft.md"), "--out", str(o)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 1, r.stdout + r.stderr
    md = (o / "report.md").read_text(encoding="utf-8")
    assert "## 已短路" in md, md[:400]
    assert "figcheck" not in md, "短路后不应出现后续检查"


def t_gate_explain(d):
    """--explain 对每条 block 给出判据与修法。"""
    bad = ROOT / "fixtures" / "bad"
    r = subprocess.run([PY, str(SCRIPTS / "gate.py"), str(bad / "paper.yaml"), "--explain"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 1, (r.stdout or "") + (r.stderr or "")
    assert "判据：" in r.stdout and "修法：" in r.stdout, r.stdout[-500:]


def t_pagination_rules(d):
    """分页规则：默认给标题加 keepNext，template.rules.pagination 可关。"""
    import importlib.util
    from docx import Document
    from docx.oxml.ns import qn
    spec = importlib.util.spec_from_file_location("rd_mod", SCRIPTS / "render_docx.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)

    doc = Document()
    doc.add_heading("第一章 引言", level=1)
    m._fix_pagination(doc, {"pagination": {"keep_headings": True}})
    h = doc.paragraphs[0]
    assert h._p.pPr is not None and h._p.pPr.find(qn("w:keepNext")) is not None, "标题未加 keepNext"

    doc2 = Document()
    doc2.add_heading("第一章 引言", level=1)
    m._fix_pagination(doc2, {"pagination": {"keep_headings": False, "keep_figures": False,
                                            "table_rows": False, "widow_control": False}})
    h2 = doc2.paragraphs[0]
    assert h2._p.pPr is None or h2._p.pPr.find(qn("w:keepNext")) is None, "关闭规则后仍加了 keepNext"


def t_figkit(tmp):
    script = tmp / "make_fig.py"
    script.write_text(
        "import matplotlib.pyplot as plt\n"
        "plt.plot([0, 1], [0, 1])\n"
        "plt.xlabel('x')\n"
        "plt.savefig('f.png')\n", encoding="utf-8")
    r = run(SCRIPTS / "figkit.py", "run", "--script", str(script))
    if r.returncode == 2:
        assert "pip install matplotlib" in (r.stdout + r.stderr), r.stderr
        return
    assert r.returncode == 0, r.stdout + r.stderr
    prov = tmp / "f.png.provenance.json"
    assert prov.exists(), "provenance 未生成"
    assert "script_sha256" in prov.read_text(encoding="utf-8")


def t_figcheck_provenance(tmp):
    fig = tmp / "figs"
    fig.mkdir()
    (fig / "a.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (fig / "a.png.provenance.json").write_text('{"script": "make.py"}', encoding="utf-8")
    (tmp / "paper.yaml").write_text(
        "schema: pom-0.1\ntitle: t\nclaims: []\nresults: {}\n"
        "figures:\n- id: F1\n  file: figs/a.png\n", encoding="utf-8")
    r = run(SCRIPTS / "figcheck.py", str(tmp / "paper.yaml"), "--base", str(tmp))
    assert "provenance" in r.stdout, r.stdout


def t_render_equations(tmp):
    tpl = SCRIPTS.parent / "templates" / "seu-thesis-2025"
    if not (tpl / "base.docx").exists():
        return
    d = tmp / "d.md"
    d.write_text(
        "# 第一章 引言\n\n"
        "$$[loss] L = a + b $$\n\n"
        "$$ E = mc^{2} $$\n\n"
        "见式 @eq:loss 与上式。\n", encoding="utf-8")
    out = tmp / "o.docx"
    p = run(SCRIPTS / "render_docx.py", "--draft", str(d), "--template", str(tpl),
            "--out", str(out), "--cover", "0", "--skip-toc")
    assert p.returncode == 0, p.stdout + p.stderr
    import zipfile
    xml = zipfile.ZipFile(out).read("word/document.xml").decode("utf-8")
    assert "（1-" in xml
    assert "SEQ eq" in xml, "公式编号应是 SEQ 域"
    assert "eq_loss" in xml, "公式应带书签"
    assert "REF eq_loss" in xml, "引用应是 REF 域（可点击超链接）"
    from docx import Document
    par_texts = [x.text for x in Document(str(out)).paragraphs]
    assert any("（1-1）" in x for x in par_texts), par_texts
    assert any("（1-2）" in x for x in par_texts), par_texts


def t_omml_unit(tmp):
    sys.path.insert(0, str(SCRIPTS))
    from omml import to_omml
    xml, bad = to_omml(r"\frac{a}{b} + x^2")
    assert "<m:f>" in xml and "<m:sSup>" in xml and not bad
    xml2, bad2 = to_omml(r"\ceil{x}")
    assert bad2 == {"ceil"} and "\ceil" in xml2


def t_render_omml(tmp):
    tpl = SCRIPTS.parent / "templates" / "seu-thesis-2025"
    if not (tpl / "base.docx").exists():
        return
    d = tmp / "d.md"
    d.write_text(
        "# 摘\\u3000要\n\n摘要。\n\n"
        "# 第一章 引言\n\n"
        "$$[loss] \\frac{a}{b} + \\alpha x^2 $$\n\n"
        "$$ \\ceil{x} + 1 $$\n\n"
        "见式 @eq:loss。\n", encoding="utf-8")
    out = tmp / "o.docx"
    r = run(SCRIPTS / "render_docx.py", "--draft", str(d), "--template", str(tpl),
            "--out", str(out), "--cover", "0", "--skip-toc")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "未支持命令" in (r.stdout + r.stderr)
    import zipfile
    xml = zipfile.ZipFile(out).read("word/document.xml").decode("utf-8")
    assert "<m:oMath" in xml, "公式没有转成 OMML"
    assert "<m:f>" in xml
    assert "\\ceil" in xml, "不支持的公式应原样保留"


def t_render_math_office(tmp):
    tpl = SCRIPTS.parent / "templates" / "seu-thesis-2025"
    if not (tpl / "base.docx").exists():
        return
    try:
        import latex2mathml  # noqa: F401
    except ImportError:
        return
    d = tmp / "d.md"
    d.write_text(
        "# 第一章 引言\n\n"
        "$$[m] \\begin{matrix} a & b \\\\ c & d \\end{matrix} $$\n", encoding="utf-8")
    out = tmp / "o.docx"
    r = run(SCRIPTS / "render_docx.py", "--draft", str(d), "--template", str(tpl),
            "--out", str(out), "--cover", "0", "--skip-toc", "--math", "office")
    assert r.returncode == 0, r.stdout + r.stderr
    import zipfile
    xml = zipfile.ZipFile(out).read("word/document.xml").decode("utf-8")
    assert "<m:oMath" in xml, "office 模式没产出公式对象"
    assert "<m:m>" in xml, "矩阵应变成 m:m"


def main():
    tests = [
        t_gate_blocks_bad, t_gate_clean_good, t_pom_view_and_receipt, t_figcheck_simcheck, t_tone_hint,
        t_schema, t_pipeline_end_to_end, t_pdf_font_and_sim_template, t_numbers2results, t_export_tex, t_export_tex_zh, t_figcheck_strict_claims, t_pipeline_strict_claims, t_doc_check,
        t_doc_check_negative, t_help_data, t_walkthrough, t_tone_report, t_tone_report_voice, t_pipeline_report, t_voice_anchor, t_render_docx, t_tone_report_anchor, t_pdf2txt,
        t_repro_init, t_start_draft, t_start_data, t_start_none,
        t_render_tables, t_compliance, t_compliance_bold_keywords, t_compliance_template, t_template_extra_sections, t_drop_extra, t_replay, t_replay_spec_check, t_import_citations, t_check_dois_pure, t_import_citations_score, t_pipeline_short_circuit, t_gate_explain, t_pagination_rules, t_figkit, t_figcheck_provenance, t_render_equations, t_omml_unit, t_render_omml, t_render_math_office,
    ]
    failed = 0
    tmp_root = Path(tempfile.mkdtemp(prefix="pom-smoke-"))
    for i, fn in enumerate(tests):
        d = tmp_root / f"t{i:02d}"
        d.mkdir()
        try:
            fn(d)
            print(f"ok   {fn.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {fn.__name__}: {e}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"ERR  {fn.__name__}: {type(e).__name__}: {e}")
    print(f"\n{len(tests) - failed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())





