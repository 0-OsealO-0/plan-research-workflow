# 研迹 · 本地科研工作台

## V0.2 桌面端

Windows 双击 `desktop.cmd`，或在仓库根目录运行 `python workbench/desktop.py`。需要带 Tk 的 Python 3.10+、PyYAML 和 Matplotlib。项目目录为用户主目录下的 `Documents/ResearchLab/projects`。

1. 新建项目并填写标题、研究问题和假设，或点击“填入示例”。保存后可以切换项目。
2. 点击“运行降噪示例”。每次创建独立目录，保存当时的项目文字、实验快照和门禁。实验只运行仓库内固定模板，项目文字不会生成代码或改变参数。与降噪无关的项目可以先记录问题，暂不支持导入自定义执行入口。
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
