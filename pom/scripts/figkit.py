#!/usr/bin/env python3
"""figkit —— 用统一样式画图，并顺手留下可追溯的 provenance。

用法：
  figkit style [--copy DIR]                    # 打印/复制默认 mplstyle
  figkit run --script figures/make_x.py [--data data/a.csv] [--out-dir figures]
  figkit check --paper paper.yaml [--base .]   # 检查每张脚本图是否有 provenance

`run` 会：
  1. 先检查 matplotlib 是否可用，缺了就给出安装提示并退出 2（不静默降级）；
  2. 以 Agg 后端、套 figkit 样式执行你的画图脚本；
  3. 比对执行前后新增/变化的 png/svg/pdf，给每个产物写
     `<文件名>.provenance.json`（脚本、脚本 sha256、样式 sha256、matplotlib 版本、数据文件 sha256）。

这样 `figcheck` 的「图能追到脚本 + 数据」就不用手填了。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STYLE = HERE.parent / "templates" / "figures" / "matplotlib.mplstyle"
IMG_SUFFIX = {".png", ".svg", ".pdf", ".eps", ".tif", ".tiff"}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _snapshot(root: Path) -> dict:
    out = {}
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in IMG_SUFFIX:
            out[p] = p.stat().st_mtime_ns
    return out


def cmd_style(a) -> int:
    if not STYLE.exists():
        print(f"样式文件缺失：{STYLE}", file=sys.stderr)
        return 2
    if a.copy:
        dst = Path(a.copy)
        dst.mkdir(parents=True, exist_ok=True)
        target = dst / STYLE.name
        target.write_text(STYLE.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"[figkit] 已复制样式到 {target}")
    print(STYLE)
    return 0


def cmd_run(a) -> int:
    import importlib.util
    if importlib.util.find_spec("matplotlib") is None:
        print("[figkit] 当前 Python 没有 matplotlib，画图这一步做不了。", file=sys.stderr)
        print("         装法：python -m pip install matplotlib", file=sys.stderr)
        print("         不想装也没关系：把图交给 Origin/COMSOL 等工具画，"
              "再在 paper.yaml 里把该图 origin 标成 manual 或 generated。", file=sys.stderr)
        return 2
    script = Path(a.script).resolve()
    if not script.exists():
        print(f"[figkit] 脚本不存在：{script}", file=sys.stderr)
        return 2
    import matplotlib
    out_dir = Path(a.out_dir).resolve() if a.out_dir else script.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    before = _snapshot(script.parent)
    code = (
        "import runpy, sys, matplotlib\n"
        "matplotlib.use('Agg')\n"
        "import matplotlib.pyplot as plt\n"
        f"plt.style.use(r'{STYLE}')\n"
        "sys.argv = [r'" + str(script) + "']\n"
        "runpy.run_path(sys.argv[0], run_name='__main__')\n"
    )
    env = {**os.environ, "MPLBACKEND": "Agg", "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, "-c", code], cwd=str(script.parent),
                       env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.stdout.strip():
        print(r.stdout.strip())
    if r.returncode != 0:
        print(r.stderr.strip()[-2000:], file=sys.stderr)
        print(f"[figkit] 脚本执行失败（exit {r.returncode}）", file=sys.stderr)
        return r.returncode or 1
    after = _snapshot(script.parent)
    changed = [p for p, m in after.items() if before.get(p) != m]
    data = []
    for d in a.data or []:
        dp = (script.parent / d).resolve()
        if dp.exists():
            data.append({"path": str(d), "sha256": sha256(dp)})
        else:
            print(f"[figkit] 数据文件不存在，忽略：{dp}", file=sys.stderr)
    made = []
    for p in changed:
        prov = {
            "script": str(script.relative_to(Path.cwd())) if script.is_relative_to(Path.cwd()) else str(script),
            "script_sha256": sha256(script),
            "style": str(STYLE),
            "style_sha256": sha256(STYLE) if STYLE.exists() else "",
            "matplotlib": matplotlib.__version__,
            "data": data,
            "file": p.name,
            "file_sha256": sha256(p),
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        side = p.with_suffix(p.suffix + ".provenance.json")
        side.write_text(json.dumps(prov, ensure_ascii=False, indent=1), encoding="utf-8")
        made.append(p.name)
    if not made:
        print("[figkit] 没有检测到新图：脚本可能没写文件，或输出到了别的目录。", file=sys.stderr)
        return 1
    print(f"[figkit] 生成 {len(made)} 个产物：" + ", ".join(sorted(made)))
    print(f"[figkit] provenance 已写入同目录（{made[0]}.provenance.json 等）")
    return 0


def cmd_check(a) -> int:
    import yaml
    paper = yaml.safe_load(Path(a.paper).read_text(encoding="utf-8-sig")) or {}
    base = Path(a.base).resolve()
    missing, ok = [], 0
    for f in paper.get("figures") or []:
        fid = f.get("id") or f.get("file")
        file_ = f.get("file")
        if not file_:
            continue
        fp = base / file_
        prov = fp.with_suffix(fp.suffix + ".provenance.json")
        if prov.exists():
            ok += 1
        elif (f.get("origin") or "script") == "generated":
            if not f.get("ai_note"):
                missing.append((fid, "AI 生成图缺 ai_note"))
        else:
            missing.append((fid, "缺 provenance（跑 figkit run，或手动写 generator.script）"))
    for fid, msg in missing:
        print(f"[figkit] {fid}: {msg}")
    print(f"[figkit] 可追溯 {ok} / 待处理 {len(missing)}")
    return 0 if not missing else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("style")
    s.add_argument("--copy")
    s.set_defaults(fn=cmd_style)
    r = sub.add_parser("run")
    r.add_argument("--script", required=True)
    r.add_argument("--data", action="append")
    r.add_argument("--out-dir")
    r.set_defaults(fn=cmd_run)
    c = sub.add_parser("check")
    c.add_argument("--paper", required=True)
    c.add_argument("--base", default=".")
    c.set_defaults(fn=cmd_check)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
