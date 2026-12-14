# plan-research-workflow

一个把「我要写论文 / 做研究 / 交课程报告」变成**可执行步骤**的 agent skill。
它不替你写，它安排谁写、按什么顺序写、每一步的交付物和门禁是什么，然后一步步跑给你看。

A meta-skill that turns a paper or research request into an approved, executable
plan: which installed skill does which step, what artifact each step must
produce, and which machine check gates it.

---

## 研究书房预览版    /    YanjiStudio.exe
双击后在默认浏览器中打开，服务仅监听本机。和原版共用项目，请勿在两处同时改稿。关闭前确认页眉显示已保存。关闭页面后，服务在一小时无请求后退出。

源码启动可运行 python workbench/studio.py。研究书房支持灵感选题、研究路线、分阶段笔记、交稿检查和 Word 文字导入导出。在「章节与引用」管理标题、编号书目，在「历史版本」保存和恢复正文。实验页支持合成信号和 UTF-8 CSV（4 MB、5 万行以内）的等间隔序列滑动平均，保留数据副本。随身导师默认离线，确认后可将预览内容交给 DSH，可能调用远程模型。先见画像和项目交接使用手动 JSON 文件。原桌面版仍提供完整实验和学习工具。

## 研迹 V1.0 RC2 · 科研工作台

首页可用 Ctrl + Enter 预览研究起点。选题、写作、导师与实验在同一个窗口切换。示例可编辑，确认后才建项。五组实验先展示误差比较，完整报告按需在浏览器打开。

首页插画使用 OpenAI 图像工具生成，图标源文件见 [yanji.svg](workbench/yanji.svg)。

新建文稿的原始任务放在要求栏。进入「写作工作台」，点击「交稿检查」在正文下方核对结构、编号引用、AI 建议痕迹和数值。旧稿保留原文。可逐行填写「平均耗时=12ms」，或追加本项目最近一次含运行后指标的完成记录。请确认记录对应当前实验，避免混用同名指标。

检查只支持同名指标紧接数字的简单表达，按原单位比较。正文的 AI 提示来自关键词和本项目已保存的导师建议长句，可能漏报或误报。检查不核实原文真实性、因果关系或统计显著性，不会阻止导出。修改后需重新检查。

在「研究路线」打开「随身导师」，可离线查看今日任务、选题示例和文献自查问题。使用 DSH 前请核对发送预览，确认后可能调用远程模型并消耗额度。不会自动附上项目正文或文件。文献模式只分析手动粘贴的摘录，不检索或验证出处。保存导师笔记会把当前建议及其中的摘录写入本地项目。

首页输入「电子信息专业大一，两周后交三千字课程论文，还没选题」，或点击示例追加文字。离线规则会建议研究阶段，并尝试识别专业、交付时间、篇幅和已有材料。点击「确认起点」可修改这些信息。相对日期保留原话，以建项日估算；仅写“下周”按下周日处理，未注明年份的月日按当年处理。请在「调整期限」核对。旧项目需手动设日期。

研究路线显示今天先做什么、每步完成标准和目标日期。勾选即本地保存，各阶段和各类文稿独立记录。重新设置期限从当天重排整个项目，不清除已完成项。按自然日估算，不提供定时提醒。

从探索、构思、调研、实验、写作或成果整理中任选入口。支持分阶段保存草稿、导入先见画像和导出成果摘要。[交换接口说明](workbench/bridge.md)

[15 分钟试用卡](workbench/trial.txt) · 离线可用，支持项目备份与副本恢复。

第一次使用请在桌面端点击「一键体验五组实验」。五组实验可以直接比较滤波效果，进入证据路径查看来源，或在导师面板追问。

科研导师支持按基础生成学习路线、核对对照和评价指标，并在人工审阅后填入实验窗宽。

[研迹 · 离线工作台](workbench/README.md) 将实验快照、主张、图表位置和论文检查记录放在同一页。Windows 双击 `workbench/desktop.cmd` 导入 CSV / XLSX、对比多组实验、导出科研图表并发起 DSH 审查。单次运行降噪示例可用 `workbench/demo.cmd`。

