# -*- coding: utf-8 -*-
"""语言报告：只报不拦。

三块内容：
1. 信息密度——每段是否带具体事实（数字/单位/引文/限定条件），对照人类论文基线；
2. 句式定位——五类高发 AI 句式，给行号与原文；
3. 声音对照——可选，给作者旧稿时对比句长分布，判断「像不像你」。

退出码恒为 0：它不阻断任何流程，也不给「AI 味分数」。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[^。！？!?；;]+[。！？!?；;]?")
DIGIT = re.compile(r"\d+(?:\.\d+)?")
CITE = re.compile(r"\[\d+(?:\s*[,，\-–]\s*\d+)*\]")
QUALIFIER = re.compile(r"(约|大约|近似|不超过|至少|约占|可达|量级|左右|范围)")

# 基线：80 篇中文核心（机械工程学报/金属学报，2021–2022）实测中位数
HUMAN_DIGITS_PER_KILO = 27.7
HUMAN_CV_P50 = 0.559


def cjk_len(text: str) -> int:
    return len(CJK.findall(text))


def split_paragraphs(text: str):
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("!["):
            continue
        out.append(line)
    return out


def sentences(par: str):
    return [s.strip() for s in SENT.findall(par) if s.strip()]


def cv(values):
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    if mean == 0:
        return 0.0
    var = sum((v - mean) ** 2 for v in values) / len(values)
    return (var ** 0.5) / mean


def info_density(pars):
    body = "".join(pars)
    n_cjk = max(cjk_len(body), 1)
    digits = len(DIGIT.findall(body))
    per_kilo = round(digits * 1000 / n_cjk, 1)
    zero_fact = []
    for i, p in enumerate(pars, 1):
        if cjk_len(p) < 25:
            continue
        if not DIGIT.search(p) and not CITE.search(p) and not QUALIFIER.search(p):
            zero_fact.append((i, p[:40]))
    return {"digits": digits, "per_kilo": per_kilo, "zero_fact": zero_fact, "paras": len(pars)}


def syntax_hits(pars):
    hits = {"冒号空转": [], "翻案腔": [], "段首零主语": [], "破折号堆叠": [], "同长度句连排": []}
    for i, p in enumerate(pars, 1):
        if p.startswith("|") or cjk_len(p) < 15 or "关键词" in p[:12]:
            continue
        if "：" in p or ":" in p:
            head, _, tail = re.split(r"([：:])", p, maxsplit=1)[0], ":", re.split(r"[：:]", p, maxsplit=1)[1]
            if 8 < cjk_len(tail) < 25 and not DIGIT.search(head) and not head.rstrip().endswith("**"):
                hits["冒号空转"].append((i, p[:60]))
        if re.search(r"(不是|并非|不在于)[^。；]{0,25}(而是|而在于)", p):
            hits["翻案腔"].append((i, p[:60]))
        if re.match(r"^(通过|基于|针对|利用|采用|结合|围绕|面向)", p):
            hits["段首零主语"].append((i, p[:60]))
        if p.count("——") >= 2:
            hits["破折号堆叠"].append((i, p[:60]))
        ls = [len(s) for s in sentences(p)]
        if len(ls) >= 3:
            for j in range(len(ls) - 2):
                if max(ls[j:j + 3]) - min(ls[j:j + 3]) <= 3:
                    hits["同长度句连排"].append((i, p[:60]))
                    break
    return hits


def voice_stats(paths):
    lengths, commas, de = [], 0, 0
    total_cjk = 0
    for path in paths:
        text = path.read_text(encoding="utf-8", errors="ignore")
        for par in split_paragraphs(text):
            total_cjk += cjk_len(par)
            commas += par.count("，")
            de += par.count("的")
            for s in sentences(par):
                n = cjk_len(s)
                if n >= 5:
                    lengths.append(n)
    return {
        "sentence_p50": sorted(lengths)[len(lengths) // 2] if lengths else 0,
        "sentence_cv": round(cv(lengths), 3),
        "comma_per_kilo": round(commas * 1000 / max(total_cjk, 1), 1),
        "de_per_kilo": round(de * 1000 / max(total_cjk, 1), 1),
        "files": len(paths),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", required=True)
    ap.add_argument("--voice", help="作者旧稿目录（.md/.txt），可选")
    ap.add_argument("--out", help="写 markdown 报告")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    draft = Path(a.draft)
    if not draft.exists():
        print(f"E: 缺 {draft}", file=sys.stderr)
        return 2
    pars = split_paragraphs(draft.read_text(encoding="utf-8"))
    info = info_density(pars)
    hits = syntax_hits(pars)

    stats = voice_stats([draft]) if not a.voice else voice_stats(
        [p for p in Path(a.voice).rglob("*") if p.suffix.lower() in {".md", ".txt"} and p.is_file()]
    )
    report = {"draft": str(draft), "info": info, "hits": hits, "voice": stats}

    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    lines = ["# 语言报告（只报不拦，不给分数）", ""]
    lines.append(f"- 稿件：`{draft}`（{info['paras']} 段）")
    lines.append(f"- 数字：每千字 {info['per_kilo']} 个（人类论文中位 {HUMAN_DIGITS_PER_KILO}）"
                 + ("，偏低，优先补具体事实" if info["per_kilo"] < HUMAN_DIGITS_PER_KILO * 0.6 else ""))
    if info["zero_fact"]:
        lines.append(f"- 无具体事实的段落：{len(info['zero_fact'])} 段（数字/引文/限定条件都没有）")
        for i, head in info["zero_fact"][:8]:
            lines.append(f"  - {i}: {head}")
    lines.append("")
    lines.append("## 句式定位")
    for k, items in hits.items():
        if not items:
            continue
        lines.append(f"- **{k}** {len(items)} 处")
        for i, head in items[:5]:
            lines.append(f"  - {i}: {head}")
    lines.append("")
    lines.append("## 声音对照")
    label = "作者旧稿" if a.voice else "本稿自比（无旧稿时不作判断）"
    lines.append(f"- {label}：句长中位 {stats['sentence_p50']}，CV {stats['sentence_cv']}，"
                 f"逗号 {stats['comma_per_kilo']}/千字，「的」{stats['de_per_kilo']}/千字")
    if a.voice:
        lines.append(f"- 人类论文 CV 中位 {HUMAN_CV_P50}：CV 明显偏低说明句长过于整齐")
    lines.append("")
    lines.append("> 这些指标只用于定位，不用于判定「是否 AI 写」。长度匹配后的 AUC 已在 T11 实测为随机水平，"
                 "任何「AI 味分数」都不该进阻断门。")

    text = "\n".join(lines)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"[OK] {a.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
