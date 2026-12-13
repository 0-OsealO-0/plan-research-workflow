# -*- coding: utf-8 -*-
"""help.py — 三入口。零基础第一条命令就能跑。

用法: python help.py [--dir <稿件目录>]
"""
import argparse
import sys
from pathlib import Path

if __package__:
    from .manuscript import candidates_in
else:
    from manuscript import candidates_in


MAP = """\
论文流水线 · 三入口

1) 我只有想法
   python help.py --plan            # 给你一条最小路径：选题→主张→初稿
2) 我有数据/结果
   python help.py --data <数据目录>  # 建 paper.yaml 骨架 + results 占位
3) 我有稿子
   python help.py --dir <稿件目录>   # 体检：缺什么、下一步跑哪条命令

常用命令（都在 pom/scripts/）：
  gate.py <paper.yaml> --draft <稿.md>     门禁 I1–I4，退出码 1 = 有硬伤
  pom.py view|stats|receipt <paper.yaml>   看结构 / 统计 / 出回执
  pipeline.py <paper.yaml> --draft <稿.md> 一键跑全链路（含回执与报告）
  figcheck.py <paper.yaml> --base <目录>   图规范（矢量/DPI/图注）
  figkit.py run --script figures/make_x.py 推荐作图：统一样式 + 自动 provenance
  simcheck.py <paper.yaml>                 仿真可复现（只报不拦）
  compliance.py <稿.md> --paper <paper.yaml>  投稿合规（highlights/CRediT/AI/双盲）
  tone-hint.py <稿.md>                     语言弱提示（不做门禁）

作图走哪条路：figkit（脚本）/ 手工（Origin、COMSOL）/ AI 生图（须声明），见 pom/docs/figures.md
卡住了：pom/docs/常见卡点.md（12 条：门禁/数字/引用/图/摘要/双盲/模板/WPS/编码/目录域）
"""


def detect(dir_: Path):
    drafts = candidates_in(dir_)
    pom = dir_ / "paper.yaml"
    print(f"目录: {dir_}")
    print(f"  {len(drafts)} 个候选正文；paper.yaml {'有' if pom.exists() else '无'}")
    if drafts and not pom.exists():
        print("→ 下一步：先从主张账本生成 paper.yaml（scripts/ledger2yaml.py）")
    elif pom.exists() and len(drafts) == 1:
        print(f"→ 下一步：python scripts/gate.py {pom.name} --draft {drafts[0].name}")
    elif pom.exists():
        print("→ 下一步：指定唯一正文 --draft，再跑 gate")
    else:
        print("→ 下一步：先写 200 字摘要 + 3 条主张")



ROUTE = """你投哪里？（先答这个，再决定导出路径）

  课程论文 / 课程设计报告     → export_docx.py --template <学院/课程模板>
  本科或研究生学位论文        → template_import.py 抽学校模板 → render_docx.py → template_check.py
  中文期刊（有具体学报）      → 学报 Word 模板 template_import.py --kind journal → render_docx.py
  国际期刊（IEEE/Elsevier）   → export_tex.py --template ieee|elsevier（本机无 LaTeX 时只出源码）

中文期刊稿不要用 export_tex.py：paper.type=course 已拦，其他类型不会自动拦。
"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=".")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--data")
    ap.add_argument("--route", action="store_true")
    a = ap.parse_args()
    if a.route:
        print(ROUTE)
        return 0
    if a.plan:
        print("最小路径：① 一句话问题 ② 三条可被反驳的主张 ③ 每条主张的证据位置 "
              "④ 400 字初稿 ⑤ 跑 gate，按 block 修")
        return 0
    if a.data:
        d = Path(a.data)
        if not d.is_dir():
            print(f"E: 不是目录: {d}", file=sys.stderr)
            return 2
        pom = d / "paper.yaml"
        if pom.exists():
            print(f"已存在 {pom}，不覆盖；直接跑：python scripts/gate.py {pom} --draft <稿.md>")
            return 0
        files = sorted(p.name for p in d.iterdir() if p.is_file())
        tpl = (
            "version: 0.1\n"
            "paper:\n"
            f"  id: \"{d.resolve().name}\"\n"
            "  title: \"\"\n"
            "  type: course\n"
            "  language: zh\n"
            "  venue: null\n"
            "  deadline: null\n"
            "# 数据文件: " + (", ".join(files) if files else "（空）") + "\n"
            "claims: []\n"
            "contributions: []\n"
            "results: []      # 每个数字登记成 R1/R2…，value 用纯数字\n"
            "figures: []\n"
            "simulation: []\n"
            "citations: []\n"
            "terms: {}\n"
            "risks: []\n"
        )
        pom.write_text(tpl, encoding="utf-8", newline="\n")
        print(f"已建骨架: {pom}")
        print(f"数据文件 {len(files)} 个已记入注释；下一步：")
        print(f"  python scripts/gate.py {pom}            # 先看结构是否完整")
        print(f"  python scripts/numbers2results.py <稿.md>  # 有正文后抽候选数字")
        return 0
    print(MAP)
    detect(Path(a.dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
