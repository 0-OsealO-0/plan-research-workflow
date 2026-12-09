# -*- coding: utf-8 -*-
"""从一批论文正文里提取「声音锚」：句长分布、标点与用词密度。

用途：给 tone-report.py --voice-yaml 提供可比基线，回答「这段文字像不像这个领域/这位作者」。
只做统计，不生成文本，也不把任何原文写进输出。
"""
from __future__ import annotations

import argparse
import re
import statistics as st
import sys
from pathlib import Path

import yaml

CJK = re.compile(r"[\u4e00-\u9fff]")
EN_SENT = re.compile(r"(?<=[.!?])\s+")
ZH_SENT = re.compile(r"(?<=[。！？；])")
WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")
HEDGE = re.compile(r"\b(may|might|could|suggest|appears?|likely|possibly|probably|tends?)\b", re.I)
PASSIVE = re.compile(r"\b(is|are|was|were|be|been|being)\s+\w+(?:ed|en)\b", re.I)
FIRST = re.compile(r"\b(we|our|us|I|my)\b", re.I)


def pct(values, q):
    if not values:
        return 0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[idx]


def cv(values):
    if len(values) < 2:
        return 0.0
    m = st.mean(values)
    return st.pstdev(values) / m if m else 0.0


def per_kilo(count, base):
    return round(count * 1000 / base, 2) if base else 0.0


def analyse(paths):
    cjk_total = sum(len(CJK.findall(p.read_text(encoding="utf-8", errors="ignore"))) for p in paths)
    latin_total = sum(len(re.findall(r"[A-Za-z]", p.read_text(encoding="utf-8", errors="ignore"))) for p in paths)
    lang = "zh" if cjk_total > latin_total else "en"
    sent_lens, commas, digits, hedges, passives, firsts = [], 0, 0, 0, 0, 0
    base_units = 0
    for p in paths:
        text = p.read_text(encoding="utf-8", errors="ignore")
        text = re.sub(r"-\n", "", text)
        text = re.sub(r"\n(?=[a-z])", " ", text)
        base_units += len(WORD.findall(text)) if lang == "en" else len(CJK.findall(text))
        commas += text.count(",") if lang == "en" else text.count("，")
        digits += len(re.findall(r"\d+(?:\.\d+)?", text))
        hedges += len(HEDGE.findall(text))
        passives += len(PASSIVE.findall(text))
        firsts += len(FIRST.findall(text))
        flat = " ".join(text.split())
        raw = [s.strip() for s in (EN_SENT if lang == "en" else ZH_SENT).split(flat) if s.strip()]
        for sent in raw:
            n = len(WORD.findall(sent)) if lang == "en" else len(CJK.findall(sent))
            if n < (5 if lang == "en" else 8):
                continue
            if re.fullmatch(r"[\d\s.,;:%-]+", sent):
                continue
            sent_lens.append(n)
    return {
        "language": lang,
        "files": [p.name for p in paths],
        "sentences": len(sent_lens),
        "metrics": {
            "sentence_len": {
                "p10": pct(sent_lens, 0.10), "p25": pct(sent_lens, 0.25), "p50": pct(sent_lens, 0.50),
                "p75": pct(sent_lens, 0.75), "p90": pct(sent_lens, 0.90), "cv": round(cv(sent_lens), 3),
            },
            "comma_per_kilo": per_kilo(commas, base_units),
            "digit_per_kilo": per_kilo(digits, base_units),
            "hedge_per_kilo": per_kilo(hedges, base_units),
            "passive_per_kilo": per_kilo(passives, base_units),
            "first_person_per_kilo": per_kilo(firsts, base_units),
        },
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="正文目录（.txt/.md），不含参考文献")
    ap.add_argument("--out", required=True, help="写 voice.yaml")
    ap.add_argument("--label", default="")
    a = ap.parse_args(argv)
    paths = sorted(p for p in Path(a.src).rglob("*") if p.suffix.lower() in {".txt", ".md"} and p.is_file())
    if len(paths) < 3:
        print(f"E: 语料不足 3 篇（{len(paths)}）", file=sys.stderr)
        return 1
    data = analyse(paths)
    data["label"] = a.label or Path(a.src).name
    data["caveat"] = "统计基线，不用于判定 AI 写作；样本少时只看 p10–p90 区间，不要卡单点。"
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"[OK] {a.out} ({data['sentences']} sentences, {len(paths)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
