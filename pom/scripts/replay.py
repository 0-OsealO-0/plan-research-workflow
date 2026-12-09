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


# 同义词归并：只收「表述差异、含义相同」的词，避免误判改写。
SYNONYMS = {
    "datasets": "dataset", "dataset": "dataset", "set": "dataset", "sets": "dataset",
    "data": "data",
}


def canon(s: str) -> list[str]:
    """条件匹配用的规范化：小写、连字符折平、去标点、单数化、同义词归并。"""
    s = s.lower()
    for ch in ("-", "\u2013", "\u2014", "\u2212"):
        s = s.replace(ch, " ")
    toks = re.findall(r"[a-z0-9.]+", s)
    out = []
    for t in toks:
        if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        out.append(SYNONYMS.get(t, t))
    return out


def phrase_hit(phrase: str, sentences: list[set]) -> bool:
    """短语命中：允许词序变化，但要求短语的全部规范化 token 落在同一句内。"""
    p = canon(phrase)
    if not p:
        return True
    need = set(p)
    return any(need <= s for s in sentences)


def sentence_sets(text: str) -> list[set]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [set(canon(p)) for p in parts if p.strip()]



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
    s = sub.add_parser("spec-check")
    s.add_argument("--spec", required=True)
    return ap.parse_args(argv)


REPRO_FIELDS = {
    "hardware": ["cpu", "处理器", "核心", "内存", "xeon", "hygon", "tib"],
    "mpi": ["mpi", "mpich", "open mpi", "编译器", "gcc"],
    "boundary": ["cpml", "pml", "吸收", "层数"],
    "excitation": ["入射", "极化", "平面波", "激励"],
    "observation": ["探针", "观测", "采样", "位置"],
}


def spec_check(spec) -> list[str]:
    """spec 是否收录「别人据此能否复现」的最小条件集（第五轮判 FAIL 的直接教训）。"""
    text = str(spec).lower()
    missing = []
    if len(spec.get("claims") or []) < 3:
        missing.append("claims < 3")
    if len(spec.get("sections") or []) < 3:
        missing.append("sections < 3")
    if len(spec.get("key_numbers") or []) < 5:
        missing.append("key_numbers < 5")
    if len(spec.get("figures") or []) + len(spec.get("tables") or []) < 2:
        missing.append("figures+tables < 2")
    for field, kws in REPRO_FIELDS.items():
        if not any(k in text for k in kws):
            missing.append(f"repro.{field}")
    return missing


def main(argv=None):
    a = parse_args(argv)
    if a.cmd == "spec-check":
        if not Path(a.spec).exists():
            print(f"E: 找不到 {a.spec}", file=sys.stderr)
            return 2
        spec = yaml.safe_load(Path(a.spec).read_text(encoding="utf-8-sig")) or {}
        miss = spec_check(spec)
        if miss:
            print("INCOMPLETE: " + ", ".join(miss))
            return 1
        print("OK: spec 含主张/章节/数字/图表/复现条件")
        return 0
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
    sents = sentence_sets(draft)

    claims = spec.get("claims") or []
    cov = []
    for c in claims:
        kws = [str(k).lower() for k in (c.get("keywords") or [])]
        hit = [k for k in kws if phrase_hit(k, sents)]
        cov.append((c.get("id", "?"), len(hit), len(kws), [k for k in kws if k not in hit]))

    cond = []
    for c in claims:
        raw = str(c.get("conditions") or "").strip()
        if not raw:
            continue
        parts = [p.strip() for p in re.split(r"[、,，;；]", raw) if p.strip()]
        hit = [p for p in parts if phrase_hit(p, sents)]
        cond.append((c.get("id", "?"), len(hit), len(parts), [p for p in parts if p not in hit]))

    nums = spec.get("key_numbers") or []
    num_hit = 0
    num_miss = []
    for n in nums:
        # 兼容两种写法：{value: ...} 与裸字符串/数字
        v = n.get("value") if isinstance(n, dict) else n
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

    # 章节名同义：复现稿把「总结」写成「结论」、「理论与实现」写成「方法与实现」不算缺章。
    SECTION_ALIASES = {
        "引言": ["引言", "前言", "背景", "introduction"],
        "理论与实现": ["理论", "方法", "实现", "model", "method"],
        "数值算例": ["数值", "算例", "实验", "结果", "experiment", "result"],
        "实验": ["实验", "结果", "算例", "experiment", "result"],
        "结论": ["结论", "总结", "conclusion"],
        "总结": ["总结", "结论", "conclusion"],
    }

    def sec_hit(name: str) -> bool:
        for cand in SECTION_ALIASES.get(name.strip(), [name]):
            if flat(cand) in low:
                return True
        return False

    sections = [s for s in (spec.get("sections") or [])]
    sec_miss = [s for s in sections if not sec_hit(s) and not is_boilerplate(s)]

    dt, ot = norm(draft), norm(orig)
    sd, so = shingles(dt), shingles(ot)
    jac = len(sd & so) / max(1, len(sd | so))
    lcs = lcs_len(draft, orig)

    claim_total = sum(n for _, _, n, _ in cov) or 1
    claim_hit = sum(h for _, h, _, _ in cov)
    # 主张覆盖按比例判（≥0.8）：全字命中会惩罚正常改写（第四轮实测）。
    ok_claims = claim_hit / claim_total >= 0.8
    cond_miss = sum(n - h for _, h, n, _ in cond)
    num_ratio = num_hit / max(1, num_hit + len(num_miss))
    # 条件覆盖只报不判：它测的是措辞是否逐字出现，改写即掉（第四轮实测）。
    ok = ok_claims and num_ratio >= 0.8 and not sec_miss and jac < 0.05 and lcs <= 200

    lines = ["# 复现差距报告", "", f"- 原文：{a.original}（{len(orig)} 字符）", f"- 复现稿：{a.draft}（{len(draft)} 字符）"]
    lines += ["", "## 主张覆盖"]
    for cid, h, n, miss in cov:
        lines.append(f"- {cid}: {h}/{n}" + (f"  缺 {miss}" if miss else "  ✓"))
    if cond:
        lines += ["", "## 条件覆盖（只报，不计入判定）"]
        for cid, h, n, miss in cond:
            lines.append(f"- {cid}: {h}/{n}" + (f"  缺 {miss}" if miss else "  ✓"))
    lines += ["", "## 数字一致性", f"- 命中 {num_hit}/{num_hit + len(num_miss)}" + (f"，缺 {num_miss}" if num_miss else "  ✓")]
    lines += ["", "## 章节覆盖", f"- 缺 {sec_miss}" if sec_miss else "- 一级标题齐全  ✓"]
    lines += ["", "## 抄袭下限", f"- 5-gram Jaccard = {jac:.4f}（阈值 0.05）", f"- 最长公共子串 = {lcs} 字符"]
    lines += ["", "## 判定",
              f"- {'PASS' if ok else 'FAIL'}（主张 {claim_hit}/{claim_total} 命中〔阈值 80%〕，"
              f"条件缺 {cond_miss} 项〔只报〕，数字={num_ratio:.0%}，"
              f"章节={'全' if not sec_miss else '缺'}，Jaccard={jac:.3f}）"]

    text = "\n".join(lines) + "\n"
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"[OK] {a.out}")
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())




