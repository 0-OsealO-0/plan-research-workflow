# -*- coding: utf-8 -*-
"""pipeline.py — 一键跑完整链路：schema → gate → figcheck → simcheck → tone-hint → receipt → 报告。

用法:
  python pipeline.py paper.yaml [--draft draft.md] [--out DIR] [--no-html]
退出码: 0 全过（允许只有 report 级提示）, 1 有 block, 2 环境错误。
产出: <out>/report.md、<out>/report.html、<out>/receipt.json（并追加 runlog.md）。
"""
import argparse
import html
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
DEFAULT_DRAFT_NAMES = ["draft_v3_seu.md", "draft.md", "content.md", "正文.md"]

# 责任分级：机器担保 / 需人复核 / 只能作者签字
STEP_CLASS = {
    "schema": ("inspection", "结构与字段完整性，机器可验"),
    "gate(I1–I4)": ("inspection", "主张-证据、数字、引用核验状态，机器可验"),
    "scan-numbers": ("inspection", "草稿数字与 results 的一致性，机器可验"),
    "numbers2results": ("attestation", "从正文抽出候选数字，需你确认归属"),
    "figcheck": ("inspection", "图文件、图源脚本、编号绑定，机器可验"),
    "simcheck": ("inspection", "仿真参数是否写全、是否注明来源，机器可验"),
    "compliance": ("attestation", "模板要求的存在性检查；声明内容真假需你负责"),
    "tone-hint": ("attestation", "句式为模型建议，非判定"),
    "tone-report": ("attestation", "语言报告供参考，不作门禁"),
    "receipt": ("inspection", "回执与 runlog 追加，机器可验"),
}
CLASS_DOC = [
    ("inspection", "机器可验", "通过即表示结构完整；不表示内容正确"),
    ("attestation", "需你复核", "机器只能查「有没有」，内容真假要你自己判断"),
    ("user-attest", "需你签字", "引文是否支持断言、图源、数据可用性、查重、AI 声明——门禁不作担保"),
]


