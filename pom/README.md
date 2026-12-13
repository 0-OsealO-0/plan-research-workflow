# pom — 论文对象模型（POM 0.1）

把一篇论文的「主张 / 贡献 / 数字 / 图 / 仿真 / 引用」收敛到一个 `paper.yaml`，用三条命令守住一致性：

```bash
python pom/scripts/help.py --dir <稿件目录>       # 体检：缺什么、下一步跑什么
python pom/scripts/pom.py migrate --ledger <主张账本.md> --citations <citations.csv> --draft <稿.md> --out paper.yaml
python pom/scripts/pipeline.py paper.yaml --draft <稿.md>   # schema→gate→数字→图→仿真→提示→回执→报告
```

## 一句话安装

把下面这句发给任意 agent（Claude Code / Codex / Cursor / DSH），它会自己 clone、跑验收：

```
请安装 plan-research-workflow：git clone https://github.com/0-OsealO-0/plan-research-workflow.git ~/.skills-manager/skills/plan-research-workflow，然后跑 python pom/scripts/acceptance.py，最后一行是 acceptance: PASS 才算装好。
```

装完先体检一篇旧稿：`python pom/scripts/help.py --dir <稿件目录>`。

## 一条命令验收

```bash
python pom/scripts/acceptance.py          # 末行 == acceptance: PASS (9/9 cases)
python pom/scripts/repro_init.py --dir <稿件目录>   # 生成 repro/ 最小可复现包
python pom/scripts/bench.py               # 12 项检查器 + good/bad + 8 条 strict/F5/F6/sim/图规范回归
python pom/tests/run_smoke.py             # 冒烟测试
python pom/scripts/doc_check.py           # 本文件/迁移指南/spec 与实现是否一致
powershell -File pom/scripts/demo.ps1            # 三分钟 demo：help → pipeline → 产物（会打印 DEMO PASS）
python pom/scripts/replay_coverage.py --spec spec.yaml --original txt/original.txt   # spec 收了多少原文数字
```

## 模板（templates/）

学校学位论文与中文期刊 Word 模板：`template_import.py` 抽取 → `render_docx.py` 渲染 → `template_check.py` 校验；国际期刊走 `export_tex.py`。详见 `templates/README.md`。`base.docx` 是用户模板副本，不进仓库。

## 目录

