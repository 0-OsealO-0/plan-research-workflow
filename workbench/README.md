# 研迹 · 本地科研工作台

## V0.5 首次体验

解压整个 Windows 便携包后打开 ResearchLab.exe，或从源码运行 desktop.cmd。点左侧「一键体验」，无需填写内容或启用模型。每次创建独立的本地示例项目，打开新报告。浏览器未自动打开时双击对应的实验记录。

1. 在「实验分析」点 5 点窗，再切换 RMSE 与输出标准差，观察最小值属于哪一组。移动鼠标或拖动滑块，比较同一位置的输入、参考和输出。
2. 点「追踪这组数据」查看文件、方法、参数和指标。路径表示计算关系，不代表研究假设已经成立。切到「参数与导出」获取原始精度结果。携带报告时保留整个 study 目录。分析页可切换深浅色；超过 2500 个采样点时波形抽样显示，统计仍用完整公共区间。
3. 打开「科研导师 / 方案库」，点击「向导师提问」。预览包括当前项目、选择的有效方案、最近两轮同版本对话及问题。确认后发送至 DSH。当前项目下 dialogue 目录保存明文问答，项目文字变更后只展示与当前内容一致的版本。请独立验证建议。
4. 主界面显示已保存的方案数、完成实验数及实验审查次数。旧版实验页面不自动改写。深色模式目前仅支持 V0.5 新生成的多组实验报告。

验证入口为 workbench/check_tour.py 和 workbench/check_lens.py，后者需要传入体验报告路径、Playwright 与 Edge。

## V0.4 科研导师和便携版

进入项目后点击左侧「科研导师 / 方案库」。三档基础对应不同的本地起步提示。点击「预览 DSH 任务」，核实研究问题、标题、假设与所选水平后再发送。接入 DSH 的外部依赖见下文。不联网也能读取本地指南和历史方案。

每份计划独立保存在项目的 plans 目录。学习步骤、对照、指标和局限是模型建议，请核对采样条件和判断标准。只有适合等间隔时序数据的方案才应含窗宽。导入只允许 2 到 8 个不同正奇数，必须含 1 点基线，最大 999。项目文字变更后旧方案仅供查阅。确认建议后还需选择表格、观测列和单位，再手动启动。实验报告会记录建议及实际参数。通用课题只生成学习和实验计划，不自动编写或执行模型代码。

Windows x64 便携包请完整解压后启动 ResearchLab.exe。无需另装 Python。模型连接仍依赖本机 DSH、Node 和个人协作技能。自定义脚本使用随包的 Python 环境，不含任意第三方库。

构建者使用可信的 Windows CPython 3.12 x64 环境，安装 portable.py 列出的依赖及 .NET Framework 编译器后运行 `python workbench/portable.py ../ResearchLab04`，目标目录必须不存在。运行 `python workbench/check_mentor.py` 可离线测试方案导入。

## V0.3 自定义实验

在桌面端保存项目，点「自定义实验」。可用 [示例数据](signal.csv) 试跑。导入 UTF-8 CSV 或 XLSX 第一张工作表。XLSX 需安装 openpyxl。首行是唯一列名，以下每行是一个样本。选中 observed 和 clean，单位填 V，参数填 `1,3,5,7,11`。示例为 160 点双频信号加合成高斯噪声，仅用于演示。

- 默认使用居中平均，宽度按采样点输入。1 表示不平滑。按最大窗两侧统一裁剪，逐组比较均值、总体标准差和相对参考列的 RMSE。没有参考列时省略 RMSE。自行确认等间隔、同一单位和行对齐，程序不推断时间单位。
- 仅支持有限数值，缺失、日期对象、公式、重复列名会导致导入或运行失败。请在 Excel 中先将需要的公式结果粘贴为数值。原始表整体保存在项目目录，包含未选中的列，请注意隐私。
- 自定义模式选择 [example_script.py](example_script.py)，使用相同的两列，输入 `[{"scale":0.8},{"scale":1},{"scale":1.1}]`。每组在独立目录运行相同的脚本副本，当前目录提供 UTF-8 的 data.csv（value 和可选 reference）及 params.json（当前参数对象）。最多 24 组，单组限时 60 秒。脚本以当前用户权限运行，目录不构成沙箱。只运行自己审阅并信任的单文件脚本。
- 标准输出只写一个 JSON 对象，例如 `{"RMSE":{"value":0.17,"unit":"V"}}`。日志写标准错误。每组指标名、单位必须一致。各组独立绘制指标条，PNG 和 SVG 主图展示内置波形或自定义首项指标。不同运行的记录分别保存。
- 双击历史记录打开报告。study 目录下的 workbench.html、figure.png、figure.svg、results.json 应一同保留。原始数据、脚本摘要和参数保存在本地。可从已完成的实验发起 DSH 审查，确认前会列出具体任务。参数与指标也可能包含隐私，请核对。实验对比不会自动写入论文。
- 运行 `python workbench/test_series.py` 进行离线计算和导入测试。

