# POM v0.1（Paper Object Model）规格

目标：论文的所有“机器可检查的事实”只存在一个 YAML 文件里，正文、表格、图、门禁都是它的视图。
**一个文件、七个概念、四个不变量。** 超过这个规模的字段不进 v0.1。

## 文件

`paper.yaml`，UTF-8，放在稿件目录根部。字段未知时写 `null` 或空数组，**不许省略键**（省略会被当成“没检查”，空值会被当成“检查过，是空的”，两者不同）。

## 顶层

```yaml
version: 0.1
paper:
  id: evtol-trust          # 稳定短 id
  title: 无人客舱中的信任设计：以环境节律替代信息呈现
  type: design             # design | experimental | review | theory
  venue: null              # 目标期刊/会议
  language: zh
  deadline: null
meta:
  updated: 2026-12-09
  updated_by: lead
```

## claims —— 主张（论文的原子单位）

```yaml
claims:
  - id: C1
    text: 无人客舱的核心问题从“信息不足”转为“身体缺席”
    support: literature        # literature | derivation | assumption | hypothesis | analogy | walkthrough | author
    evidence:
      citations: ["15", "16", "22", "24"]   # 指向 citations[].id
      sections: ["§2"]
      results: []                             # 指向 results[].id
    falsifiable: true          # 有没有可推翻它的观察
    status: resolved           # open | resolved | dropped | weakened
    disposition: 已收窄为“现有研究集中在可用层”
```

规则（gate 检查）：

- I1：`support != assumption/author` 时 `evidence.citations + evidence.results + evidence.sections` 非空；`support in (assumption, author)` 时 `falsifiable` 必须显式写出（true/false），false 的必须出现在 `redteam` 或 `disposition` 里。
- I3：每个在 `contributions` 里引用的 claim 必须存在；没被任何 contribution 引用的 claim 标记为 `orphan`（报告，不阻断）。

## contributions —— 贡献（审稿人先看的东西）

```yaml
contributions:
  - id: K1
    text: 提出以环境节律替代信息显示的客舱信任设计框架
    claims: [C1, C4, C9]      # 这条贡献靠哪些主张撑
    evidence: [F1, R1]        # 图/结果支撑（design 论文可以只给 F）
```

规则：I3 每条 contribution 至少 1 个 claim；claim 引用的 id 必须存在。

## results —— 数字（唯一事实源）

```yaml
results:
  - id: R1
    name: 场景时长
    value: 12
    unit: min
    source: {script: null, file: null, sha256: null}
    locations: [abstract, §2, §5]   # 出现位置，I2 用来核对
```

规则 I2：`locations` 里每个位置都要能在正文找到该 `value`（允许写法差异：`12 分钟`/`12 min`/`12分钟`）；找不到 = 不一致，阻断导出。

## figures —— 图（可追溯）

```yaml
figures:
  - id: F1
    file: fig1_framework.pdf
    generator: {script: null, data: null}
    caption: 图 1 环境节律—信任路径
    caption_claim: C9         # 图注在支持哪条主张，可为 null
    checked: {vector: true, font_embedded: null, colorblind: null}
```

规则（W3 由 `figcheck.py` 实现，v0.1 只记字段）。

## citations —— 文献（与 citations.csv 同构，不重复存）

```yaml
citations:
  - id: "15"
    doi_or_url: 10.xxxx/xxxx
    verified_by: lead (DOI/catalog 解析)   # 空字符串 = 未核验
    supports: 界面参数影响情绪满意度
```

规则 I4：正文 `[n]` 引用必须命中 `citations[].id` 且 `verified_by` 非空；`supports` 为空的记为 `no_support_note`（报告）。

## figures —— 图

```yaml
figures:
  - id: F1
    file: figures/flow.pdf          # 相对 paper.yaml 所在目录
    caption: 图 1  任务流程
    caption_claim: C3               # 这张图支撑哪条主张（可空）
    generator: {script: fig/fig1.py, data: results.json}
```