## 一句话安装

把下面这句发给任意 agent（Claude Code / Codex / Cursor / DSH），它会自己 clone、跑验收：

```
请安装 plan-research-workflow：git clone https://github.com/0-OsealO-0/plan-research-workflow.git ~/.skills-manager/skills/plan-research-workflow，然后跑 python pom/scripts/acceptance.py，最后一行是 acceptance: PASS 才算装好。
```

装完先体检一篇旧稿：`python pom/scripts/help.py --dir <稿件目录>`。

## 三分钟上手（v2.0）

```bash
# 1) 体检：缺什么、下一步跑什么
python pom/scripts/help.py --dir <稿件目录>

# 2) 旧资产一次性迁移（主张账本 + citations.csv + 正文 → paper.yaml）
python pom/scripts/pom.py migrate --ledger 主张账本.md --citations citations.csv --draft 正文.md --out paper.yaml

# 3) 一条命令跑完：schema → 门禁 → 数字 → 图 → 仿真 → 回执 → 报告
python pom/scripts/pipeline.py paper.yaml --draft 正文.md

# 4) 出 Word（按模板）
python pom/scripts/render_docx.py --draft 正文.md --template pom/templates/seu-thesis-2025 --title "题名" --out 论文.docx
```

末行是 `0 block / N report` 才算过：`block` 是硬伤（缺证据、数字不一致、引用未核验），`report` 是提示。

### 模板

| 模板 | 用途 | 出口 |
|---|---|---|
| `seu-thesis-2025` | 东南大学本科毕业论文 | Word |
| `aas` / `aes` / `jme` / `jsc` | 自动化学报 / 电子学报 / 机械工程学报 / 计算机学报 | Word 或 LaTeX |

自己学校的模板：`python pom/scripts/template_import.py --docx 你校模板.docx --out pom/templates/xxx`，导入器会列出没识别出来的项，剩下的手工填进 `template.yaml`。

### 被拦了怎么办

```bash
python pom/scripts/gate.py paper.yaml --explain   # 每条 block 给出「判据 + 修法」
python pom/scripts/pipeline.py paper.yaml         # 有致命阻断时自动短路，只报要先改的那几条
```

### 交付前自检

```bash
python pom/scripts/acceptance.py      # 端到端验收
python pom/scripts/bench.py           # 检查器基准
python pom/tests/run_smoke.py         # 冒烟（不依赖 pytest）
python pom/scripts/regress.py --all   # 真实稿回归（路径见 regress-cases.yaml）
python pom/scripts/doc_check.py       # 文档与脚本是否一致
```

---

## 教学材料

两个真实案例，可以直接当讲义用：

- [案例一：把假说写成结论](docs/cases/case-01-claim-without-evidence.md)——一条没证据的断言如何被 I1 拦住，以及两种合法改法
- [案例二：本科毕设的低级致命问题](docs/cases/case-02-thesis-citations.md)——56 条文献里 6 条年份错、3 条无 DOI、图表编号两张皮

## 为什么需要它

大多数「AI 写论文」的失败不是文笔问题，而是顺序问题：先写、再补文献、最后才发现论证
站不住。这个 skill 把顺序固定下来：

1. **先诊断**（这是什么类型的交付、谁评、有没有自己的数据）
2. **先建账**（`citations.csv` 文献账、`术语表.md` 术语表、`主张账本.md` 主张账）
3. **先红队**（提纲阶段就攻击主张，而不是写完再挑错）
4. **再动笔**，写作约束（叙事立场、禁用词、数字必须指回文献账）进 handoff，不留给事后清洗
5. **每步有门**：`check.py` 0 CRITICAL、`verify_refs.py` 无双绿以外状态、`usage_report.py` 全跑过

## 两种模式

| 模式 | 触发 | 行为 |
|---|---|---|
| `execute`（默认） | 正常请求 | 诊断 → 出步骤计划 → **一次批准** → 一步一条消息地跑，停只在：要数据、要决策、门没过 |
| `plan` | 「只给计划」「别改文件」「先别执行」 | 只读：给链条、给 handoff 字段，不写任何文件 |