| 路径 | 内容 |
|---|---|
| `spec/pom-v0.1.md` | 规格：一个文件、七个概念、四个不变量（I1–I4 阻断，其余报告） |
| `docs/replay-protocol.md` | 复现基准协议：spec/draft/judge 三件产物分工、机器查不到什么、两次实测 |
| `docs/migrate-guide.md` | 旧资产迁移五步 + 已知坑 |
| `scripts/pom.py` | `migrate` / `schema` / `view` / `receipt` |
| `scripts/evidence.py` | 实验文件摘要、输出值与主张溯源 |
| `scripts/gate.py` | I1–I4 门禁（`--draft`、`--scan-numbers`） |
| `scripts/measurements.py` | I2 标量、单位与同指标局部比对 |
| `scripts/verification.py` | 引用编号解析和统一核验状态 |
| `scripts/manuscript.py` | 正文候选白名单、空稿检查 |
| `scripts/doctor.py` | 稿件目录体检 |
| `scripts/pipeline.py` | 全管道一键跑（`--out`、`--no-html`、`--report` 附语言报告）；`--strict-claims` 透传给 figcheck |
| `scripts/figcheck.py` | 图检查（`--base`）：F8 成图宽超版心、F9 字号 <7pt、F10 线宽 <0.5pt、F11 红绿同图，均只 report，阈值可在 `paper.yaml` 的 `figure_spec` 覆盖；`--strict-claims` 把空 `caption_claim` 升为 block |
| `scripts/figkit.py` | 推荐作图路径：套统一样式跑画图脚本，自动写 `<图>.provenance.json`（脚本/样式/数据 sha256）；缺 matplotlib 时提示装或改走手工/AI 图 |
| `scripts/omml.py` | 内置 LaTeX 子集 → OMML（无 pandoc 依赖）：分数、上下标、根号、求和/积分、希腊字母与常用算子；不支持的命令原样保留并报警 |
| `scripts/simcheck.py` | 仿真六项检查（S4 参数来源可核验、S5 收敛给残差） |
| `scripts/compliance.py` | 投稿合规：默认查 highlights/CRediT/AI 声明/双盲/数据可用性且只报；`--template <模板目录>` 改按模板 `submission` 段定严重级（required→block）并加查摘要字数、关键词个数；`--strict` 有 block 时退出 1 |
| `scripts/tone-hint.py` | 语言层提示（只报不拦） |
| `scripts/tone-report.py` | 语言报告：信息密度 + 五类句式 + 声音对照（恒 0，不给分数） |
| `scripts/voice-anchor.py` | 从论文正文提取声音基线 `voice.yaml`（句长分布/标点/用词密度） |
| `scripts/pdf2txt.py` | PDF 正文 → 纯文本（`--src`、`--out`、`--min-chars`），供 voice-anchor 使用 |
| `scripts/numbers2results.py` | 正文数字候选抽取（`--out`） |
| `scripts/export_tex.py` | citations.csv → refs.bib + LaTeX 骨架（`--template` 取 ieee / elsevier / zh，另有 `--title`、`--out`、`--force`）；`zh` 用 ctexart + gbt7714-numerical，无 TeX 只保证结构；`paper.type=course` 默认拦下，课程论文走 export_docx |
| `scripts/ledger2yaml.py` | 账本→claims 片段；引文从「支撑类型」「证据位置」两格合并提取 |
| `scripts/import_citations.py` | 从 Word/PDF/纯文本的参考文献列表批量导入 `citations.csv`（`--docx/--pdf/--txt`、`--out`、`--pom` 合并、`--enrich-crossref` 按标题反查 DOI + `match_score`）；一律 `verified_by=pending`，不冒充核验 |
| `scripts/check_dois.py` | 批量验证 DOI 是否可解析：doi.org 3xx → ok；被出版商 403 时退到 Crossref 元数据；附 `title_ratio`（Crossref 标题与条目文本相似度）；只报事实，不改 `verified_by` |
| `scripts/help.py` | 体检/建骨架（`--dir`、`--data`） |
| `scripts/replay.py` | 要点复现基准：只拿 spec.yaml 重写，再和原文比主张覆盖/**条件覆盖**/数字/章节，并用 Jaccard 与最长公共子串卡「照抄」 |
| `scripts/replay_judge.py` | 主张-章节映射 + 生成空白评审清单（`--spec`、`--draft`、`--out`） |
| `scripts/replay_coverage.py` | 提取覆盖度：原文数据数字有多少进了 spec（`--spec`、`--original`、`--min`，默认 0.35） |
| `scripts/acceptance.py` | 一键验收（`--json`） |
| `scripts/bench.py` | 检查器全量基准 |
| `scripts/regress.py` | W6 合流回归：在真实稿上跑 gate + compliance（给了 `--docx` 才跑 template_check），把 block/report 计数冻结到 `tests/regression/<case>.json`；漂移退出 1，`--all` 按 `regress-cases.yaml` 全跑 |
| `scripts/start.py` | 起步桥：`--stage draft` 从正文生成 paper.yaml 骨架 + 起步卡；`--stage data` 生成 data-card 与骨架；`none/idea/submit` 只出引导卡 |
| `scripts/doc_check.py` | 文档与实现一致性 |
| `scripts/experiment.py` | 复跑、版本对比、复核清单与离线证据图 |
| `scripts/repro_init.py` | 生成最小可复现包 `repro/`（README/env.txt/run.sh/run.ps1/seeds.py/manifest.json；`--force` 才覆盖） |
| `scripts/template_import.py` | 从用户上传的 .docx 抽版式规格 → `templates/<id>/template.yaml` |
| `scripts/render_docx.py` | 按 template.yaml 渲染 .docx（封面/声明/AI 表/目录域/页码/字号），统一图/表编号空格、表注排成 9pt 小注；`--update-toc` 用 Word 自动生成带页码的目录；`--cover` 缺省跟随 `rules.cover`，期刊模板可显式 `--cover 0`；`--drop-extra` 按模板白名单剥离额外一级节（一稿两出）；支持 Markdown 图片（按 `figure_width_mm`）与三线表渲染 |
| `scripts/template_check.py` | 校验成稿符合模板规格（页面/样式/关键词/章节/摘要字数）；`--strict` 对白名单外的额外一级节报警（模板 `rules.allowed_extra_sections`） |
| `fixtures/` | 合成回归：`good` 好稿 0 block，`bad` 坏稿须拦到 C1/C2/K1/R1 与未核验引用；`strict`/`f5-missing-claim`/`f6-*`/`sim-*` 是 bench 的 strict-claims 与 F5/F6/仿真回归夹具 |
| `fixtures/migrate` | 合成旧资产样例（账本 + citations.csv + 稿），用于迁移与走查测试 |
| `tests/run_smoke.py` | 自包含冒烟，不依赖 pytest、不碰真实稿 |

