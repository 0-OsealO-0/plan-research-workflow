"""Run one reviewed Python experiment on copied inputs and compare metric snapshots."""
import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import yaml


def compare(before, after):
    changes = []
    for rid in sorted(before.keys() | after.keys()):
        old, new = before.get(rid), after.get(rid)
        delta = None
        if old is None:
            kind = "added"
        elif new is None:
            kind = "removed"
        elif old["unit"] != new["unit"]:
            kind = "unit"
        elif old["value"] != new["value"]:
            kind = "changed"
            delta = float(Decimal(str(new["value"])) - Decimal(str(old["value"])))
        else:
            continue
        refs = {k: sorted(set((old or {}).get(k, []) + (new or {}).get(k, [])))
                for k in ("claims", "locations")}
        changes.append(dict(id=rid, kind=kind, delta=delta, **refs))
    return changes


def validate(rows):
    if not isinstance(rows, dict) or not rows:
        raise ValueError("需要非空结果映射")
    for key, row in rows.items():
        if (not isinstance(row, dict) or type(row.get("value")) not in (int, float)
                or not Decimal(str(row["value"])).is_finite() or not isinstance(row.get("unit"), str)):
            raise ValueError(f"{key}: 需要有限数值 value 和字符串 unit")
    return rows


def paper_rows(doc):
    rows = {}
    for result in doc["results"]:
        rid = str(result["id"])
        if rid in rows:
            raise ValueError(f"重复结果 {rid}")
        rows[rid] = dict(value=result["value"], unit=result["unit"], claims=[],
                         locations=list(map(str, result.get("locations") or [])),
                         source=(result.get("source") or {}).get("file"))
    for claim in doc.get("claims") or []:
        for ref in (claim.get("evidence") or {}).get("results") or []:
            if str(ref) not in rows:
                raise ValueError(f"未知结果 {ref}")
            rows[str(ref)]["claims"].append(str(claim["id"]))
    return validate(rows)


def run(args, root):
    hashes = {}
    with tempfile.TemporaryDirectory() as folder:
        for name in [args.run, *args.input]:
            source = (root / name).resolve(strict=True)
            relative = source.relative_to(root)
            if name.is_absolute() or relative != name or not source.is_file():
                raise ValueError(f"请使用论文目录内的相对文件路径 {name}")
            target = Path(folder) / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            with target.open("rb") as stream:
                h = hashlib.sha256()
                for part in iter(lambda: stream.read(1048576), b""):
                    h.update(part)
                hashes[name.as_posix()] = h.hexdigest()
        env = dict(os.environ, PYTHONUTF8="1", REPRO_SEED=str(args.seed), PYTHONHASHSEED=str(args.seed))
        proc = subprocess.run([sys.executable, str(args.run)], cwd=folder, env=env, timeout=args.timeout,
                              capture_output=True, encoding="utf-8")
        if proc.returncode:
            raise ValueError(f"实验退出 {proc.returncode}: {proc.stderr[-800:]}")
        return validate(json.loads(proc.stdout)), hashes


def save(args):
    doc = yaml.safe_load(args.paper.read_text(encoding="utf-8-sig"))
    paper = paper_rows(doc)
    project = str(doc["paper"]["id"])
    before = paper
    if args.baseline:
        previous = json.loads(args.baseline.read_text(encoding="utf-8-sig"))
        if previous["project"] != project:
            raise ValueError("基线不属于当前论文")
        before = validate(previous["results"])
    if args.out.exists():
        raise ValueError("请指定新的输出目录，保留历史记录")
    if args.run:
        if args.run.suffix != ".py" or not args.input:
            raise ValueError("--run 需要 Python 入口及至少一个 --input")
        metrics, hashes = run(args, args.paper.resolve().parent)
    else:
        metrics = validate(json.loads(args.metrics.read_text(encoding="utf-8-sig")))
        hashes = {}
    rows = {rid: {**paper.get(rid, dict(claims=[], locations=[], source=None)),
                  "value": m["value"], "unit": m["unit"]} for rid, m in metrics.items()}
    changes = compare(before, rows)
    conflicts = compare(paper, rows)
    data = dict(project=project, timestamp=datetime.now(timezone.utc).isoformat(),
                baseline=str(args.baseline or args.paper), before=before, results=rows,
                changes=changes, paper_changes=conflicts, paper=paper,
                entry=args.run.as_posix() if args.run else None, files=hashes,
                seed=args.seed if args.run else None, python=platform.python_version(),
                platform=platform.platform(), packages=sorted(
                    f"{p.name}=={p.version}" for p in importlib.metadata.distributions()) if args.run else [])
    payload = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    template = Path(__file__).with_name("experiment.html").read_text(encoding="utf-8-sig")
    view = json.dumps({k: v for k, v in data.items() if k not in ("packages", "baseline")},
                      ensure_ascii=False)
    graph = template.replace("__DATA__", view.replace("<", "\\u003c"))
    lines = [f"# {project} · 复核清单"]
    for title, items in [("相对基线", changes), ("相对论文", conflicts)]:
        lines.extend(["", f"## {title}（{len(items)}）", ""])
        for item in items:
            lines.append(f"- [ ] {item['id']} · {item['kind']} · Δ {item['delta']} · "
                         f"主张 {', '.join(item['claims']) or '未关联'} · "
                         f"位置 {', '.join(item['locations']) or '未标注'}")
    args.out.mkdir(parents=True)
    for name, content in [("snapshot.json", payload), ("index.html", graph),
                          ("impact.md", "\n".join(lines)), ("metrics.json", json.dumps(metrics, ensure_ascii=False))]:
        (args.out / name).write_text(content, encoding="utf-8")
    print(f"相对基线 {len(changes)} 项变化，论文需复核 {len(conflicts)} 项 · {args.out}")
    return int(bool(changes or conflicts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paper", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--run", type=Path, help="仅执行已审阅的可信 Python 脚本")
    source.add_argument("--metrics", type=Path, help="只读取已有 JSON 输出")
    parser.add_argument("--input", type=Path, action="append", default=[])
    parser.add_argument("--seed", type=int, default=20260101)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.metrics and args.input:
        parser.error("--input 仅可与 --run 一起使用")
    if args.timeout <= 0 or not 0 <= args.seed < 2 ** 32:
        parser.error("超时必须为正数，种子须为无符号 32 位整数")
    try:
        return save(args)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError,
            subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
