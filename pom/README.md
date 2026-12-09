# pom — 论文对象模型（POM 0.1）

把一篇论文的「主张 / 贡献 / 数字 / 图 / 仿真 / 引用」收敛到一个 `paper.yaml`，用三条命令守住一致性：

```bash
python pom/scripts/help.py --dir <稿件目录>       # 体检：缺什么、下一步跑什么
python pom/scripts/pom.py migrate --ledger <主张账本.md> --citations <citations.csv> --draft <稿.md> --out paper.yaml
python pom/scripts/pipeline.py paper.yaml --draft <稿.md>   # schema→gate→数字→图→仿真→提示→回执→报告
```

## 一条命令验收

```bash
python pom/scripts/acceptance.py          # 末行 == acceptance: PASS (N/N cases)
python pom/scripts/bench.py               # 11 项检查器 + good/bad 合成用例
python pom/tests/run_smoke.py             # 冒烟 13 条
python pom/scripts/doc_check.py           # 本文件/迁移指南/spec 与实现是否一致
```

## 模板（templates/）

学校学位论文与中文期刊 Word 模板：`template_import.py` 抽取 → `render_docx.py` 渲染 → `template_check.py` 校验；国际期刊走 `export_tex.py`。详见 `templates/README.md`。`base.docx` 是用户模板副本，不进仓库。

## 目录

| 路径 | 内容 |
|---|---|
| `spec/pom-v0.1.md` | 规格：一个文件、七个概念、四个不变量（I1–I4 阻断，其余报告） |
| `docs/migrate-guide.md` | 旧资产迁移五步 + 已知坑 |
| `scripts/pom.py` | `migrate` / `schema` / `view` / `receipt` |
| `scripts/gate.py` | I1–I4 门禁（`--draft`、`--scan-numbers`） |
| `scripts/doctor.py` | 稿件目录体检 |
| `scripts/pipeline.py` | 全管道一键跑（`--out`、`--no-html`、`--report` 附语言报告） |
| `scripts/figcheck.py` | 图检查（`--base`） |
| `scripts/simcheck.py` | 仿真六项检查 |
| `scripts/tone-hint.py` | 语言层提示（只报不拦） |
| `scripts/tone-report.py` | 语言报告：信息密度 + 五类句式 + 声音对照（恒 0，不给分数） |
| `scripts/voice-anchor.py` | 从论文正文提取声音基线 `voice.yaml`（句长分布/标点/用词密度） |
| `scripts/pdf2txt.py` | PDF 正文 → 纯文本（`--src`、`--out`、`--min-chars`），供 voice-anchor 使用 |
| `scripts/numbers2results.py` | 正文数字候选抽取（`--out`） |
| `scripts/export_tex.py` | citations.csv → refs.bib + LaTeX 骨架（`--template`、`--title`、`--out`、`--force`）；`paper.type=course` 默认拦下，课程论文走 export_docx |
| `scripts/ledger2yaml.py` | 账本→claims 片段 |
| `scripts/help.py` | 体检/建骨架（`--dir`、`--data`） |
| `scripts/acceptance.py` | 一键验收（`--json`） |
| `scripts/bench.py` | 检查器全量基准 |
| `scripts/doc_check.py` | 文档与实现一致性 |
| `scripts/template_import.py` | 从用户上传的 .docx 抽版式规格 → `templates/<id>/template.yaml` |
| `scripts/render_docx.py` | 按 template.yaml 渲染 .docx（封面/声明/AI 表/目录域/页码/字号） |
| `scripts/template_check.py` | 校验成稿符合模板规格（页面/样式/关键词/章节） |
| `fixtures/good`、`fixtures/bad` | 合成回归：好稿 0 block，坏稿必须拦到 C1/C2/K1/R1 与未核验引用 |
| `fixtures/migrate` | 合成旧资产样例（账本 + citations.csv + 稿），用于迁移与走查测试 |
| `tests/run_smoke.py` | 自包含冒烟，不依赖 pytest、不碰真实稿 |

## 口径（不要记错）

- `gate.py` 退出码 **1 = 有硬伤**（不是崩溃）；`2` 才是环境错误。
- `figcheck`/`simcheck`/`--scan-numbers`/`tone-hint` **只报不拦**。
- 门禁只查「结构完整」，不查「引文是否支持这句话」——那要人读。
- `tone-hint` 的 CV 在短句多、条目多的稿子上会虚高（实测 2.20 vs 人类 p95 0.80），**不可当作 AI 味判据**。
- `tone-report` 只给定位与证据（信息密度 + 五类句式 + 声音对照），退出码恒 0；T11 已证段级 AUC ≈ 0.5，别把它的数字当分数。

## 这些检查管不到的事

- 正文断言是否被引文支持；
- 真实图与真实仿真的资产质量（缺资产时只在合成用例上验证过）；
- 投稿合规（highlights 字数、CRediT、AI 声明、双盲脱敏、预警名单）——计划在后续阶段补。
