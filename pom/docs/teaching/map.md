# 一页地图：从空白到能交

```
① 起步        ② 立骨架            ③ 门禁             ④ 图与仿真
help.py   →   pom.py migrate   →  gate.py      →    figcheck.py / simcheck.py
              （或手写 paper.yaml）（I1–I4 阻断）    （只报不拦）
                                                         │
⑦ 交付        ⑥ 渲染              ⑤ 语言与合规            │
pipeline.py ←  render_docx.py  ←  tone-report.py  ←──────┘
              export_tex.py      compliance.py
```

## 七步与命令

| 步 | 做什么 | 命令 | 产物 | 通过标准 |
|---|---|---|---|---|
| ① 起步 | 看缺什么、下一步跑什么 | `python pom/scripts/help.py --dir 稿dir` | 首屏三问 + 缺失清单 | 能说出"下一步跑哪条" |
| ② 立骨架 | 账本/citations 转 `paper.yaml` | `pom.py migrate --ledger 账本.md --citations citations.csv --draft 稿.md --out paper.yaml` | paper.yaml | `pom.py schema` 通过 |
| ③ 门禁 | 拦结构硬伤 | `gate.py paper.yaml --draft 稿.md` | 退出码 0/1 | 0 block；report 逐条看完 |
| ④ 图与仿真 | 图规范、仿真六项 | `figcheck.py paper.yaml --base 图dir`；`simcheck.py paper.yaml` | 报告 | 图 0 block；仿真 report 项确认 |
| ⑤ 语言与合规 | 信息密度、句式、投稿合规 | `tone-report.py 稿.md`；`compliance.py paper.yaml` | 报告 | 报告项逐条确认（不阻断） |
| ⑥ 渲染 | 出 Word / LaTeX | `render_docx.py --draft 稿.md --template 模板目录`；`export_tex.py --template ieee\|elsevier\|zh` | .docx / .tex + refs.bib | `template_check.py` 通过 |
| ⑦ 交付 | 一键全跑 + 复现包 | `pipeline.py paper.yaml --draft 稿.md --out 输出dir`；`repro_init.py --dir 稿dir` | receipt/report/html、`repro/` | receipt 生成；gate 0 block |

## 三个"别做"

- 别手改 `citations.csv` 的 `verified_by`：那是人工签核栏。
- 别用 `tone-report` 的分数当 AI 味判据：三轮实测它只做提示。
- 别把 `gate` 的 exit 1 当崩溃：1 = 有硬伤，2 才是环境错误。

## 卡住了

按 `scenarios.md` 找对应那张卡；还不行就跑 `doctor.py` 和 `help.py --dir`，把输出贴出来。
