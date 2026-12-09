# 模板库（templates/）

一个模板 = 一份 `template.yaml`（机器可读规格）+ 渲染入口。规格只能从真实模板抽或从期刊官方说明抄，**不凭印象写**。

## 三类模板

| 类型 | 例子 | 怎么来 | 渲染器 |
|---|---|---|---|
| 学校学位论文（docx） | `seu-thesis-2025` | 用户上传学校模板 → `template_import.py` | `render_docx.py` |
| 中文期刊（docx） | 各学报 Word 模板 | 同上（学报官网下载模板） | `render_docx.py` |
| 国际期刊（LaTeX） | IEEEtran / Elsevier elsarticle | 已内置在 `export_tex.py` 的 `--template` | `export_tex.py` 导出 tex，外部编译 |

## 用户自己上传模板（三步）

```bash
python pom/scripts/template_import.py --docx 学校模板.docx --id seu-thesis-2025 \
    --label "东南大学本科毕业论文（设计）" --out pom/templates/seu-thesis-2025
python pom/scripts/render_docx.py --draft draft.md --template pom/templates/seu-thesis-2025 --out out/论文.docx
python pom/scripts/template_check.py --template pom/templates/seu-thesis-2025 --docx out/论文.docx
```

`base.docx` 是用户模板的副本，**不要提交进公开仓库**（`.gitignore` 已挡 `templates/*/base.docx`）；
仓库里只保留抽出来的 `template.yaml`。

## 抽得出 / 抽不出

抽得出：页面尺寸与页边距；Normal / Heading 1–3 / Title / 参考文献正文 / 题注的字号、字体（含 eastAsia）、加粗、对齐、行距、首行缩进、段前后；模板里出现过的必需章节（声明、摘要、ABSTRACT、目录、参考文献、致谢、附录）。

抽不出（`template.yaml` 里留 `null`，渲染时用 body 兜底并在报告里写 WARN）：
图注字体与图宽、表格线型、页眉文字、脚注格式、公式编号、多级编号列表的编号样式。
这些要么来自学校说明书（人读后补进 `rules`），要么留给 Word 后期。

## 已知限制（当前 slice）

- 目录是 `TOC` 域，打开 Word 后需右键「更新域」；页码已按页脚 `PAGE` 域生成。
- 参考文献已接 `citations.csv`：`render_docx.py --citations` 按正文引用顺序出 GB/T 7714 数字制条目，未被引用的不入表；不传该开关时只渲染正文里的 `[n]` 文本。
- 封面与目录由 `rules.cover` / `rules.toc` 决定（`aas` 两项为 false，期刊稿默认不出封面目录）；`render_docx.py --cover 0|1` 只覆盖封面，不动目录。
- 图/表/公式尚未渲染（figcheck 管的是资产与题注，不是版面）。
- 摘要字数：`template_check.py` 从「摘要」段起向后累积数汉字，只查声明了 `abstract_range` / `abstract_max_chars` 的期刊（现为 `aas` 上限 200 字）；关键词个数与章节齐全照旧查。

## 校验口径

`template_check.py` 只证明「版式规格与结构件到位」，不证明内容合格；
`pipeline.py` 的 gate 管主张/数字/引用，两者互不替代。

## 已入册模板

| id | 刊/用途 | 来源 | 状态 |
|---|---|---|---|
| `seu-thesis-2025` | 东南大学本科毕业论文 | 学校模板 docx（本地） | 抽取+渲染+自检 PASS 18/18 |
| `aas` | 自动化学报（中文） | aas.net.cn 官方 Word 模板（for paper in Chinese1204.doc，转 docx） | 抽取+自检 PASS 15/15；摘要上限 200 字、关键词 3–5 |
| `jme` | 机械工程学报（中文） | 机械工程学报中文版模板（mlvc.nuaa.edu.cn 转载，.doc 转 docx） | 抽取+自检 12/13；样板自身 6 关键词超上限，属样板问题不是抽取错误。`rules.cover`/`rules.toc` 已按期刊口径置 false（无封面目录），无需再传 `--cover 0` |
| `aes`（二手规格） | 电子学报 | textira 二手版式说明 | 不可渲染；成稿核对：双栏、A4、8000–15000 汉字、盲审。2 栏样例 PASS 7/7，1 栏样例被拦 |
| `jsc`（二手规格） | 计算机学报 | 同上 | 不可渲染；双栏、8000–12000 汉字、盲审 |

待取（不对着印象编）：
- 电子学报 / 计算机学报：官方「下载中心」需登录或 JS 渲染，未取到原件；先用二手规格兜底，**投稿前必须换回官方模板**。
取到后按同一流程 `template_import.py --kind journal` 入册。

## 期刊硬约束的抽法与局限

能从模板正文抽的：摘要字数（「不超过 200 字」「300~500 字」）、关键词个数（「3~5 个」）。
抽不到、留在 `rules` 之外的：图注字号与线宽、三线表线型、公式编号、页眉页码、参考文献条目格式。
`template_check.py` 只查抽得到的项；查不到的项不要假装查了。

## submission：投稿合规的严重级

每个模板可带 `template.submission`，`compliance.py --template` 按它决定 block 还是 report：

```yaml
submission:
  profile: generic-zh        # generic-zh / elsevier / ieee，其余项可逐条覆盖
  authors_contribution: required   # required=block, optional=report, off=不查
  funding: required
  data_availability: required
  ai_statement: required
  highlights: off
```

阈值仍取 `rules.abstract_max_chars`、`rules.keywords_range`。没有 `profile` 的模板按 `off` 处理，不猜。