规则（`figcheck.py`）：F1 文件存在、F2 矢量格式（pdf/svg/eps，栅格需 600dpi）、F3 PNG ≥300dpi（读 pHYs）、
F4 caption 非空、F5 `caption_claim` 指向存在的主张（空值默认 report，`--strict-claims` 时为 block）、F6 生成脚本可追溯（脚本存在且正文提到图名，只报告）、**F7 PDF 字体嵌入**（检出
`/BaseFont` 但无 `/FontFile*` 时报告，防投稿系统换字体）。

## simulation —— 仿真与建模（工科专用）

```yaml
simulation: []
# - id: S1
#   solver: {name: COMSOL, version: "6.2"}
#   model: {file: model.mph, units: m}
#   mesh: {elements: 120000, independence: 已做网格无关性（3 级）}
#   bc: [inlet 质量流 0.02 kg/s, 壁面 no-slip]
#   convergence: {criterion: 残差 <1e-4, achieved: true}
#   params_source: [材料参数来自 [12], 几何来自图纸 A-03]
#   validation: [与 [18] 实验对比偏差 8%]
#   repro: {script: run_case.sh, env: env.lock}
```

规则（W5 由 `simcheck.py`）: 每个仿真至少给 solver.version、mesh.independence、bc、convergence、params_source；缺项列 `unknown`，**不阻断导出**。S3 按求解器给模板提示（COMSOL/ANSYS/ABAQUS/MATLAB/Simulink/OpenFOAM/Python），模板只提示字段，不参与判定。

## 工具链与退出码（实现对应）

| 入口 | 作用 | 退出码 |
|---|---|---|
| `doctor.py <dir>` | 迁移体检 + 下一条命令 | 0 可迁 / 1 硬伤 / 2 输入错 |
| `pom.py migrate` | 旧资产 → `paper.yaml` | 0 / 2 |
| `pom.py schema` | 结构校验（必填键、id 唯一、贡献挂主张） | 0 / 1 |
| `gate.py` | I1–I4（block）+ scan-numbers（report） | 0 / 1 / 2 |
| `figcheck.py` | F1–F7 | 0 / 1 / 2 |
| `simcheck.py` | S0–S3（只报告） | 0 / 2 |
| `tone-hint.py` | 语言弱提示（恒 0） | 0 / 2 |
| `pipeline.py` | 串全链 + `report.md/html` + receipt；`--strict-claims` 把图-主张缺失升为 block | 0 / 1 / 2 |

`report.md` 固定含「未通过项与修复命令」一节，可原样复制执行。

## redteam —— 红队问题（可选的第二视图）

```yaml
redteam:
  - id: R1
    severity: fatal          # fatal | major | minor
    issue: 核心主张不可证伪
    claims: [C4, C6]
    status: resolved         # open | resolved | accepted
```

## voice —— 语言层（降级后只存口径）

```yaml
voice:
  hints_off: false          # 用户可关
  metrics: {sent_len_cv: null, digit_density: null}
  human_percentiles: {sent_len_cv: [0.42, 0.56, 0.71], digit_density: [13.2, 27.7, 41.0]}
```

注意：`voice` 只用于“提示”，任何检查**不得据此阻断导出**（T10/T11 已证伪门禁假设）。

## 与旧资产的映射

| 旧 | 新 |
|---|---|
| `主张账本.md` 表格 | `claims[]` + `redteam[]` |
| `citations.csv` | `citations[]`（id 字符串化） |
| `§4 参数表` 数字 | `results[]` |
| `图/表编号` | `figures[]` |

## 版本策略

- 0.1（本版）：I1–I4 门禁 + F1–F7 / S0–S3 检查器（W3/W5 提前落地）；字段只增不改。
- 0.2：`figures.checked` 由 figcheck 自动填；`results.locations` 由扫描器自动发现。
- 1.0：`simulation` 四模板定稿（当前已有提示级模板，未定稿）。


