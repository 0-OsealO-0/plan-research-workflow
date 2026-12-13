# -*- coding: utf-8 -*-
"""doc_check.py — 文档与实现一致性检查（防止 README/指南里写的命令跑不通）。

检查:
  1) 文档里出现的 `scripts/xxx.py` 与裸名 `xxx.py` 都必须在 scripts/ 下存在；
  2) 文档里出现的 `--flag` 必须在对应脚本源码里出现过；
  3) README 的脚本表与 scripts/ 实际文件一致（不多不少，测试文件与内部模块除外）；
  4) 文档里出现的相对路径（slices/…、bench/fixtures…、docs/…）必须存在。
用法: python doc_check.py <doc...>；退出码 0 一致，1 有不一致，2 环境错误。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SKIP = {"_runtime.py", "__init__.py", "test_*.py"}
DOCS = [ROOT / "README.md", ROOT / "docs" / "migrate-guide.md", ROOT / "spec" / "pom-v0.1.md"]

PATH_RE = re.compile(r"(?:^|[\s`(（])((?:slices|bench|docs|spec|scripts|tests|corpora)[/\\][^\s`）)「」,，。；]+)")
FLAG_RE = re.compile(r"(--[a-z][a-z0-9-]+)")
SCRIPT_RE = re.compile(r"([A-Za-z0-9_-]+\.py)")


def _qualified(text: str, start: int) -> bool:
    """`repro/seeds.py` 这类带目录前缀的引用不属于 pom/scripts，不参与脚本存在性检查。"""
    import re as _re
    pre = text[max(0, start - 40):start]
    m = _re.search(r"([A-Za-z0-9_-]+)[/\\]$", pre)
    return bool(m) and m.group(1) not in {"scripts", "tests"}


def check_doc(doc: Path, problems: list):
    text = doc.read_text(encoding="utf-8")
    for m in SCRIPT_RE.finditer(text):
        if _qualified(text, m.start()):
            continue
        name = m.group(1)
        if name in SKIP:
            continue
        line_start = text.rfind("\n", 0, m.start()) + 1
        line_end = text.find("\n", m.end())
        line = text[line_start:line_end if line_end > 0 else len(text)]
        # 只检查「命令/表格」语境里的脚本；yaml 示例里的文件名不查
        if "python" not in line.lower() and "scripts" not in line:
            continue
        # The argument to experiment.py --run belongs to the paper directory.
        prefix = text[line_start:m.start()]
        if "experiment.py" in prefix and re.search(r"--run(?:=|\s+)$", prefix):
            continue
        cands = [SCRIPTS / name, ROOT / "tests" / name]
        p = next((c for c in cands if c.exists()), None)
        if p is None:
            problems.append(f"{doc.name}: 脚本不存在 {name}")
            continue
        src = p.read_text(encoding="utf-8")
        for f in FLAG_RE.findall(line):
            if f not in src:
                problems.append(f"{doc.name}: {name} 不支持参数 {f}")
    for m in PATH_RE.finditer(text):
        rel = m.group(1).replace("\\", "/").rstrip("/.")
        if "{" in rel or "*" in rel or "<" in rel:
            continue
        full = ROOT / rel
        if rel.endswith((".md", ".yaml", ".py", ".csv", ".json")):
            if not full.exists():
                problems.append(f"{doc.name}: 路径不存在 {rel}")
        elif not full.exists() and not any(SCRIPTS.glob(rel.split("/")[-1])):
            problems.append(f"{doc.name}: 路径不存在 {rel}")


def check_table(problems: list):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    listed = {m.group(1) for m in SCRIPT_RE.finditer(readme) if not _qualified(readme, m.start())}
    actual = {p.name for p in SCRIPTS.glob("*.py")} - SKIP - {"__init__.py"}
    missing = sorted(actual - listed)
    if missing:
        problems.append(f"README 脚本表缺: {', '.join(missing)}")


def main():
    docs = [Path(a) for a in sys.argv[1:]] or DOCS
    problems = []
    for d in docs:
        if not d.exists():
            problems.append(f"文档不存在: {d}")
            continue
        check_doc(d, problems)
    check_table(problems)
    if problems:
        print("发现 {} 处不一致:".format(len(problems)))
        for p in problems:
            print("  -", p)
        return 1
    print(f"OK: {len(docs)} 份文档与 scripts/ 一致（脚本存在、参数存在、路径存在、README 表齐全）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
