# 12 张场景卡

每张卡：**症状 → 一句话原因 → 怎么办 → 通过标准**。查不到就贴 `doctor.py` 输出。

## 卡 1：我只有一篇正文，没有主张账本
- 原因：`pom migrate` 需要账本；没有就只能手写骨架。
- 做法：写 `paper.yaml`，`contributions` 至少 1 条、`claims` 至少 3 条；`python pom/scripts/pom.py schema paper.yaml` 校验。
- 通过：`schema` 无报错，`gate.py` 能跑起来（哪怕有 block）。

## 卡 2：门禁报 I2「数字与结果表不一致」
- 原因：同一数字在摘要/表/正文出现多个值。
- 做法：`gate.py --scan-numbers` 看候选；把唯一真值写进 `results`，正文与图表都引用它。
- 通过：I2 消失。

## 卡 3：门禁报 I3「贡献没有实验支撑」
- 原因：`contributions[].claims` 指向的主张没有对应 `experiments`。
- 做法：补实验，或把该贡献降级成"设计目标"（`support: design_assumption`）。
- 通过：I3 消失。

## 卡 4：门禁报 I4「引用未核验」
- 原因：`citations.csv` 里 `verified_by` 为空。
- 做法：逐条查 DOI/页码，人工填 `verified_by` 与 `verified_on`；查不到就删条目，别模糊转述。
- 通过：I4 消失。

## 卡 5：图检查报 F9/F10（字号/线宽）
- 原因：图里最小字号 <7 pt 或线宽 <0.5 pt。
- 做法：改出图脚本的 `fontsize`/`linewidth` 后重出图；阈值可在 `paper.yaml: figure_spec` 覆盖，但**不建议放宽**。
- 通过：figcheck 0 block。

## 卡 6：摘要超字数 / 关键词超 5 个
- 原因：模板规则限制（学校或期刊）。
- 做法：`render_docx.py` 会按模板规则报；改摘要，不要改规则。
- 通过：渲染时无超限告警。

## 卡 7：要投中文期刊，但没有 docx 模板
- 原因：多数中文期刊只给投稿须知，不给可渲染模板。
- 做法：接受降级——用 `compliance.py` 做规范检查（字数、图表数、参考文献格式），版式手工套期刊 Word 范文。
- 通过：compliance 报告逐条确认；`template_check` 不适用时明确写"未渲染"。

## 卡 8：模板导入失败（.docx）
- 原因：模板里样式名不规范（正文叫"正文文本 1"之类）。
- 做法：`template_import.py --docx 模板.docx` 看它识别到哪些角色；缺的角色手工在 `template.yaml` 补 `roles:`。
- 通过：`template_check.py --docx 输出.docx` 逐项 PASS。

## 卡 9：英文摘要要 bilingual
- 原因：学校模板常要求中英文摘要成对。
- 做法：`paper.yaml` 里 `abstract_zh`/`abstract_en` 都填；渲染器按模板顺序排。
- 通过：渲染稿里两段都在、字数各自达标。

## 卡 10：Word 里目录是空的
- 原因：TOC 是域，python-docx 只能插入域，不能算页码。
- 做法：打开 Word 后 Ctrl+A → F9 更新域；或打印预览触发。
- 通过：目录显示页码。

## 卡 11：参考文献格式不对（GB/T 7714）
- 原因：`citations.csv` 缺字段（卷期、页码、出版地）。
- 做法：补齐字段后跑 `export_docx.py`/`export_tex.py` 重新生成；中文文献注意作者分隔符。
- 通过：抽查 3 条与期刊要求一致。

## 卡 12：要交复现包
- 原因：审稿人或答辩要求"能重跑"。
- 做法：`repro_init.py --dir 稿dir` 生成 `repro/`（env、seed、run 脚本、manifest），把数据与脚本放进去。
- 通过：`repro/README.md` 写的命令能在干净环境跑通一次。

## 还是不行

把这三样贴出来：`doctor.py 输出`、`gate.py 输出`、出错那条命令的完整报错。不要只贴最后一行。
