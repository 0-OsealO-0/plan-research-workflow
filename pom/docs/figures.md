# 作图：三条路，选一条并留下痕迹

论文里的图只有三种来源。这个技能不替你决定用哪个工具，但要求你**说清是哪一种**，并让检查器能验证。

| 路径 | 适合 | 命令 / 做法 | 留下什么 |
|---|---|---|---|
| **figkit（推荐默认）** | 数据曲线、散点、柱状、时间轴等能被脚本画的图 | `python pom/scripts/figkit.py run --script figures/make_x.py --data data/a.csv` | 图 + `<图>.provenance.json`（脚本、脚本/样式 sha256、matplotlib 版本、数据 sha256） |
| **手工软件** | 仿真云图（COMSOL/ANSYS）、电路（LTspice）、CAD 剖视、Origin 排版 | 导出 600 dpi TIFF/PNG 或矢量 PDF，放进 `figures/` | `paper.yaml` 里 `origin: manual` + `generator.tool` 写软件与版本 |
| **AI 生图** | 概念示意、场景渲染（**不可**冒充实测） | 任意生图工具，存进 `figures/` | `origin: generated` + `ai_note` 声明；渲染器会在图下自动加「AI 生成示意图，非实测数据」 |

## figkit 为什么是默认推荐

- **样式统一**：`pom/templates/figures/matplotlib.mplstyle` 固定 7.5 pt 字号、0.6 pt 线宽、Okabe-Ito 色盲安全配色、600 dpi、字体嵌入（`pdf.fonttype: 42`）。
- **自动留痕**：跑完就在图旁边写 provenance，`figcheck` 的「图能追到脚本 + 数据」不用手填。
- **不绑架工具**：matplotlib 没装时 `figkit run` 直接告诉你装法，并提示可以改走手工或 AI 图；不会假装成功。

## 常见问题

**Q：我的 Python 没装 matplotlib？**
`figkit run` 会提示 `python -m pip install matplotlib`；不想装就把这张图改走「手工」或「AI 生图」，在 `paper.yaml` 里把 `origin` 改成 `manual`/`generated` 并补 `ai_note`。

**Q：我用 Origin/COMSOL 出的图，`figcheck` 会不会判我没脚本？**
不会。`origin: manual` 只要求 `generator.tool`（软件+版本），不要求脚本；`origin: generated` 只要求 `ai_note`。

**Q：一张图既有 AI 底图又有我加的标注？**
把标注脚本算作生成脚本、AI 底图算作素材：`origin: generated` + `ai_note` 写「底图由 XX 生成，标注由 make_fig_annot.py 绘制」，两者都写进图注。

**Q：provenance 会不会被提交到仓库？**
会，它很小（几百字节），是「这张图怎么来的」的凭据，建议提交。
