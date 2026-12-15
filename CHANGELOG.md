# Changelog

## 研迹 Studio Beta 0.1.2 学生内测交付候选版（未发布）

状态：本地开发候选，待 Codex 独立复核与最终验收；不表示已公开发布。以下仅记录本轮研迹 Studio 交付候选的改动，不替代下方历史模块记录。

### 排期与时间不足提醒

- 六种最终文稿采用各自的经验性时间分配；当前阶段目标受阶段天数上限、可用跨度百分比和最终核查缓冲约束，并继续支持当天、已过期、无截止日和跨年。
- 明确已有实验数据时，实验阶段改用“核对、比较、记录、带入报告”，跳过实验设计与采集；明确已有初稿时，写作及其他非成果阶段使用审阅、补证、修订、交付轨道。自定义任务与原完成状态仍保留。
- 增加按文稿、阶段、剩余天数和已有材料区分的紧/急提醒，给出缩小范围、确认最低要求、调整期限、盘点已有材料等行动，不阻止创建。
- 收紧“已有数据/初稿”的文本识别：否定、未来计划、条件、疑问、泛指与文献检索结果不当作已有材料；构思阶段不再被误称为“还没选题”。
- 创建前预览展示完整建议节点、时间分配规则、假设与提醒；增加首页“完全没有科研想法”入口并改善移动端按钮布局。
- 新增 `workbench/check_schedule.py` 的计划、提醒、识别回归与浏览器检查，更新 `workbench/README.md` 的规则和未验证边界。

### 验证口径

- 以上为开发自测的候选改动；实际通过的命令与退出码见仓库外 YJ-BETA-03 的 `evidence.md`，未完成事项与需复核风险见 `risks.md` 和 `handoff.md`。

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
