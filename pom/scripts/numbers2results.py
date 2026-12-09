# -*- coding: utf-8 -*-
"""numbers2results.py — 从正文里抽「可能是 results 的数字」，生成候选表。

用法: python numbers2results.py <draft.md> [--out results-candidates.md] [--min-hit 1]
只做候选：人工确认后写入 paper.yaml 的 results[]。
退出码: 0 正常, 2 输入错误。
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

UNIT = r"(?:km|m|cm|mm|s|ms|min|h|kg|g|t|%|℃|°C|K|W|kW|MW|Wh|kWh|mAh|Ah|V|kV|mA|A|Hz|kHz|MHz|dB|Pa|kPa|MPa|GPa|N|kN|Nm|r/min|rpm|L|mL|W/(m·K))"
NUM = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(" + UNIT + r")(?![\w])")
SKIP = [re.compile(r"\[\d+\]"), re.compile(r"§[\d.]+"), re.compile(r"图\s*\d+"), re.compile(r"表\s*\d+"),
        re.compile(r"(19|20)\d{2}\s*年"), re.compile(r"^\s*#"), re.compile(r"^\s*[|>]")]


def extract(path: Path):
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("gbk", errors="replace")
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        if any(p.search(line) for p in SKIP):
            continue
        for m in NUM.finditer(line):
            value, unit = m.group(1), m.group(2)
            ctx = line.strip()[max(0, m.start() - 18):m.end() + 12]
            hits.append((value, unit, ctx, i))
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("draft")
    ap.add_argument("--out", default="")
    ap.add_argument("--min-hit", type=int, default=1)
    a = ap.parse_args()
    p = Path(a.draft)
    if not p.exists():
        print(f"E: 找不到 {p}", file=sys.stderr)
        return 2
    hits = extract(p)
    # 按 (value, unit) 聚合，保留首次上下文与次数
    agg = {}
    for value, unit, ctx, line in hits:
        key = (value, unit)
        if key not in agg:
            agg[key] = {"ctx": ctx, "line": line, "n": 0}
        agg[key]["n"] += 1
    rows = [(k[0], k[1], v) for k, v in agg.items() if v["n"] >= a.min_hit]
    rows.sort(key=lambda r: (-r[2]["n"], r[0]))

    lines = ["# results 候选（自动抽取，人工确认后写入 paper.yaml 的 results[]）", ""]
    lines.append("| 值 | 单位 | 出现次数 | 首次位置 | 上下文 |")
    lines.append("|---|---|---|---|---|")
    for value, unit, v in rows:
        lines.append(f"| {value} | {unit} | {v['n']} | 第 {v['line']} 行 | {v['ctx']} |")
    lines += ["", f"共 {len(rows)} 个候选 / {len(hits)} 处命中。写进 results 前先判断：是结论数字还是参数数字。"]
    out = Path(a.out) if a.out else p.parent / "results-candidates.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"hits={len(hits)} candidates={len(rows)} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