说一句「只给计划」随时冻结为 plan 模式；已产出的文件不动。

## 闭环

```
诊断 → preflight（技能在不在） → 步骤计划 → 批准
     → 每步：跑 skill → 写产物 → status.py 记账 → check.py 自检
     → 决策点：≤3 个选项 + 成本/收益/风险 + 推荐
     → 交付前三门：preflight 全绿 / check 0 CRITICAL / usage_report exit 0
```

## 脚本

11 个脚本，标准库优先，全部可单独跑（`python scripts/<name>.py --help`）：

| 脚本 | 作用 | 需要 |
|---|---|---|
| `preflight.py` | 检查这条链要用的 skill 是否真的装了 | — |
| `status.py` | 项目状态机：init/start/done/fail/decide/note/backup/show，写 `paperflow/state.json` + 只追加的 `runlog.md` | — |
| `check.py` | 确定性的稿子体检：代码围栏、占位符、引用与文献表对齐、图表标题、禁用自我削弱措辞、语体、章节完整性、字数；也读 `.docx` | — |
| `verify_refs.py` | 用 doi.org 的 CSL-JSON 逐条核 DOI、题名、年份、作者、页码 | 网络 |
| `usage_report.py` | 交付前的技能账本：哪些跑了、哪些没跑、各自挡住什么 | — |
| `export_docx.py` | Markdown → 带模板样式的 `.docx`（保留页面设置、标题阶梯、页码域、参考文献悬挂缩进） | `python-docx` |
| `search_meta.py` | 元数据检索（OpenAlex + Crossref 兜底），拿到可核验的 DOI | 网络 |
| `opac_search.py` | 图书馆 OPAC 馆藏检索（汇文系统 RSS 接口） | 网络 |
| `import_refs.py` | RIS / BibTeX / CSL-JSON → `citations.csv` | — |
| `lint_docs.py` | 检查本 skill 自己的文档一致性（围栏配对、规则编号连续、playbook 完整） | — |
| `_runtime.py` | 公共运行时：缺 `python-docx` 时自动用 DSH 自带解释器重跑；可用 `PAPERFLOW_PYTHON` 指定解释器 | — |

## pom 子包（v0.1 原型）

`pom/` 是把「主张 / 贡献 / 数字 / 图 / 仿真 / 引用」收敛到一个 `paper.yaml` 的实验性子包，与上面的脚本并行、不影响现有命令：

```bash
python pom/scripts/pom.py migrate --ledger 主张账本.md --citations citations.csv --draft 稿.md --out paper.yaml
python pom/scripts/pipeline.py paper.yaml --draft 稿.md
python pom/scripts/acceptance.py
```

运行 `python pom/scripts/acceptance.py` 验收。默认模式下，检查不完整会返回退出码 3。门禁只查结构完整，不查引文是否支持该句。详见 `pom/README.md`。

## 快速开始

第一次用，先看 [QUICKSTART.md](QUICKSTART.md)：三段可直接复制的输入模板（课程论文 / 实验报告 / 开题申报书），每段写清「必须给我的三样东西」。

```text
# 1) 让 skill 出计划（execute 模式，会先要一次批准）
用 plan-research-workflow 帮我做「低空经济 eVTOL 创新设计」的通选课期末报告，
2000–4000 字，至少两张概念图。

# 2) 项目里初始化状态
python <skill>/scripts/status.py init --type course --title "…" --scenario "…"

# 3) 每一步之后
python <skill>/scripts/check.py draft.md --type course --citations-csv citations.csv

# 4) 交付前
python <skill>/scripts/preflight.py
python <skill>/scripts/usage_report.py --root .
```

## 安装

DeepSeek Harness（skills-manager）：

