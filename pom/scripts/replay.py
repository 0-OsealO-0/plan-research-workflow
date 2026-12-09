"""replay.py — 「要点复现」基准：只拿 spec.yaml 重写，再和原文比。

用法：
  python replay.py compare --spec spec.yaml --draft draft.md --original original.txt [--out report.md]
  python replay.py spec --pdf x.pdf --out spec.yaml   # 只抽骨架占位，语义提取仍需人/模型

比什么：
  1 主张覆盖：spec.claims[*].keywords 是否都在复现稿里出现
  2 数字一致性：spec.key_numbers 的数值是否写进稿子
  3 章节覆盖：spec.sections 的一级标题是否齐全
  4 抄袭下限：5-gram Jaccard <0.05 且最长公共子串 ≤200 字符（防止「复现」变成「照抄」）
退出码：0 = 主张全覆盖、数字 ≥80%、章节齐全、Jaccard <0.05 且 LCS ≤200；1 = 否则；2 = 输入错误。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml


BOILERPLATE_SECTIONS = {"keywords", "author information", "acknowledgment",
                        "acknowledgements", "conflicts of interest", "funding",
                        "data availability statement"}


def is_boilerplate(name):
    return " ".join(str(name).strip().lower().split()) in BOILERPLATE_SECTIONS


def flat(s: str) -> str:
    """小写、连字符折平、压空白；原文有 – 与 - 混用。"""
    s = s.lower()
    for ch in ("-", "\u2013", "\u2014", "\u2212"):
        s = s.replace(ch, " ")
    return " ".join(s.split())


def norm(s: str) -> list[str]:
    s = s.lower()
    return re.findall(r"[a-z0-9%.\-]+", s)


def shingles(tokens: list[str], k: int = 5) -> set:
    return {" ".join(tokens[i:i + k]) for i in range(max(0, len(tokens) - k + 1))}


def lcs_len(a: str, b: str) -> int:
    """近似：用 difflib 求最长匹配块。"""
    import difflib

    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return max((m.size for m in m.get_matching_blocks()), default=0)


def parse_args(argv):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("compare")
    c.add_argument("--spec", required=True)
    c.add_argument("--draft", required=True)
    c.add_argument("--original", required=True)
    c.add_argument("--out")
    return ap.parse_args(argv)


def main(argv=None):
    a = parse_args(argv)
    if a.cmd != "compare":
        print("E: 只实现了 compare", file=sys.stderr)
        return 2
    for p in (a.spec, a.draft, a.original):
        if not Path(p).exists():
            print(f"E: 找不到 {p}", file=sys.stderr)
            return 2

    spec = yaml.safe_load(Path(a.spec).read_text(encoding="utf-8-sig")) or {}
    draft = Path(a.draft).read_text(encoding="utf-8-sig")
    orig = Path(a.original).read_text(encoding="utf-8-sig", errors="ignore")
    low = flat(draft)

    claims = spec.get("claims") or []
    cov = []
    for c in claims:
        kws = [str(k).lower() for k in (c.get("keywords") or [])]
        hit = [k for k in kws if flat(k) in low]
        cov.append((c.get("id", "?"), len(hit), len(kws), [k for k in kws if k not in hit]))

    cond = []
    for c in claims:
        raw = str(c.get("conditions") or "").strip()
        if not raw:
            continue
        parts = [p.strip() for p in re.split(r"[、,，;；]", raw) if p.strip()]
        hit = [p for p in parts if flat(p) in low]
        cond.append((c.get("id", "?"), len(hit), len(parts), [p for p in parts if p not in hit]))

    nums = spec.get("key_numbers") or []
    num_hit = 0
    num_miss = []
    for n in nums:
        v = n.get("value")
        if v is None:
            continue
        if isinstance(v, float):
            forms = {f"{v:g}", f"{v:.2f}"}
        else:
            forms = {str(v)}
        if any(f in draft for f in forms):
            num_hit += 1
        else:
            num_miss.append(v)

    sections = [s for s in (spec.get("sections") or [])]
    sec_miss = [s for s in sections if s.split()[0].lower() not in low and not is_boilerplate(s)]

    dt, ot = norm(draft), norm(orig)
    sd, so = shingles(dt), shingles(ot)
    jac = len(sd & so) / max(1, len(sd | so))
    lcs = lcs_len(draft, orig)

    ok_claims = all(h == n for _, h, n, _ in cov)
    ok_cond = all(h == n for _, h, n, _ in cond)
    num_ratio = num_hit / max(1, num_hit + len(num_miss))
    ok = ok_claims and ok_cond and num_ratio >= 0.8 and not sec_miss and jac < 0.05 and lcs <= 200

    lines = ["# 复现差距报告", "", f"- 原文：{a.original}（{len(orig)} 字符）", f"- 复现稿：{a.draft}（{len(draft)} 字符）"]
    lines += ["", "## 主张覆盖"]
    for cid, h, n, miss in cov:
        lines.append(f"- {cid}: {h}/{n}" + (f"  缺 {miss}" if miss else "  ✓"))
    if cond:
        lines += ["", "## 条件覆盖"]
        for cid, h, n, miss in cond:
            lines.append(f"- {cid}: {h}/{n}" + (f"  缺 {miss}" if miss else "  ✓"))
    lines += ["", "## 数字一致性", f"- 命中 {num_hit}/{num_hit + len(num_miss)}" + (f"，缺 {num_miss}" if num_miss else "  ✓")]
    lines += ["", "## 章节覆盖", f"- 缺 {sec_miss}" if sec_miss else "- 一级标题齐全  ✓"]
    lines += ["", "## 抄袭下限", f"- 5-gram Jaccard = {jac:.4f}（阈值 0.05）", f"- 最长公共子串 = {lcs} 字符"]
    lines += ["", "## 判定", f"- {'PASS' if ok else 'FAIL'}（主张={'全' if ok_claims else '未全'}，条件={'全' if ok_cond else '缺'}，数字={num_ratio:.0%}，章节={'全' if not sec_miss else '缺'}，Jaccard={jac:.3f}）"]

    text = "\n".join(lines) + "\n"
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"[OK] {a.out}")
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())




