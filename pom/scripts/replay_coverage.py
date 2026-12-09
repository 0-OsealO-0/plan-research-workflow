#!/usr/bin/env python3
"""replay_coverage.py — 提取覆盖面检查：原文里的数据数字，有多少进了 spec.yaml。

机器判据 replay.py 只能证明「spec 装下的东西写进去了」；本脚本量的是**另一半**：
原文的数据数字被 spec 收了多少。三轮盲测里评审拒稿的理由有一半落在这里。

用法：
  python pom/scripts/replay_coverage.py --spec spec.yaml --original original.txt [--min 0.6] [--show 10]

退出码：0 覆盖率达标；1 未达标；2 环境错误。

数字抽取规则（宁可漏抽，不把年份/章节号/引文号当数据）：
- 跳过标题行（以数字+点开头的章号行）
- 跳过紧跟 Fig./Table/Eq./Section/§/Ref. 的数字，跳过 [12] 这类引文号
- 保留：带小数点、带单位（%/°C/K/Å/nm/mm/fs/ps/ns/THz/W·m⁻¹·K⁻¹ 等）、带千分位逗号、≥4 位的数
"""
import argparse
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("需要 PyYAML：pip install pyyaml")

NUM = re.compile(r"\d[\d,]*\.?\d*")
UNIT = re.compile(
    r"^\s*(%|°C|°|K\b|Å|nm|mm|μm|cm|m\b|fs|ps|ns|μs|s\b|THz|GHz|MHz|Hz|"
    r"W/|W\b|GPa|MPa|Pa|kJ|J\b|kV|V\b|mg|g\b|kg|L\b|mL|mol|rpm|dB|atoms?)\b")
REF_CTX = re.compile(r"(fig\.?|figures?|table|eq\.?|equation|section|ref\.?|§)\s*$", re.I)
BAD_LEAD = re.compile(r"[\[(]\s*$")


def is_heading(line):
    return bool(re.match(r"^\s*\d+(\.\d+)*[.)]?\s+\S", line)) and len(line.strip()) < 90


def is_table_row(line):
    # 表行：一行里 >=4 个数字，多半是表格/清单，整行不计入（宁可低估覆盖率）
    return len(re.findall(r"\d+(?:\.\d+)?", line)) >= 4


def number_ok(tok, before, after):
    t = tok.rstrip(",.")
    if not t or t in {".", ","}:
        return None
    has_comma = "," in t
    val = t.replace(",", "")
    try:
        f = float(val)
    except ValueError:
        return None
    if REF_CTX.search(before) or BAD_LEAD.search(before):
        return None
    # DOI / 版本号：10.3390、10.1016 这类标识不是数据
    if re.search(r"10\.\d{4,5}/?$", before):
        return None
    if UNIT.match(after):
        return (val, after.strip()[:12], True)
    if "." in val:
        return (val, "", True)
    if has_comma and len(val) >= 4:
        return (val, "", True)
    if 1990 <= f <= 2030 and "." not in val:
        return None
    return None


def extract(text):
    found = []
    for line in text.splitlines():
        if is_heading(line) or is_table_row(line):
            continue
        for m in NUM.finditer(line):
            before = line[max(0, m.start() - 12):m.start()]
            after = line[m.end():m.end() + 14]
            r = number_ok(m.group(0), before, after)
            if r:
                found.append(r)
    return found


def norm(s):
    s = str(s).replace(",", "").strip()
    try:
        f = float(s)
    except ValueError:
        return s
    return f"{f:.4f}".rstrip("0").rstrip(".")


def spec_values(spec):
    vals = []
    for kn in spec.get("key_numbers") or []:
        raw = str(kn.get("value", ""))
        for part in re.split(r"[,、/]| and ", raw):
            part = part.strip()
            if re.match(r"^[\d.]+$", part):
                vals.append(norm(part))
    return vals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--original", required=True)
    ap.add_argument("--min", type=float, default=0.6, help="覆盖率下限，默认 0.6")
    ap.add_argument("--show", type=int, default=10, help="列出前 N 个未收录数字")
    a = ap.parse_args()

    spec = yaml.safe_load(Path(a.spec).read_text(encoding="utf-8"))
    text = Path(a.original).read_text(encoding="utf-8-sig", errors="replace")
    orig = extract(text)
    orig_norm = []
    for v, u, _ in orig:
        n = norm(v)
        if n not in orig_norm:
            orig_norm.append(n)
    if len(orig_norm) < 10:
        print(f"[SKIP] 原文只抽到 {len(orig_norm)} 个数据数字，样本太少，不做覆盖率判定")
        return 2

    spec_set = set(spec_values(spec))
    hit = [n for n in orig_norm if n in spec_set]
    cov = len(hit) / len(orig_norm)
    miss = [n for n in orig_norm if n not in spec_set]

    print("## 数字覆盖")
    print(f"- 原文数据数字 {len(orig_norm)} 个；spec 收录 {len(hit)} 个；覆盖率 {cov:.0%}（下限 {a.min:.0%}）")
    if miss and a.show:
        print(f"- 未收录示例（{min(a.show, len(miss))}/{len(miss)}）：{', '.join(miss[:a.show])}")
    print("- 说明：覆盖率低不等于稿子错，但意味着「原文数据没进规格」，复现稿必然缺这些数")

    if cov < a.min:
        print(f"[LOW] 覆盖率 {cov:.0%} < {a.min:.0%}")
        return 1
    print("[OK] 覆盖率达标")
    return 0


if __name__ == "__main__":
    sys.exit(main())
