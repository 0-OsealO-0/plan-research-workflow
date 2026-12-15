<p align="center">
  <img src="docs/studio/cover.svg" alt="研迹 Studio · 让每一次好奇，都有迹可循。" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-Beta_0.1.2_candidate-f28b5b?style=flat-square&amp;labelColor=153d35" alt="Version: Beta 0.1.2 student-trial candidate">
  <img src="https://img.shields.io/badge/platform-Windows%20x64-4b7f73?style=flat-square&amp;labelColor=153d35" alt="Platform: Windows x64">
  <img src="https://img.shields.io/badge/data-local--first-2f7d6d?style=flat-square&amp;labelColor=153d35" alt="Data: local-first">
  <img src="https://img.shields.io/badge/AI-optional-d9a441?style=flat-square&amp;labelColor=153d35" alt="AI: optional">
  <img src="https://img.shields.io/badge/license-MIT-b08d57?style=flat-square&amp;labelColor=153d35" alt="License: MIT">
</p>

<h2 align="center">从一句模糊的想法，<br>到一次可核对的提交。</h2>

<p align="center">
  <strong>研迹 Studio</strong>，给第一次认真做研究的你一个本地优先的科研工作台。<br>
  它不替你思考，也不代写结论；它陪你把一个问题，走成一条有证据的路径。
</p>

<p align="center">
  <a href="#try"><strong>五分钟试一次 →</strong></a>
  &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="#workspace">看看工作台</a>
  &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="#source">从源码开始</a>
</p>

---

<a id="workspace"></a>

## 工作台，一屏看懂

<p align="center">
  <img src="docs/studio/start.png" alt="研迹 Studio 首页：山水封面、研究问题输入框、三张五分钟示例卡与三个可探索的问题。" width="96%">
  <br>
  <sub><strong>研迹 Studio · 首页</strong>　有任务就写下要求；没有想法，也可以从一个具体问题开始。</sub>
</p>

### 01 · 先确认下一步，再开始

输入一句任务，或从「第一次来？用示例试五分钟」出发：提出一个可测的问题、比较一次模拟实验、找出初稿里抄错的数字。先看到计划预览，确认后才会创建项目。

### 02 · 把截止日期倒着排

根据最终交付日、当前阶段与六种最终文稿，为选题、构思、阅读、实验、初稿与预演给出建议日期。已有实验数据或初稿时，会跳过已经不缺的步骤；时间很紧时，提醒会区分当前阶段与已有材料，并给出缩小范围、调整截止日或确认最低要求等行动。日期来自本地经验规则，不是对你效率的科学预测。你可以修改行动、期限和起点；普通保存或重开不会移动计划，已完成项也保留在原处。

<p align="center">
  <img src="docs/studio/schedule.png" alt="研迹 Studio 的计划预览：可编辑任务名称、截止日、起点和最终文稿，并展示倒排的阶段日期。" width="76%">
  <br>
  <sub><strong>先预览，再建项。</strong>　日期只是建议，不估算你的实际工作量。</sub>
</p>

### 03 · 让实验、正文与证据对上

从本机合成数据或自己的表格开始实验，比较不同窗口的误差；写作时把关键结论句关联到对应实验与指标。需要时刷新复算，源数据改变会让旧证据标记失效。交稿前，再把结构、编号引用、数值和证据状态放到你眼前。

### 04 · 导师可问，但由你决定发什么

离线也能读今日任务、选题示例和文献自查问题。需要 AI 时，自己选手动复制、自定义兼容 API 或本机 DSH；每次发送前先看预览，确认后才连接。旧回答是否引用、问题是否已解决、建议是否采纳，都留给你决定。

<details>
<summary>查看「手动交接 / 自定义 API」真实界面</summary>
<br>
<p align="center">
  <img src="docs/studio/manual.png" alt="手动导师界面：先预览要复制的指令与问题，再把 AI 回复标为待核实答案。" width="43%">
  &nbsp;&nbsp;
  <img src="docs/studio/api.png" alt="自定义 API 界面：由用户填写地址、模型与密钥，并核对发送预览。" width="43%">
</p>
</details>

