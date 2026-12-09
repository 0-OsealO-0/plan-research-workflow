# 本科生论文流水线 · 教学包

给第一次用的人：**先看地图，再跑 demo，卡住查场景卡**。不要从 SKILL.md 读起。

| 文件 | 用途 | 什么时候看 |
|---|---|---|
| `map.md` | 一页 A4 流程地图：7 步 + 每步一条命令 | 开始写之前 |
| `demo.ps1` | 3 分钟跑通示例稿（合成夹具，不碰你的稿） | 装好之后立刻跑一次 |
| `scenarios.md` | 12 张场景卡：出问题先查这里 | 卡住的时候 |

## 3 分钟 demo

```powershell
cd C:\Users\30139\.skills-manager\skills\plan-research-workflow
powershell -NoProfile -ExecutionPolicy Bypass -File pom/docs/teaching/demo.ps1
```

看到 `DEMO PASS` 就说明环境是对的。它会依次跑体检、门禁、全管道，产物写到 `%TEMP%\pom-demo`。

## 首屏三问（help.py 会问）

1. 你手上有**正文**吗？有 → `help.py --dir 稿件目录`；没有 → 先用 `pom migrate` 从主张账本立骨架。
2. 稿子是**课程报告/毕设**还是**投稿**？前者走 `render_docx.py`，后者看 `export_tex.py` / 期刊 docx 模板。
3. 你卡在哪一步？对照 `scenarios.md` 的第几张卡。

## 一句话原则

门禁只拦**结构硬伤**（主张没证据、数字三处不一致、引用没核验、贡献没实验）。
它不判断"写得像不像论文"——那要人看，`replay-judge.md` 里有评审清单。
