# -*- coding: utf-8 -*-
"""tone-hint.py — 语言层“弱提示”（不做门禁）。

只报两条在段级站得住的指标：句长 CV、数字密度。
用法: python tone-hint.py <draft.md> [--percentiles <percentiles.csv>] [--json <out.json>]
退出码恒为 0（提示不阻断）。
"""
import argparse
import csv
import json
import re
import statistics
import sys
from pathlib import Path

DEFAULT_PCT = Path(__file__).resolve().parents[1] / "corpora" / "stats" / "zh" / "percentiles.csv"


def sentences(text):
    body = re.sub(r"(?m)^\s*#+.*$", "", text)          # 标题
    body = re.sub(r"(?m)^\s*\|.*$", "", body)           # 表格行
    body = re.sub(r"(?m)^\s*[-*+]\s+.*$", "", body)     # 列表行
    body = re.sub(r"\[[^\]]*\]", "", body)              # 引用编号
    body = re.sub(r"\s+", "", body)
    parts = [p for p in re.split(r"[。！？；]", body) if len(p) >= 10]
    return parts


def metrics(text):
    ss = sentences(text)
    lens = [len(s) for s in ss] or [0]
    mean = statistics.fmean(lens)
    cv = statistics.pstdev(lens) / mean if mean else 0.0
    body = re.sub(r"\[[^\]]*\]", "", text)
    chars = len(re.sub(r"\s", "", body)) or 1
    digits = len(re.findall(r"\d", body))
    return {"sent_len_cv": round(cv, 4), "digit_density": round(digits / chars * 1000, 2), "n_sent": len(ss)}


def load_pct(path):
    out = {}
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("metric"):
                out[row["metric"]] = row
    return out


def verdict(value, row):
    lo, hi = float(row["p5"]), float(row["p95"])
    if value < lo:
        return "low", f"低于人类 p5({lo})"
    if value > hi:
        return "high", f"高于人类 p95({hi})"
    return "in-range", f"落在人类 p5–p95({lo}–{hi})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("draft")
    ap.add_argument("--percentiles", default=str(DEFAULT_PCT))
    ap.add_argument("--json")
    a = ap.parse_args()

    raw = Path(a.draft).read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("gbk", errors="replace")

    m = metrics(text)
    rows = load_pct(a.percentiles) if Path(a.percentiles).exists() else {}
    out = []
    for key, label in (("sent_len_cv", "句长变异系数"), ("digit_density", "每千字数字")):
        row = rows.get(key)
        v = m[key]
        if not row:
            out.append((label, v, "unknown", "无基线"))
            continue
        tag, note = verdict(v, row)
        out.append((label, v, tag, note))

    print(f"tone-hint: {a.draft}")
    print(f"samples: n_sent={m['n_sent']}")
    for label, v, tag, note in out:
        print(f"  {label}: {v}  [{tag}] {note}")
    print("说明: 只提示不改写；AI 味在段级不可分（T10/T11），不要据此删内容。")
    if a.json:
        Path(a.json).write_text(
            json.dumps({"metrics": m, "hints": [{"metric": l, "value": v, "tag": t, "note": n} for l, v, t, n in out]},
                       ensure_ascii=False, indent=2),
            encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
