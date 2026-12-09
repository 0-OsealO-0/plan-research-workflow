#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""start.py — 起步桥：把学生「手头有什么」变成第一个可跑产物。

当前真正实现两档（最多学生卡在这两处）：
    --stage draft   有初稿：正文 → paper.yaml 骨架 + 起步卡
    --stage data    有数据：数据文件 → data-card.md + paper.yaml 骨架 + 起步卡

其余阶段（none/idea/submit）只打印引导卡，不编造产物。

用法：
    python start.py --stage draft --dir <稿件目录> [--draft 正文.md] [--title 题名]
    python start.py --stage data  --dir <项目目录> [--data data.csv]
    python start.py --stage none | idea | submit --dir <目录>

退出码：0 成功；2 输入错误（目录/文件不存在、识别不到正文）。
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import date
from pathlib import Path

import yaml

TEXT_EXT = {".md", ".markdown", ".txt"}
DATA_EXT = {".csv", ".tsv"}


def slugify(s: str) -> str:
    s = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", s.strip()).strip("-")
    return s[:40] or "paper"


def find_draft(d: Path) -> Path | None:
    cands = [p for p in d.rglob("*") if p.suffix.lower() in TEXT_EXT and p.is_file()]
    if not cands:
        return None
    # 优先名字里带 draft/正文/论文 的，其次最大文件
    ranked = sorted(cands, key=lambda p: (not re.search(r"draft|正文|论文|thesis", p.name, re.I), -p.stat().st_size))
    return ranked[0]


def skeleton(title: str, pid: str, ptype: str = "design") -> dict:
    return {
        "version": 0.1,
        "paper": {"id": pid, "title": title, "type": ptype, "venue": None, "language": "zh", "deadline": None},
        "meta": {"updated": date.today().isoformat(), "updated_by": "start.py"},
        "claims": [],
        "contributions": [],
        "results": [],
        "figures": [],
        "citations": [],
        "simulation": None,
    }


def draft_stats(text: str) -> dict:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    heads = re.findall(r"(?m)^#{1,3}\s+(.+)$", text) or re.findall(r"(?m)^第[一二三四五六七八九十]+章.*$", text)
    nums = re.findall(r"(?<![\w.])\d+(?:\.\d+)?", text)
    refs = re.findall(r"(?m)^\s*\[(\d{1,3})\]\s*\S", text)
    return {"cjk": cjk, "heads": heads[:12], "n_numbers": len(nums), "n_refs": len(set(refs))}


def write_start_card(d: Path, lines: list[str]) -> Path:
    p = d / "起步.md"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def do_draft(d: Path, draft: Path, title: str | None) -> int:
    text = draft.read_text(encoding="utf-8-sig", errors="replace")
    st = draft_stats(text)
    pid = slugify(title or d.name)
    out = skeleton(title or d.name, pid, "design")
    (d / "paper.yaml").write_text(yaml.safe_dump(out, allow_unicode=True, sort_keys=False), encoding="utf-8")
    card = [
        "# 起步卡（有初稿）",
        "",
        f"- 正文：`{draft.name}`，汉字 {st['cjk']}，抽取到数字 {st['n_numbers']} 处，参考文献 {st['n_refs']} 条",
        f"- 已生成：`paper.yaml`（骨架，claims/contributions 仍为空）",
        "",
        "## 下一步（按顺序）",
        "1. 写 `主张账本.md`：每条主张一行（id/text/support/证据/能否被推翻），参照 `references/` 里的模板。",
        "2. `python pom/scripts/pom.py migrate --ledger 主张账本.md --citations citations.csv --draft 正文.md --out paper.yaml`",
        "3. `python pom/scripts/gate.py paper.yaml --draft 正文.md` —— 先看 0 block，再看 report。",
        "",
        "## 现在就能看到的",
        f"- 章节标题：{', '.join(st['heads']) if st['heads'] else '（没识别到标题，正文可能不是 Markdown）'}",
        "- 正文里的每个数字都要能回到 `results`；`numbers2results.py --scan-numbers` 会先帮你列出来。",
    ]
    p = write_start_card(d, card)
    print(f"[OK] {d / 'paper.yaml'}（骨架）")
    print(f"[OK] {p}")
    print(f"     正文 {st['cjk']} 字 / 数字 {st['n_numbers']} / 参考文献 {st['n_refs']}")
    print("下一步：写 主张账本.md → pom.py migrate → gate.py")
    return 0


