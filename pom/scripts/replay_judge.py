#!/usr/bin/env python3
"""replay_judge.py — 复现基准的第二道评审辅助：主张-章节映射 + 空白评审清单。

用法：
  python pom/scripts/replay_judge.py --spec spec.yaml --draft draft.md [--out judge-checklist.md]

做两件事：
1. 打印每条主张的来源章节（spec 的 claims[].sections），并检查这些章节在复现稿的
   一级/二级标题里是否出现——没出现的直接列出来，这是「机器 compare 通过但信息丢了」的入口。
2. 生成空白评审清单（五项判据），交给独立评审填。

只读，不改 spec/draft。
"""
import argparse
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("需要 PyYAML：pip install pyyaml")

HEAD = re.compile(r"^(#{1,3})\s+(.+?)\s*$", re.M)

JUDGE_TEMPLATE = """# 复现基准 · 评审清单

原文：{original}
复现稿：{draft}
论文：{title}（{venue}）

只给原文与复现稿，**不要**看 spec.yaml。逐项作答，最后一行给 `判定: PASS|FAIL`。
PASS 仅当：无缺主张、无错数字、无幻觉，最多允许 1 处次要遗漏。

## 1. 主张保真
（原文每条主张 + 适用范围：数据集、轮数、硬件、条件限定）

## 2. 数字
（缺 / 错 / 多，逐条）

## 3. 覆盖
（机制、限定条件、选型依据、失败案例、future work）

## 4. 结构
（章节与论证链是否等价）

## 5. 幻觉
（稿里有、原文没有的说法）

判定: 
"""


def load_spec(p):
    return yaml.safe_load(Path(p).read_text(encoding="utf-8"))


def draft_heads(text):
    out = []
    for m in HEAD.finditer(text):
        out.append(m.group(2).strip())
    return out


def norm(s):
    s = s.strip().lower()
    s = re.sub(r"^[§#\s]+", "", s)
    s = re.sub(r"\s+", " ", s)
    return s


def section_present(token, heads):
    t = norm(token)
    if not t:
        return True
    for h in heads:
        hn = norm(h)
        if t in hn or hn.startswith(t):
            return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--draft", required=True)
    ap.add_argument("--original", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    spec = load_spec(a.spec)
    draft = Path(a.draft).read_text(encoding="utf-8-sig")
    heads = draft_heads(draft)
    paper = spec.get("paper") or {}
    claims = spec.get("claims") or []

    print("## 主张-章节映射")
    missing = 0
    no_sec = 0
    for c in claims:
        cid = c.get("id", "?")
        secs = c.get("sections") or []
        if not secs:
            no_sec += 1
            print(f"- {cid}: 未标 sections（spec 违规）")
            continue
        gone = [s for s in secs if not section_present(s, heads)]
        if gone:
            missing += 1
            print(f"- {cid}: 缺 {gone}")
        else:
            print(f"- {cid}: {secs} ✓")

    print()
    print(f"## 汇总\n- 主张 {len(claims)} 条；未标章节 {no_sec} 条；章节丢失 {missing} 条")
    if not a.out:
        return 0 if (missing == 0 and no_sec == 0) else 1

    body = JUDGE_TEMPLATE.format(
        original=a.original or "(原文路径)",
        draft=a.draft,
        title=paper.get("title", "?"),
        venue=paper.get("venue", "?"),
    )
    Path(a.out).write_text(body, encoding="utf-8")
    print(f"- 清单已写：{a.out}")
    return 0 if (missing == 0 and no_sec == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