def run(argv):
    p = subprocess.run([PY, *argv], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def find_draft(pom: Path, explicit: str):
    if explicit:
        return Path(explicit)
    d = pom.parent
    for n in DEFAULT_DRAFT_NAMES:
        if (d / n).exists():
            return d / n
    cands = sorted(x for x in d.glob("*.md") if "paper" not in x.name and "账本" not in x.name
                   and "candidate" not in x.name and "清单" not in x.name)
    return cands[0] if cands else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pom")
    ap.add_argument("--draft", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--no-html", action="store_true")
    ap.add_argument("--report", action="store_true", help="额外产出 language-report.md（只报不拦）")
    ap.add_argument("--strict-claims", action="store_true", help="图未绑定主张算 block（默认只 report）")
    ap.add_argument("--no-short-circuit", action="store_true", help="有致命阻断也跑完全部检查（默认短路）")
    a = ap.parse_args()

    pom = Path(a.pom).resolve()
    if not pom.exists():
        print(f"E: 找不到 {pom}", file=sys.stderr)
        return 2
    out = Path(a.out).resolve() if a.out else pom.parent
    out.mkdir(parents=True, exist_ok=True)
    draft = find_draft(pom, a.draft)
    if draft is None:
        print("W: 没找到草稿，跳过 I2/I4 与 tone-hint", file=sys.stderr)

    fig_args = [HERE / "figcheck.py", pom, "--base", str(pom.parent)] + (["--strict-claims"] if a.strict_claims else [])
    steps = [("schema", [HERE / "pom.py", "schema", pom], True)]
    steps.append(("gate(I1–I4)", [HERE / "gate.py", pom] + (["--draft", str(draft)] if draft else []), True))
    if draft:
        steps.append(("scan-numbers", [HERE / "gate.py", pom, "--draft", str(draft), "--scan-numbers"], False))
    if draft:
        steps.append(("numbers2results", [HERE / "numbers2results.py", str(draft),
                                          "--out", str(out / "results-candidates.md")], False))
    steps += [
        ("figcheck", fig_args, True),
        ("simcheck", [HERE / "simcheck.py", pom], False),
    ]
    if draft:
        steps.append(("compliance", [HERE / "compliance.py", str(draft), "--paper", str(pom)], False))
    if draft:
        steps.append(("tone-hint", [HERE / "tone-hint.py", str(draft)], False))
        if a.report:
            steps.append(("tone-report", [HERE / "tone-report.py", "--draft", str(draft), "--out", str(out / "language-report.md")], False))

    results, blocks, shorted = [], 0, False
    for name, argv, blocking in steps:
        code, text = run([str(x) for x in argv])
        if blocking and code != 0:
            blocks += 1
        if code == 2:
            print(f"E: {name} 环境错误", file=sys.stderr)
            print(text)
            return 2
        results.append({"name": name, "code": code, "blocking": blocking, "text": text})
        print(f"[{name}] exit={code}")
        # 短路：致命阻断（结构/主张/图）先修，再谈其他检查
        if blocking and code != 0 and not a.no_short_circuit:
            shorted = True
            print("!! 前置致命缺陷：只报阻断项，其余检查已跳过（--no-short-circuit 可跑全量）")
            break

    code, text = run([str(HERE / "pom.py"), "receipt", str(pom), "--out", str(out)]
                     + (["--inputs", str(draft)] if draft else []))
    results.append({"name": "receipt", "code": code, "blocking": False, "text": text})
    print(text.rstrip())

    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    verdict = "BLOCK" if blocks else "PASS"
    md = [f"# 质量报告：{pom.parent.name}", "", f"- 生成时间：{now}",
          f"- paper.yaml：`{pom}`", f"- 草稿：`{draft}`" if draft else "- 草稿：无",
          f"- 结论：**{verdict}**（{blocks} 项阻断）", ""]
    if shorted:
        md += ["## 已短路", "", "前置检查有致命阻断，后续检查（数字/图/仿真/合规/语言）已跳过。"
               "先把上面标 block 的修掉（`gate.py <paper.yaml> --explain` 会逐条说明判据与修法），再 `--no-short-circuit` 跑全量看剩余问题。", ""]
    for r in results:
        tag = "block" if (r["blocking"] and r["code"] != 0) else ("info" if r["code"] == 0 else "report")
        cls, why = STEP_CLASS.get(r["name"], ("inspection", "机器可验"))
        md += [f"## {r['name']}（exit={r['code']}, {tag}）· [{cls}]", "", f"> {why}", "", "```", r["text"].rstrip(), "```", ""]
    md += ["## 责任分级（谁签字）", ""]
    for cls, title, desc in CLASS_DOC:
        md += [f"- **[{cls}] {title}**：{desc}"]
    md += ["", "## 这些检查管不到的事", "",
           "- 正文断言是否真被引文支持（I4 只查文献是否核验过，不查 support 对不对）",
           "- 仿真参数是否符合物理（只查有没有写、有没有说来源）",
           "- 图是否由脚本真实生成（只查能不能追到脚本，不检查内容一致性）",
           "- 贡献是否成立（I3 只查贡献挂不挂主张）", ""]

    repair = {
        "schema": [str(HERE / "pom.py"), "schema", pom],
        "gate(I1–I4)": [str(HERE / "gate.py"), pom] + (["--draft", str(draft)] if draft else []),
        "scan-numbers": [str(HERE / "gate.py"), pom] + (["--draft", str(draft), "--scan-numbers"] if draft else ["--scan-numbers"]),
        "figcheck": [str(x) for x in fig_args],
        "simcheck": [str(HERE / "simcheck.py"), pom],
        "numbers2results": ([str(HERE / "numbers2results.py"), str(draft), "--out", "results-candidates.md"]
                            if draft else []),
        "tone-hint": [str(HERE / "tone-hint.py"), str(draft)] if draft else [],
    }
    fails = [r for r in results if r["code"] != 0 and r["name"] in repair]
    if fails:
        md += ["## 未通过项与修复命令", ""]
        for r in fails:
            kind = "block（必须改）" if r["blocking"] else "提示（可绕过，但要登记）"
            md += [f"- **{r['name']}**（{kind}）", "", "```powershell",
                   f"& {PY} " + " ".join(f'"{x}"' for x in repair[r["name"]]),
                   "```", ""]
    else:
        md += ["## 未通过项与修复命令", "", "无。", ""]
    report_md = out / "report.md"
    report_md.write_text("\n".join(md), encoding="utf-8", newline="\n")
    print(f"report -> {report_md}")

    if not a.no_html:
        rows = "".join(
            f"<tr><td>{html.escape(r['name'])}</td><td>{r['code']}</td>"
            f"<td>{'阻断' if r['blocking'] and r['code'] != 0 else ('信息' if r['code'] == 0 else '提示')}</td></tr>"
            for r in results)
        sections = "".join(
            f"<section><h2>{html.escape(r['name'])} <small>exit={r['code']}</small></h2>"
            f"<pre>{html.escape(r['text'].rstrip())}</pre></section>" for r in results)
        color = "#b3261e" if blocks else "#1b6e3a"
        doc = f"""<!doctype html><html lang="zh"><meta charset="utf-8">
<title>质量报告 {html.escape(pom.parent.name)}</title>
<style>
 body{{font:15px/1.65 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif;max-width:900px;margin:40px auto;padding:0 20px;color:#1a1a1a}}
 h1{{font-size:24px;margin:0 0 6px}} .meta{{color:#666;font-size:13px}}
 .badge{{display:inline-block;padding:2px 10px;border-radius:999px;color:#fff;background:{color};font-size:13px}}
 table{{border-collapse:collapse;width:100%;margin:18px 0}} td,th{{border-bottom:1px solid #e5e5e5;padding:7px 8px;text-align:left;font-size:14px}}
 pre{{background:#f6f6f4;padding:12px;overflow:auto;font-size:12.5px;line-height:1.5}}
 section{{margin-top:22px}} h2{{font-size:16px}} small{{color:#888;font-weight:400}}
</style>
<h1>质量报告：{html.escape(pom.parent.name)}</h1>
<p class="meta">{now} · <span class="badge">{verdict}</span> · {blocks} 项阻断</p>
<table><tr><th>检查</th><th>exit</th><th>性质</th></tr>{rows}</table>
{sections}
<section><h2>这些检查管不到的事</h2><ul>
<li>正文断言是否真被引文支持</li><li>仿真参数是否符合物理</li>
<li>图是否由脚本真实生成</li><li>贡献是否成立</li></ul></section>
</html>"""
        (out / "report.html").write_text(doc, encoding="utf-8", newline="\n")
        print(f"report -> {out / 'report.html'}")

    return 1 if blocks else 0


if __name__ == "__main__":
    raise SystemExit(main())