def profile_csv(p: Path) -> dict:
    with p.open(encoding="utf-8-sig", errors="replace", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.reader(f, dialect))
    if not rows:
        return {"file": p.name, "cols": [], "n_rows": 0, "missing": {}, "numeric": {}}
    head, body = rows[0], rows[1:]
    missing, numeric = {}, {}
    for i, col in enumerate(head):
        vals = [r[i].strip() for r in body if i < len(r)]
        miss = sum(1 for v in vals if v == "" or v.lower() in {"na", "nan", "null", "-"})
        missing[col] = miss
        nums = []
        for v in vals:
            try:
                nums.append(float(v))
            except ValueError:
                pass
        if nums and len(nums) >= max(3, len(vals) // 2):
            numeric[col] = {"min": min(nums), "max": max(nums), "n": len(nums)}
    return {"file": p.name, "cols": head, "n_rows": len(body), "missing": missing, "numeric": numeric}


def do_data(d: Path, data: Path | None, title: str | None) -> int:
    files = [data] if data else sorted(p for p in d.rglob("*") if p.suffix.lower() in DATA_EXT)
    if not files:
        print(f"E: {d} 下没有 csv/tsv；xlsx 请先另存为 csv", file=sys.stderr)
        return 2
    profs = [profile_csv(p) for p in files]
    pid = slugify(title or d.name)
    out = skeleton(title or d.name, pid, "experimental")
    out["results"] = []
    (d / "paper.yaml").write_text(yaml.safe_dump(out, allow_unicode=True, sort_keys=False), encoding="utf-8")

    lines = ["# data-card（数据卡）", ""]
    for pr in profs:
        lines += [f"## {pr['file']}", f"- 行 {pr['n_rows']}，列 {len(pr['cols'])}：{', '.join(pr['cols'][:12])}"]
        miss = {k: v for k, v in pr["missing"].items() if v}
        lines.append(f"- 缺失：{miss if miss else '无'}")
        if pr["numeric"]:
            lines.append("- 数值范围：" + "；".join(f"{k} ∈ [{v['min']}, {v['max']}]" for k, v in pr["numeric"].items()))
        lines.append("")
    lines += [
        "## 这批数据最多能支撑 1–2 条主张",
        "",
        "先写 claims（每条一句话、说清被什么观察推翻），再把数字写进 `results`：",
        "1. `python pom/scripts/numbers2results.py --scan-numbers --draft 正文.md` 先把正文数字列出来",
        "2. 手工把关键数字填进 `paper.yaml` 的 `results[]`（value/unit/locations）",
        "3. `python pom/scripts/gate.py paper.yaml --draft 正文.md`",
        "",
        "## 提醒",
        "- 表头就是术语表的起点：一列一个名字，别在正文里换同义词。",
        "- 缺失率高的列不要直接进结论；先看它是「没测」还是「没记」。",
    ]
    p = write_start_card(d, lines)
    print(f"[OK] {d / 'paper.yaml'}（骨架）")
    print(f"[OK] {p}")
    for pr in profs:
        print(f"     {pr['file']}: {pr['n_rows']} 行 × {len(pr['cols'])} 列")
    print("下一步：写 claims → numbers2results --scan-numbers → 填 results → gate.py")
    return 0


GUIDES = {
    "none": [
        "# 起步卡（无方向）",
        "",
        "这一档机器只给结构、不做选题判断。请先回答三行：",
        "1. 你在哪个领域？（一句话）",
        "2. 你手边能拿到什么数据/设备/人？（列 3 项）",
        "3. 你每周能投入多少小时？（数字）",
        "",
        "然后把这三行发给我，我用 `plan-research-workflow` 的选题链给你 3 个候选问题与最短验证路径；",
        "「选哪个」由你和导师定，工具不替你判。",
    ],
    "idea": [
        "# 起步卡（有想法）",
        "",
        "先做预注册，别急着写正文：在 `paper.yaml` 里先填 `claims`（3–5 条）与 `contributions`（1–2 条），",
        "每条 claim 写清 support 类型与「什么观察能推翻它」。",
        "",
        "命令：`python pom/scripts/gate.py paper.yaml` —— 此时 gate 会因缺证据而 block，这是**预期的**；",
        "它列出的是你还没做的实验/还没读的文献。",
    ],
    "submit": [
        "# 起步卡（有稿要投）",
        "",
        "1. 选出口：`python pom/scripts/template_import.py --docx 目标模板.docx --out pom/templates/<id>`",
        "2. 合规：`python pom/scripts/compliance.py 正文.md --template pom/templates/<id>`",
        "3. 出 Word：`python pom/scripts/render_docx.py --draft 正文.md --template pom/templates/<id> --title 题名 --out 论文.docx`",
    ],
}


def main() -> int:
    ap = argparse.ArgumentParser(description="起步桥：按「手头有什么」生成第一个产物")
    ap.add_argument("--stage", required=True, choices=["draft", "data", "none", "idea", "submit"])
    ap.add_argument("--dir", required=True, help="稿件或数据所在目录")
    ap.add_argument("--draft", help="正文文件（默认自动找 md/txt）")
    ap.add_argument("--data", help="数据文件（默认找目录下 csv/tsv）")
    ap.add_argument("--title", help="题名（默认用目录名）")
    a = ap.parse_args()

    d = Path(a.dir)
    if not d.is_dir():
        print(f"E: 目录不存在 {d}", file=sys.stderr)
        return 2

    if a.stage == "draft":
        draft = Path(a.draft) if a.draft else find_draft(d)
        if not draft or not draft.exists():
            print(f"E: {d} 下找不到正文（--draft 指定）", file=sys.stderr)
            return 2
        return do_draft(d, draft, a.title)
    if a.stage == "data":
        return do_data(d, Path(a.data) if a.data else None, a.title)

    p = write_start_card(d, GUIDES[a.stage])
    print(f"[OK] {p}（引导卡，未生成 paper.yaml）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
