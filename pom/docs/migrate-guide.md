# 迁移指南：把一个已有的论文目录接进 v3.1 流水线

适用对象：已经写了正文、有主张/文献分散在 md 与 csv 里的稿子（本机样例：
`D:\30139\DSH\大一上\低空经济eVTOL设计`）。整个过程只读原稿，产物落在新目录。

## 0. 先体检

```powershell
$py = 'C:\Users\30139\AppData\Local\Programs\Python\Python312\python.exe'
& $py D:\30139\DSH\plan-workspace\scripts\doctor.py "D:\...\你的论文目录"
```

- 退出 0：可以迁；退出 1：缺 `paper.yaml` 或 schema 不过，先跑下一步。
- 它同时打印「下一条该跑的命令」，不用记参数。

## 1. 转成 paper.yaml

```powershell
& $py ...\pom.py migrate `
  --ledger "主张账本.md" `
  --citations "citations.csv" `
  --draft "draft.md" `
  --out ".\slices\<项目>\paper.yaml" `
  --id my-paper --title "标题" --type design
```

- 支持的账本格式：Markdown 表格，列顺序为 `id | 主张 | 类型 | 证据 | 风险 | 处置`（≥6 列；证据列里的 `[n]` 认作引文、`§1.2` 认作章节）。本机样例是 `C1…C19` + `R1…R10` 两张表，R 表只需 4 列（`id | 问题 | 严重度 | 涉及主张`），转换器按 id 前缀分支。
- `citations.csv` **必需四列**：`id, doi_or_url, verified_by, supports`；其余列（authors/year/venue/page…）不影响转换，但建议保留以便核对。
- 会额外产出 `contrib-candidates.md`：从正文抽贡献候选，**只到候选级，必须人确认**后手写进 `paper.yaml`。

已知坑：

| 现象 | 原因 | 处理 |
|---|---|---|
| 中文乱码 | 文件是 GBK（PS 5.1 管道回写） | 转换器已按 utf-8→gbk 回退；仍乱则先另存为 UTF-8 |
| claims 比预期少 | 账本表格用了合并单元格/空行 | 拆表重跑，不要手改 YAML |
| citations 少几条 | csv 有 BOM 或列名不同 | `utf-8-sig` 读入；核对表头 |

## 2. 补齐账本里没有的两层

账本通常只有 claim 和 citation，没有 `contributions` 与 `results`：

1. `contributions`：从 `contrib-candidates.md` 挑，删掉免责声明类，每条挂 1–3 个 claim id；
2. `results`：先跑 `numbers2results.py <稿.md>` 出 `results-candidates.md`（只抽带单位的数字，纯数字/中文数字不抽），
   再从候选里挑「结论数字」登记成 `R1…`，`value` 用纯数字，`locations` 填章节号。

这两层不补齐，`gate` 会按 I3/I2 报出来——这是预期，不是 bug。

## 3. 跑完整链路

```powershell
& $py ...\pipeline.py ".\slices\<项目>\paper.yaml" --draft "原稿.md"
```

产出：`report.md`、`report.html`（单文件，可直接发人）、`receipt.json`、`runlog.md`。

判读规则：

- exit `0`：全过；`1`：有 block（先看 `report.md` 里 `## gate` 一节）；`2`：环境错。
- 「scan-numbers」报未声明数字：只报不拦，逐条决定是登记成 `results` 还是忽略。
- `figcheck` 报 F1/F2：图文件缺失或不是矢量；`F4/F5`：图注或图-主张对应缺失。
- `simcheck` 只报告：版本、网格无关性、边界条件、收敛、参数来源、复现脚本缺哪条。

## 4. 验收（迁移完成的判据）

- `pom.py schema` 退出 0；
- `pipeline.py` 至少跑到 receipt，`report.md` 里每个检查器都有 exit 码；
- 抽取数量与人工清点一致（样例：19 claims / 10 redteam / 36 citations，与账本逐条对上）；
- `待确认清单.md` 里记下「迁移时人工补了哪几类、共几条」。

## 5. 迁移做不到的事

- 不能判断「这句话是否支持这条主张」（I4 只查文献是否核验过）；
- 不能从正文反推 contributions/results 的正确内容，只能给候选；
- 不能验证仿真参数是否符合物理，只能验证「写没写、说不说来源」。
