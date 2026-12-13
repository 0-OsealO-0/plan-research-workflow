# -*- coding: utf-8 -*-
"""pipeline.py — 一键跑完整链路：schema → gate → figcheck → simcheck → tone-hint → receipt → 报告。

用法:
  python pipeline.py paper.yaml [--draft draft.md] [--out DIR] [--no-html]
退出码: 0 PASS 或 explore 部分检查, 1 BLOCK, 2 ERROR, 3 INCOMPLETE。
产出: <out>/report.json、<out>/report.md、<out>/report.html、<out>/receipt.json（并追加 runlog.md）。
"""
import argparse
import html
import json
import os
import tempfile
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable

if __package__:
    from .manuscript import GENERATED, find_draft
else:
    from manuscript import GENERATED, find_draft

# 责任分级：机器担保 / 需人复核 / 只能作者签字
STEP_CLASS = {
    "schema": ("inspection", "结构与字段完整性，机器可验"),
    "gate(I1–I4)": ("inspection", "主张-证据、数字、引用核验状态，机器可验"),
    "scan-numbers": ("inspection", "正文数字候选扫描，不推断归属"),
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
                       encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    return p.returncode, (p.stdout or "") + (p.stderr or "")


GATE = "gate(I1–I4)"


def evaluate(mode, draft, results, findings, error, extra=False, evidence=False):
    # Coverage counts logical checks, not report generation or extraction tasks.
    planned = ["schema", "I1", "I2", "I3", "I4", "scan-numbers",
               "figcheck", "simcheck", "compliance", "tone-hint"]
    if extra:
        planned.append("tone-report")
    ran = {r["name"] for r in results if r["code"] in (0, 1) and r["status"] != "ERROR"}
    if GATE in ran:
        ran.update(["I1", "I3"])
        if draft:
            ran.update(["I2", "I4"])
    na = []
    missing = []
    if evidence:
        planned.append("evidence")
        if findings.get("evidence") is not None:
            if any(x[1] == "evidence" for x in findings["reports"]):
                missing.append("实验依据不完整或需复核，请查看 evidence 明细")
            else:
                ran.add("evidence")
    if not draft:
        missing.append("正文缺失或候选不唯一，请用 --draft 指定正文")
    if "I2" in ran:
        if not findings["has_results"]:
            ran.remove("I2")
            if findings["paper_type"] == "experimental":
                missing.append("实验论文未声明 results")
            else:
                na.append("I2")
        elif any(x[1] == "I2" for x in findings["reports"]):
            ran.remove("I2")
            missing.append("部分数字无法绑定指标，请复核并在正文中标明指标名")
    executed = [k for k in planned if k in ran]
    skipped = [k for k in planned if k not in ran and k not in na]
    coverage = {"status": "PARTIAL" if skipped else "COMPLETE", "executed": executed,
                "skipped": skipped, "not_applicable": na, "total": len(planned) - len(na)}
    blocks = sum(r["status"] == "BLOCK" for r in results)
    if mode == "release":
        blocks += len(missing)
    if error:
        return "ERROR", 2, blocks, coverage, [error]
    if blocks:
        return "BLOCK", 1, blocks, coverage, missing
    if skipped:
        return "INCOMPLETE", (0 if mode == "explore" else 3), 0, coverage, missing
    return "PASS", 0, 0, coverage, []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pom")
    ap.add_argument("--draft", default="")
    ap.add_argument("--mode", choices=("explore", "validate", "release"), default="validate")
    ap.add_argument("--out", default="")
    ap.add_argument("--no-html", action="store_true")
    ap.add_argument("--report", action="store_true", help="额外产出 language-report.md（只报不拦）")
    ap.add_argument("--strict-claims", action="store_true", help="图未绑定主张算 block（默认只 report）")
    ap.add_argument("--no-short-circuit", action="store_true", help="有致命阻断也跑完全部检查（默认短路）")
    ap.add_argument("--evidence", action="store_true", help="启用实验依据核验")
    a = ap.parse_args()

    pom = Path(a.pom).resolve()
    out = Path(a.out).resolve() if a.out else pom.parent
    if pom.name.casefold() in GENERATED and pom.parent == out:
        ap.error("输入和报告路径冲突，请另选 --out")
    out.mkdir(parents=True, exist_ok=True)
    # Never overwrite a user's manuscript bearing a reserved output name.
    dest = out / "report.md"
    if dest.exists() and not dest.read_bytes().startswith("# 质量报告：".encode()):
        ap.error("report.md 已存在且非本工具生成，请另选 --out")
    error = ""
    draft = None
    try:
        if not pom.is_file():
            raise ValueError(f"找不到 {pom}")
        draft = find_draft(pom, a.draft)
    except (OSError, ValueError) as exc:
        error = str(exc)

    fig_args = [HERE / "figcheck.py", pom, "--base", str(pom.parent)] + (["--strict-claims"] if a.strict_claims else [])
    steps = [("schema", [HERE / "pom.py", "schema", pom], True)]
    steps.append((GATE, [HERE / "gate.py", pom] + (["--draft", str(draft)] if draft else []), True))
    if draft:
        steps.append(("scan-numbers", [HERE / "gate.py", pom, "--draft", str(draft), "--scan-numbers"], False))
        steps.append(("numbers2results", [HERE / "numbers2results.py", str(draft),
                                          "--out", str(out / "results-candidates.md")], False))
    steps += [
        ("figcheck", fig_args, True),
        ("simcheck", [HERE / "simcheck.py", pom], False),
    ]
    if draft:
        steps.append(("compliance", [HERE / "compliance.py", str(draft), "--paper", str(pom)], False))
        steps.append(("tone-hint", [HERE / "tone-hint.py", str(draft)], False))
        if a.report:
            steps.append(("tone-report", [HERE / "tone-report.py", "--draft", str(draft), "--out", str(out / "language-report.md")], False))

    results = []
    findings = {"blocks": [], "reports": []}
    shorted = False
    if not error:
        steps.append(("receipt", [HERE / "pom.py", "receipt", pom, "--out", out]
                      + (["--inputs", draft] if draft else []), True))
        with tempfile.TemporaryDirectory() as tmp:
            gate_json = Path(tmp) / "gate.json"
            for name, argv, blocking in steps:
                if shorted and name != "receipt":
                    continue
                if name == GATE:
                    argv += ["--json", gate_json]
                    if a.evidence:
                        argv.append("--evidence")
                code, text = run([str(x) for x in argv])
                if code not in (0, 1) or "Traceback (most recent call last)" in text or (name == "receipt" and code):
                    error = f"{name} 执行失败，exit={code}"
                elif name == GATE:
                    try:
                        findings = json.loads(gate_json.read_text(encoding="utf-8"))
                    except (OSError, ValueError) as exc:
                        error = f"门禁结果读取失败：{exc}"
                status = "OK"
                if error:
                    status = "ERROR"
                elif code:
                    status = "BLOCK" if blocking else "WARN"
                elif "[REPORT]" in text:
                    status = "WARN"
                results.append(dict(name=name, code=code, blocking=blocking, text=text, status=status))
                print(f"[{name}] exit={code}")
                if error:
                    break
                if status == "BLOCK" and not a.no_short_circuit:
                    shorted = True

    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    verdict, exit_code, blocks, coverage, reasons = evaluate(
        a.mode, draft, results, findings, error, a.report, a.evidence)
    summary = {"evidence_enabled": a.evidence, "mode": a.mode, "generated_at": now, "paper": str(pom),
               "draft": str(draft) if draft else None, "verdict": verdict, "exit_code": exit_code,
               "coverage": coverage, "reasons": reasons, "findings": findings, "steps": results}
    (out / "report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    info = (f"{a.mode} · {coverage['status']} · 已执行 {len(coverage['executed'])}/{coverage['total']}"
            f" · 未完成：{', '.join(coverage['skipped']) or '无'}"
            f" · 不适用：{', '.join(coverage['not_applicable']) or '无'}")
    info += " · 实验依据核验：" + ("开启" if a.evidence else "未开启")
    detail = "；".join(reasons)
    info = info.replace("figcheck", "图表检查").replace("simcheck", "仿真检查")
    print(f"{verdict} · {info} {detail}")
    md = [f"# 质量报告：{pom.parent.name}", "", f"- 生成时间：{now}",
          f"- paper.yaml：`{pom}`", f"- 草稿：`{draft}`" if draft else "- 草稿：无",
          f"- 结论：**{verdict}**（{blocks} 项阻断）", f"- {info}", detail, ""]
    if shorted:
        md += ["## 已短路", "", "前置检查有阻断，后续跳过的检查见覆盖明细。"
               "先把上面标 block 的修掉（`gate.py <paper.yaml> --explain` 会逐条说明判据与修法），再 `--no-short-circuit` 跑全量看剩余问题。", ""]
    for r in results:
        tag = r["status"]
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
        "gate(I1–I4)": [str(HERE / "gate.py"), pom] + (["--draft", str(draft)] if draft else []) + (["--evidence"] if a.evidence else []),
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
            f"<td>{r['status']}</td></tr>"
            for r in results)
        sections = "".join(
            f"<section><h2>{html.escape(r['name'])} <small>exit={r['code']}</small></h2>"
            f"<pre>{html.escape(r['text'].rstrip())}</pre></section>" for r in results)
        color = "#1b6e3a" if verdict == "PASS" else "#b3261e"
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
<p>{html.escape(info)}</p><p>{html.escape(detail)}</p>
<table><tr><th>检查</th><th>exit</th><th>性质</th></tr>{rows}</table>
{sections}
<section><h2>这些检查管不到的事</h2><ul>
<li>正文断言是否真被引文支持</li><li>仿真参数是否符合物理</li>
<li>图是否由脚本真实生成</li><li>贡献是否成立</li></ul></section>
</html>"""
        (out / "report.html").write_text(doc, encoding="utf-8", newline="\n")
        print(f"report -> {out / 'report.html'}")

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