## 渲染能力（Word 出口）

- 图片：`![说明](figures/x.png)` → 按模板 `figure_width_mm` 插入（默认 140 mm），缺图 WARN 不中断。
- 表格：Markdown 竖线表 → 三线表（上/下 12 号、表头下 6 号线、无竖线、五号字、表头加粗居中）；表题沿用表前那一行 Markdown。
- 封面/声明/AI 表/页脚页码来自模板 `base.docx`；加 `--update-toc` 时目录直接生成（含页码），不加则是 Word 域，打开后右键「更新域」。

## 口径（不要记错）

- `gate.py` 退出码 **1 = 有硬伤**（不是崩溃）；`2` 才是环境错误。
- `figcheck` 的 F1–F4 永远 block；F5（空 `caption_claim`）与 F6（脚本不存在或脚本没提到图名）默认只 report，加 `--strict-claims` 后 F5 升为 block。`simcheck`/`--scan-numbers`/`tone-hint` **只报不拦**。
- `template_check.py` 的摘要字数只数汉字，且只查模板声明了 `abstract_range` / `abstract_max_chars` 的期刊；从「摘要」段向后累积到下一个标题或关键词行，没声明就不查。
- 门禁只查「结构完整」，不查「引文是否支持这句话」——那要人读。
- `tone-hint` 的 CV 在短句多、条目多的稿子上会虚高（实测 2.20 vs 人类 p95 0.80），**不可当作 AI 味判据**。
- `tone-report` 只给定位与证据（信息密度 + 五类句式 + 声音对照），退出码恒 0；T11 已证段级 AUC ≈ 0.5，别把它的数字当分数。

## 卡住了

先看 `docs/常见卡点.md`（12 条症状：门禁 exit 1、I2 数字、I4 引用、图找不到、摘要超限、双盲泄漏、模板导入、WPS、编码、目录域、pipeline exit 2）。

## 公式编号与交叉引用（render_docx）

- 独立公式写成一行 `$$ 表达式 $$`：渲染时按所在章自动编号为「章-序」（如 `（5-1）`），公式居中、编号右对齐。
- 要被正文引用的公式加标签：`$$[loss] L = Σx + b $$`，正文写 `@eq:loss`，渲染成 `（5-1）`；标签可任意英文/数字/下划线。
- 公式含 `\` 时走内置 LaTeX 子集转 **OMML 公式对象**（Word 里可双击编辑）：支持 `\frac`、`^`/`_`、`\sqrt`、`\sum`/`\int`、希腊字母、`\times` 等常用算子；不支持的命令（如 `\ceil`）**原样保留在公式里并打印「未支持命令」**，不猜。
- 不含 `\` 的公式仍按 Unicode 纯文本写入（`Σ`、`√`、`×`），保证任何机器都能出稿。
- 编号是 **Word `SEQ` 域**（`SEQ eq \* ARABIC`）：增删公式、右键「更新域」后自动重排；每章章首插了 `SEQ eq \r 0 \h` 复位字段，公式序列按章从 1 开始。
- `@eq:标签` 渲染成**可点击的 REF 域**（跳转到该公式的书签），Word 里是链接不是死文本。
- 需要矩阵、多行对齐这类内置子集覆盖不到的写法，加 `--math office`：走 `latex2mathml` + Office 的 `MML2OMML.XSL`（本机 Office16 自带），失败会回退内置子集并在 stderr 说明原因；未装 `latex2mathml` 时该开关不可用。
- 已验证：`--math office` 能把 `\begin{matrix}` 转成 `m:m` 矩阵对象；内置子集遇到 `\begin` 会明确报警而不是猜。

## 这些检查管不到的事

- 正文断言是否被引文支持；
- 真实图与真实仿真的资产质量（缺资产时只在合成用例上验证过）；
- 投稿合规（highlights 字数、CRediT、AI 声明、双盲脱敏、预警名单）——计划在后续阶段补。

## 如何判断检查是否完整

运行 `python pom/scripts/pipeline.py paper.yaml --draft draft.md --mode validate`。省略正文路径时，只自动选择唯一匹配的常用稿件名。多个候选请显式指定。空稿或无效的显式路径返回 ERROR（2）。

查看 `report.json` 中的 verdict、coverage 和 findings。PASS（0）表示适用检查通过，BLOCK（1）表示存在阻断项。缺稿、实验缺结果或数字无法绑定到指标时，若无其他阻断，默认返回 INCOMPLETE（3）。探索阶段用 explore 可让 INCOMPLETE 返回 0，发布前用 release 将其作为 BLOCK。自动化应同时检查 verdict 和跳过项。

数字核对支持常用时间单位换算，区分百分比与百分点。指标绑定依赖附近文字，仍需人工复核跨句、表格及同名指标。提供引用 CSV 时，仓库根目录下的引用检查器 将已引用但核验状态为空或待核验的记录列为严重问题。核验标记不能证明原文支持论断。

## 从实验记录追溯到论文

在项目目录复跑已审阅的实验脚本，把输出保存为 UTF-8 JSON，例如 `{"R1":{"value":12,"unit":"分钟"}}`。在 paper.yaml 中令主张 C1 的 `evidence.results` 包含 R1。为 R1 填写下面的字段，保留其原有名称、数值和单位。

```yaml
locations: ["§3", "图2"]
source:
  file: data/raw.csv
  sha256: "<原始数据摘要>"
  script: analysis/mean.py
  script_sha256: "<脚本摘要>"
  metrics: outputs/metrics.json
  metrics_sha256: "<输出摘要>"