```text
# 用 skills-manager（本机自动化工具）
skills-manager-cli skills install https://github.com/0-OsealO-0/plan-research-workflow
skills-manager-cli skills deploy plan-research-workflow --agent deepseek_harness

# 或者只有 git：克隆后把整个目录放进对应 agent 的技能目录
git clone https://github.com/0-OsealO-0/plan-research-workflow /tmp/prw
cp -r /tmp/prw ~/.claude/skills/plan-research-workflow   # DSH: ~/.dsh/skills，Codex: ~/.codex/skills
```

其他 agent：把整个目录放进它的 skills 目录即可（`SKILL.md` + `references/` + `scripts/`）。

## 依赖与边界

- Python 3.9+；`export_docx.py` 需要 `python-docx`（缺失时会尝试 DSH 自带运行时，也可 `pip install python-docx`）。
- `search_meta.py` / `verify_refs.py` / `opac_search.py` 需要网络。
- 退出码约定：`0` 通过 / `1` 有问题 / `2` 输入错误或什么都没检查 / `3` 离线未核验（`verify_refs.py`）。空的输入不算通过——`verify_refs.py` 在 0 条被核验时返回 2，不是 0。

## 测试

```bash
python -m unittest discover -s tests -v
```

覆盖 `verify_refs.py` 的 fail-closed 行为：缺 `id` 列、只有表头、`--only` 未命中、`--offline` 未核验、ISBN 行走 `MANUAL`；`preflight.py` 的跨 agent 目录查找；以及重复 `id` 警告与 `import_refs.py` 的三种空结果（exit 2 / 1 / 1）。全部离线，不需要网络。

测试用 `tempfile`，所以要一个可写的临时目录：在受限沙箱（例如 DSH 的 `workspace-write`）里
`PermissionError` 会被拒，那不是测试失败，换到沙箱外跑即可。
- **它不自己写论文**：写作、润色、评审、绘图交给被编排的其他 skill（`paper-writer`、`paper-polish`、`anti-defensive-writing`、`lieflat-less-ai-tone`、`grilling`、`academic-paper-reviewer`、`figure-designer`、`matplotlib` 等）。没装的那些，`preflight.py` 会报出来，而不是假装跑过。
- **搭档技能不打包**：写作、润色、红队、评审、绘图等 skill 不在本仓库；`preflight.py` 会列出缺哪些，
  `--explain` 给出每个的作用、安装方式与缺失代价，装不装由你决定（安装前会先跑安全扫描）。详见
  `references/skill-dependencies.md`。
- 不内置任何学校的端点：首次使用按 `references/institution-setup.md` 填一次机构档案（学校、院系、OPAC 地址、校外访问方式、常用数据库），写进不提交的 `institution.local.md`；没配时馆藏检查降级为人工，元数据检索不受影响。
- 中文优先，GB/T 7714-2015 是默认参考文献格式。

## 目录

```
SKILL.md                      技能主文件：模式、路由、规则、门禁
references/
  execution-protocol.md       执行循环、决策点、报告格式、记账
  workflow-playbooks.md       10 条场景链路（技术论文 / benchmark / 综述 / 课程报告 / 实验报告 / 申报书 / rebuttal…）
  routing-checklist.md        路由误判的 10 行对照表 + 改判协议
  skill-catalog.md            本机 skill 清单与降级顺序
  prompt-library.md           handoff 模板（写作、红队、统计、导出 Word…）
  citation-contract.md        citations.csv 契约与核验纪律
  gbt7714.md                  GB/T 7714-2015 条目规则
  library-access.md           文献获取渠道（检索 → 馆藏 → 全文）
  student-roadmap.md          大一到大四的科研能力路线
  example-course-report.md    一份完整的应答样例
scripts/                      11 个可执行检查与工具
pom/                          论文对象模型原型（spec / docs / scripts / fixtures / tests）
agents/openai.yaml            agent 清单
```

## 许可

MIT，见 [LICENSE](LICENSE)。

## 电子信息实验示例

[滑动平均降噪实验](examples/denoise/README.md) 用 30 次配对仿真演示从实验复跑、旧稿阻断到主张和图表追溯的全过程。
