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
- 参考文献未接入 `citations.csv` 自动排版（GB/T 7714 数字制），当前只渲染正文里的 `[n]` 文本。
- 图/表/公式尚未渲染（figcheck 管的是资产与题注，不是版面）。
- 中文期刊的「摘要字数上限、关键词个数、图表序号格式」等硬约束，靠 `template_check.py` 的 rules 扩展，当前只查关键词个数与章节齐全。

## 校验口径

`template_check.py` 只证明「版式规格与结构件到位」，不证明内容合格；
`pipeline.py` 的 gate 管主张/数字/引用，两者互不替代。
