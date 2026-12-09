# -*- coding: utf-8 -*-
"""repro_init.py — 生成最小可复现包（repro/），W4。

用法:
  python pom/scripts/repro_init.py --dir <项目目录>            # 生成 repro/
  python pom/scripts/repro_init.py --dir <项目目录> --force     # 覆盖既有文件

生成物:
  repro/README.md      跑什么、怎么跑、数据从哪来
  repro/env.txt        python 版本、平台、pip freeze（有则记）
  repro/run.sh         入口（bash，含 seed 与日志落盘）
  repro/run.ps1        Windows 入口（等价）
  repro/seeds.py       固定随机源的最小样例
  repro/manifest.json  文件清单 + sha256（生成时快照）
退出码: 0 生成成功；2 目录不存在或已存在且未 --force。
"""
import argparse
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

README = """# repro — 最小可复现包

## 跑什么
1. `repro/env.txt` 记录环境（Python 版本、平台、依赖）。
2. `bash repro/run.sh`（Windows: `powershell -File repro/run.ps1`）从原始数据重跑到图与表。
3. 产物写在 `repro/out/`，日志写 `repro/logs/`。

## 必须写清
- 原始数据来自哪、怎么拿到、有没有被改动（数据卡）；
- 每一步的随机种子（见 `repro/seeds.py`）；
- 跑完的产物与 `paper.yaml` 里数字的对应关系（改数字要同时改 `results`）。

## 已知边界
本文件是脚手架，不替你补实验设置；`simcheck` 查的是 `paper.yaml` 里的仿真元数据，
`repro/` 查的是「别人能不能重跑」。
"""

SEEDS = '''# -*- coding: utf-8 -*-
"""随机源固定样例：所有实验从这里取种子，别在脚本里散写。"""
import os
import random

SEED = int(os.environ.get("REPRO_SEED", "20260101"))


def seed_everything():
    random.seed(SEED)
    os.environ["PYTHONHASHSEED"] = str(SEED)
    try:
        import numpy as np

        np.random.seed(SEED)
    except ImportError:
        pass


if __name__ == "__main__":
    seed_everything()
    print(f"seed={SEED}")
'''

RUN_SH = """#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p repro/out repro/logs
export REPRO_SEED="${REPRO_SEED:-20260101}"
python repro/seeds.py
python - <<'PY'
print("TODO: 在这里串起你的数据→图→表流程；每步写日志到 repro/logs/")
PY
echo "done: repro/out/"
"""

RUN_PS1 = """$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force -Path repro/out, repro/logs | Out-Null
if (-not $env:REPRO_SEED) { $env:REPRO_SEED = "20260101" }
python repro/seeds.py
python -c "print('TODO: 在这里串起你的数据→图→表流程；每步写日志到 repro/logs/')"
Write-Host "done: repro/out/"
"""


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="项目目录（内含 paper.yaml）")
    ap.add_argument("--force", action="store_true", help="覆盖已存在的 repro/ 文件")
    a = ap.parse_args()

    root = Path(a.dir)
    if not root.is_dir():
        print(f"E: 目录不存在: {root}", file=sys.stderr)
        return 2
    out = root / "repro"
    if out.exists() and not a.force:
        print(f"E: 已存在 {out}（要覆盖加 --force）", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    (out / "out").mkdir(exist_ok=True)
    (out / "logs").mkdir(exist_ok=True)

    try:
        freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=60).stdout
    except Exception:  # noqa: BLE001
        freeze = ""
    env = [f"python={platform.python_version()}", f"platform={platform.platform()}", "", "## pip freeze", freeze]
    (out / "env.txt").write_text("\n".join(env), encoding="utf-8", newline="\n")
    (out / "README.md").write_text(README, encoding="utf-8", newline="\n")
    (out / "seeds.py").write_text(SEEDS, encoding="utf-8", newline="\n")
    (out / "run.sh").write_text(RUN_SH, encoding="utf-8", newline="\n")
    (out / "run.ps1").write_text(RUN_PS1, encoding="utf-8", newline="\n")

    manifest = {
        "generated_by": "pom/scripts/repro_init.py",
        "files": {str(p.relative_to(out)): sha256(p) for p in sorted(out.rglob("*")) if p.is_file()},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                      encoding="utf-8", newline="\n")
    print(f"OK: {out}")
    for p in sorted(out.iterdir()):
        print(f"  {p.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