> [!NOTE]
> **本地优先，体现在默认值里。** 无需注册即可开始；项目和备份保存在本机。研迹不会因为你打开页面就自动上传正文或调用模型。发送预览绑定当前内容，确认一次只发一次。明文项目、剪贴板历史与可选 API 密钥的边界，详见[工作台说明](workbench/README.md)。

### Beta 0.1.2 学生内测交付候选版的真实边界

- 当前是面向 **Windows x64** 的学生内测交付候选版，尚需独立复核与最终验收；不代表已经公开发布。合成项目与离线回归通过，不等于已经完成真实学生验证或兼容所有外部模型。
- 排期按文稿类型、阶段、已有材料和期限给出经验性建议，不预测个人效率、科研工作量或成功率；提醒不替代老师对范围、格式与延期的确认。
- 数值与文风检查来自有限规则，可能漏报或误报；它不判断论点是否成立、引用是否支持原句或统计是否显著。
- Word 导出以正文为主，不继承原稿的全部图片、公式、批注和版式；请保留原件，并把 AI 建议当作待核实的参考。

---

<a id="try"></a>

## 五分钟试一次

<p>
  <strong>不用注册，不用先配 AI，也不用交出自己的作业。</strong><br>
  打开一份故意抄错数字的模拟报告，看看你能不能自己找出问题、改对、再验证。
</p>

1. **取得 Beta 0.1.2 候选版安装包。** 当前为本地构建、邀请试用候选；请向邀请你的维护者或同学核对文件。源码公开，当前候选安装包尚未上传到 GitHub Releases。
2. **完整解压，双击 `YanjiStudio.exe`。** 浏览器会打开只监听本机的页面，无需安装 Python、DSH 或注册账号。
3. **展开「第一次来？用示例试五分钟」。** 选「检查一份初稿」找出抄错的数字，改完再检查；也可以试试「从好奇心开始」或「读懂一张图」。

所有示例都在本机创建独立的合成项目。练习结束后，欢迎告诉维护者：**你在哪一步最想关掉它？** 反馈完全自愿，请勿附私人正文、原始数据、账号、密钥或完整日志。

<a id="source"></a>

## 开发者，从源码开始

```bash
git clone https://github.com/0-OsealO-0/yanji-studio.git
cd yanji-studio
python workbench/studio.py
```

本地运行需要 Python；Word 读写需要 `python-docx`。分阶段的功能说明、隐私边界、离线验收与便携包构建方式见[研迹 · 本地科研工作台](workbench/README.md)与[15 分钟体验卡](workbench/trial.txt)。

| 想找什么 | 入口 |
|---|---|
| 功能细节、版本记录、验收与已知限制 | [工作台说明](workbench/README.md) |
| 与「先见」交换画像与成果的格式 | [交换约定](workbench/bridge.md) |
| Agent Skill 的三段输入模板 | [QUICKSTART](QUICKSTART.md) |
| 项目使用的 MIT 许可 | [LICENSE](LICENSE) |

---

<a id="skill"></a>

## 另一半：可编排的 Agent Skill

研迹 Studio 是把科研流程做成可用产品的尝试；仓库里还保留着它的另一半——给 AI agent 使用的 **plan-research-workflow**。它不直接替你写，而是安排该用哪些技能、按什么顺序写、每一步交付什么，以及用什么检查决定能否继续。

A meta-skill that turns a paper or research request into an approved, executable
plan: which installed skill does which step, what artifact each step must
produce, and which machine check gates it.

<details>
<summary><strong>展开：安装、脚本、模板与完整 Agent Skill 指南</strong></summary>

## 一句话安装

把下面这句发给任意 agent（Claude Code / Codex / Cursor / DSH），它会自己 clone、跑验收：

```
请安装 plan-research-workflow：git clone https://github.com/0-OsealO-0/yanji-studio.git ~/.skills-manager/skills/plan-research-workflow，然后跑 python pom/scripts/acceptance.py，最后一行是 acceptance: PASS 才算装好。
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
skills-manager-cli skills install https://github.com/0-OsealO-0/yanji-studio
skills-manager-cli skills deploy plan-research-workflow --agent deepseek_harness

# 或者只有 git：克隆后把整个目录放进对应 agent 的技能目录
git clone https://github.com/0-OsealO-0/yanji-studio /tmp/prw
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

</details>