## 桌面端

Windows 双击 `desktop.cmd`，或在仓库根目录运行 `python workbench/desktop.py`。需要带 Tk 的 Python 3.10+、PyYAML 和 Matplotlib。项目目录为用户主目录下的 `Documents/ResearchLab/projects`。

1. 新建项目并填写标题、研究问题和假设，或点击“填入示例”。保存后可以切换项目。
2. 点击“降噪示例”。每次创建独立目录，保存当时的项目文字、实验快照和门禁。该按钮只运行仓库内固定模板。需要自己的数据或脚本时，选择「自定义实验」。
3. 选中历史记录，打开工作台查看图表。浏览器里的假设编辑仅作本地笔记，不会写回桌面项目。桌面端的保存也不会修改历史快照。
4. 点击“DSH 审查”预览本次材料。确认后通过本机 dsh-collaborator 的桌面认证发送运行时的问题、假设、指标及本地复算结果。需要 Windows、Node、已配置的 DSH 和 `~/.codex/skills/dsh-collaborator/scripts/relay.py`。DSH 可能调用远程服务。缺少这些依赖时仍可运行本地实验。
5. “查看审查历史”按时间倒序显示每份回复、耗时和字符数。回复仅供复核，不会改写论文或门禁结论。项目文件和协作任务以明文保存在本机，敏感数据请勿直接提交。

开发验收可运行 `python workbench/check_desktop.py`，需要可用的图形环境，测试使用临时目录，不发送模型请求。

## 离线单页

用 Python 3.10+ 和 PyYAML 生成离线单页。降噪演示另需 Matplotlib。在仓库根目录使用以下命令。无需启动服务器。

- Windows 双击本目录的 `demo.cmd`，会复跑仓库中的合成实验，在用户文档下创建新的时间戳目录并打开工作台。
- 跨平台复跑用 `python workbench/build.py --demo study-next`。运行结束后打开 `study-next/workbench.html`。
- 已有降噪示例目录用 `python workbench/build.py --study denoise-output`。输出文件已存在时，用 `--out new.html` 指定新文件名。
- 其他项目可以使用下面的命令导入 experiment.py 快照和 paper.yaml。两个门禁报告都是可选项，必须来自相同论文路径。无逐次试验数据时只显示快照对比表。

```sh
python workbench/build.py --snapshot project/v2/snapshot.json --paper project/paper.yaml --current project/review/report.json --previous project/stale/report.json --out project/lab.html
```

页面只读展示报告。判断报告是否对应当前内容时，还需核对生成时间与文件摘要。同一路径的论文可能已被更新。证据追踪上半部分展示当前论文与两版关联位置，下半部分展示所选门禁记录。共享来源不等于每个关联指标都变化。

问题与假设只写入浏览器本地存储，按项目和快照时间区分。移动 HTML、清理浏览器记录、使用隐私模式可能丢失修改。修改假设不会更新论文或执行核验。请保存重要笔记。页面内嵌研究材料，分享前检查内容。

智能协作可下载任务 JSON，审阅后再交给 Codex 的 dsh-collaborator。下载动作不会调用模型。界面不执行任意项目脚本，也不保存模型凭据。

可选浏览器验收需要 Playwright Python 包和 Edge。运行 `python workbench/check_ui.py study-next/workbench.html`，在隔离的临时浏览器配置中测试两个宽度。