```

三个路径均相对 paper.yaml 所在目录。首次确认实验结果后，可在 PowerShell 中运行 `Get-FileHash -Algorithm SHA256 data/raw.csv`，将三份文件的 64 位摘要分别填入并随基线版本保存。复跑时先保留基线，按 repro/ 中记录的环境与随机种子生成输出，再从仓库根目录执行以下命令。

```sh
python pom/scripts/pipeline.py project/paper.yaml --draft project/draft.md --evidence --mode release
```

在 report.json 中按 `findings.evidence.R1` 查看预期与实际摘要、关联主张及正文或图表位置。共享数据改变时检查所有关联结果。请先复核受影响的结论，再决定是否更新基线。仅改变 JSON 排版也会改变文件摘要。

此选项默认关闭。缺少声明、摘要、主张关联或位置时，validate 返回 INCOMPLETE，release 阻断。声明的文件不存在、路径越界、摘要不符、输出值或单位不一致、引用未知结果均阻断。检查器不执行论文附带的代码，位置来自人工声明。通过检查不能证明实验因果关系、图表内容正确或已在其他机器复现。

## 重跑和对比两个版本

在仓库根目录运行下面的合成示例。先将 `pom/fixtures/experiment` 复制为 `demo`，阅读其中的 measure.py。示例只演示实验对比，未填写投稿所需的摘要。

```sh
python pom/scripts/experiment.py demo/paper.yaml --run measure.py --input samples.txt --seed 42 --out demo/v1
# 把 demo/samples.txt 的 10 14 改成 10 18
python pom/scripts/experiment.py demo/paper.yaml --run measure.py --input samples.txt --seed 42 --baseline demo/v1/snapshot.json --out demo/v2
python pom/scripts/experiment.py demo/paper.yaml --metrics demo/v2/metrics.json --baseline demo/v2/snapshot.json --out demo/review
```

- 仅对已审阅的可信 Python 程序用 `--run`。入口与可重复指定的 `--input` 相对论文目录，程序在临时副本中运行，超时默认 120 秒。临时目录不隔离系统权限，子进程继承当前环境。脚本需向标准输出写出完整的结果 JSON，日志请用标准错误。按需在脚本中读取 REPRO_SEED 并初始化随机库。PYTHONHASHSEED 在启动前设置。
- 已有结果用 `--metrics`，此路径不运行实验。所有其他路径相对命令运行目录。默认对比论文，指定同项目历史 snapshot.json 时另行对比旧版本。每次选新输出目录。两种对比均一致返回 0，任一存在指标变化返回 1，输入或运行错误返回 2。单位改变时不计算差值。
- 用浏览器打开 v2/index.html，在两种对比中切换，按文件、主张或图号筛选。impact.md 给出复核清单，metrics.json 保存输出，snapshot.json 保存新旧值、关联位置和运行环境。例中平均耗时增加 2 ms，复核 C1、§3.1 和图2。第三次对比与 v2 一致，仍需复核论文。
- 声明的来源和图号来自 paper.yaml。实验对比按结果 ID 检查数值与单位，不验证脚本是否实际读取声明数据。发布前仍需用 `--evidence` 校验文件。快照记录运行时 Python、系统、已安装包版本、种子和复制的文件摘要，不安装依赖或自动还原机器环境。归档时另存输入、脚本和环境锁文件。
