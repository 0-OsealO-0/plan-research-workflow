# Changelog

## v2.0.0 — 2026-12-09

第一次把「编排」落到「门禁 + 渲染」：pom 子包并入主仓库，一套 `paper.yaml`
驱动检查、渲染与合规，学生可以直接用它跑完一篇学位论文的收尾。

### 新增（pom 子包）

- `pom/spec/pom-v0.1.md`：一个文件、七个概念、四条阻断不变量（I1–I4）。
- `pom.py migrate|schema|view|receipt`：旧资产（主张账本 + citations.csv + 正文）一次迁移成 `paper.yaml`。
- `gate.py`：I1 主张有证据、I2 数字三处一致、I3 贡献有实验、I4 引用已核验；退出码 1 = 有硬伤。
- `pipeline.py`：一条命令串完 schema → gate → 数字 → 图 → 仿真 → 提示 → 回执 → 报告。
- `figcheck.py` / `simcheck.py`：图与仿真的资产检查（默认只报不拦）。
- `tone-hint.py` / `tone-report.py`：AI 味提示与报告（只报；实测不足以做门禁，见文档口径）。
- `numbers2results.py`：从正文抽数字并入 `results`，减少手工抄写。
- `help.py` / `doctor.py`：首屏体检与迁移前诊断。
- `repro_init.py`：一键生成 `repro/`（env、seeds、run 脚本、manifest）。
- `export_tex.py`：中文课程论文直接指回 docx；期刊稿出 IEEEtran/elsarticle 骨架。
- `acceptance.py` / `bench.py` / `doc_check.py`：验收、基准、文档一致性自检。

### 新增（模板与渲染）

- `pom/templates/`：`seu-thesis-2025`（东南大学本科毕业论文，Word）、`aas`（自动化学报）、
  `aes`（电子学报）、`jme`（机械工程学报）、`jsc`（计算机学报，含 LaTeX）。
- `template_import.py`：从任意 `.docx` 导入页边距、样式角色、必需节，生成 `template.yaml`。
- `render_docx.py`：按模板渲染 Word（封面、声明、目录域、图、参考文献、页脚页码）；
  `--drop-extra` 剥离白名单外一级节；`--keywords` 在源稿缺关键词行时兜底。
- `template_check.py`：把渲染结果与模板要求逐条比对（18 项）。
- `compliance.py --template`：按模板 `submission` 段决定 block/report，查摘要字数与关键词个数。
- `regress.py`：真实稿上的合流回归，计数冻结成快照，漂移退出 1。

### 修复

- 关键词行判定会被 Markdown 粗体 `**关键词**` 误伤（假阳「找不到关键词行」）。
- 摘要提取窗口会越过「关键词」把全文当摘要（曾误报 19482 字）。
- 模板 `rules` 与顶层 `rules` 未合并，导致 `abstract_max_chars` 读不到。
- `figcheck` 把 matplotlib 的 6.4pt 当 px 折算成 4.8pt（误伤合格图）。
- `template_check` 把中文摘要字数读成 0。
- `bench.py` 的 tone-hint 断言与实现措辞不一致。

### 口径（不要记错）

- `gate.py` 退出码 1 = 有硬伤；2 = 环境错误。
- `figcheck` / `simcheck` / `tone-hint` / `tone-report` 只报不拦。
- 门禁只查结构完整，不查「引文是否支持这句话」。
- `tone-hint` 的 CV 在短句多、条目多的稿上会虚高，不可当 AI 味判据。

## v1.1.6

见仓库历史；本版是并入 pom 前的最后一个小版本。
