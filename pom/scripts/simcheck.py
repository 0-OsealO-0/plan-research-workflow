# -*- coding: utf-8 -*-
"""simcheck.py — 仿真/建模的可复现性检查（W5，只报不拦）。

paper.yaml 的 simulation[] 每项要求：
  solver.name/version, model.file, mesh.independence, bc 非空,
  convergence.criterion + achieved, params_source 非空, repro.script
缺失记为 unknown/report；永远不阻断导出（设计论文常无仿真）。
退出码: 0 正常，2 输入错误。
"""
import argparse
import re
import json
import sys
from pathlib import Path

import yaml

REQUIRED = [
    ("solver.name", lambda s: (s.get("solver") or {}).get("name")),
    ("solver.version", lambda s: (s.get("solver") or {}).get("version")),
    ("model.file", lambda s: (s.get("model") or {}).get("file")),
    ("mesh.independence", lambda s: (s.get("mesh") or {}).get("independence")),
    ("bc", lambda s: s.get("bc")),
    ("convergence.criterion", lambda s: (s.get("convergence") or {}).get("criterion")),
    ("convergence.achieved", lambda s: (s.get("convergence") or {}).get("achieved")),
    ("params_source", lambda s: s.get("params_source")),
    ("repro.script", lambda s: (s.get("repro") or {}).get("script")),
]

# 常见求解器在论文里额外应交代的字段（模板提示，不参与阻断）
TEMPLATES = {
    "comsol": ["研究类型（稳态/瞬态）", "物理场接口与耦合", "网格单元数与无关性网格序列", "求解器与容差"],
    "ansys": ["单元类型与网格尺寸", "接触/约束定义", "非线性收敛准则", "求解器类型（稀疏/迭代）"],
    "abaqus": ["分析步（Step）类型与增量", "单元族（C3D8R 等）", "质量缩放/稳定化是否使用", "收敛容差"],
    "matlab": ["求解器（ode45/ode15s）与容差", "步长/事件函数", "初始条件与参数来源"],
    "simulink": ["解算器与固定步长", "子系统版本/模型哈希", "初始化脚本"],
    "openfoam": ["求解器与离散格式", "网格 y+ 与无关性", "残差收敛判据", "湍流模型"],
    "python": ["库版本（numpy/scipy）", "随机种子", "环境锁文件"],
}


def template_for(s):
    blob = " ".join(str((s.get(k) or {}).get("name", "")).lower() if isinstance(s.get(k), dict) else str(s.get(k) or "")
                    for k in ("solver", "software", "tool")).lower()
    for key, fields in TEMPLATES.items():
        if key in blob:
            return key, fields
    return None, []


def check(doc):
    reports = []
    sims = doc.get("simulation") or []
    if not sims:
        return [("report", "S0", "-", "无 simulation 块（设计/理论论文可忽略；实验论文应补）")]
    for s in sims:
        if isinstance(s, str):          # 兼容 solver 只写名字的简写：- COMSOL
            s = {"id": s, "solver": {"name": s}}
        if isinstance(s.get("solver"), str):   # 兼容 solver: COMSOL
            s = dict(s, solver={"name": s["solver"]})
        sid = s.get("id", "S?")
        missing = [name for name, get in REQUIRED if not get(s)]
        if missing:
            reports.append(("report", "S1", sid, f"缺 {len(missing)} 项: {missing}"))
        vendor, fields = template_for(s)
        if vendor and fields:
            reports.append(("report", "S3", sid, f"{vendor} 模板建议补充: {'、'.join(fields)}"))
        if (s.get("convergence") or {}).get("achieved") is False:
            reports.append(("report", "S2", sid, "未收敛却仍在稿中"))
        # S4 参数来源要可核验：空写/自由文本都只算「疑似」
        src = str(s.get("params_source") or "")
        if src and not any(ch.isdigit() for ch in src) and not re.search(r"[\[（(见表图]", src):
            reports.append(("report", "S4", sid, "params_source 未指向可核验来源（缺数值/表图/文献号）"))
        # S5 收敛证据：只写"已收敛"不给残差，审稿人会追问
        achieved = (s.get("convergence") or {}).get("achieved")
        if isinstance(achieved, str) and not re.search(r"\d", achieved):
            reports.append(("report", "S5", sid, "收敛证据建议给残差/误差数值，不只给文字"))
    return reports


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pom")
    ap.add_argument("--json")
    a = ap.parse_args()
    try:
        doc = yaml.safe_load(open(a.pom, "r", encoding="utf-8-sig"))
        reports = check(doc)
    except Exception as e:  # noqa: BLE001
        print(f"E: {e}", file=sys.stderr)
        return 2
    for sev, rule, sid, msg in reports:
        print(f"[{sev.upper()}] {rule} {sid}: {msg}")
    print(f"--- {len(reports)} report")
    if a.json:
        Path(a.json).write_text(json.dumps({"reports": reports}, ensure_ascii=False, indent=2),
                                encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
