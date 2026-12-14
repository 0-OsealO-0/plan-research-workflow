"""Render the numerical comparison as an offline report and publication assets."""
import json
from html import escape

COLORS = ["#2854d8", "#068276", "#df672c", "#764fcb", "#97345f", "#427884"]


def render(study, record, indices, curves, values, ref):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    groups, results = record["groups"], record["metrics"]
    labels = [f"G{i+1}" for i in range(len(groups))]
    fig = Figure(figsize=(11, 4.6), layout="constrained")
    FigureCanvasAgg(fig)
    ax = fig.subplots()
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e1e6f0")
    ax.set_axisbelow(True)
    if curves:
        ax.plot(indices, [values[i] for i in indices], color="#abb7ce", label="Input", lw=1)
        if ref is not None:
            ax.plot(indices, [ref[i] for i in indices], "--", color="#151f3b", label="Reference")
        for i, (width, curve) in enumerate(curves.items()):
            ax.plot(indices, curve, color=COLORS[i % len(COLORS)], label=f"G{i+1} / W={width}")
        ax.set_xlabel("Sample index")
        ax.legend(ncol=min(6, len(groups)+2), fontsize=8, frameon=False)
        ax.set_title("Centered moving average", loc="left")
    else:
        name = next(iter(results[0]))
        ax.bar(labels, [r[name]["value"] for r in results], color=COLORS)
        ax.set_title("Metric 01 / parameter groups", loc="left")
    for ext in ("png", "svg"):
        fig.savefig(study / ("figure." + ext), dpi=180)
    fig.clear()

    def safe(x):
        return escape(str(x))

    def param(g):
        return safe(json.dumps(g, ensure_ascii=False))

    p = record["project"]
    notes = (f"各窗使用相同的 {len(indices)} 个样本，索引 {indices.start} 至 {indices.stop-1}。"
             "标准差按总体计算。" + ("未提供参考列，不能判断重建准确性。" if ref is None else
             "RMSE 相对参考列计算。")) if curves else "柱状图展示第一项自定义指标。指标定义及样本选择由脚本决定。"
    if not curves:
        notes += " 第一项为 " + safe(next(iter(results[0]))) + "。"
    chart = ""
    for j, (key, metric) in enumerate(results[0].items()):
        scale = max(abs(row[key]["value"]) for row in results) or 1
        lines = []
        for i, result in enumerate(results):
            v = result[key]["value"]
            pct = abs(v) / scale * 50
            left = 50-pct if v < 0 else 50
            lines.append(f'<div class="bar"><b>{labels[i]}</b><div><i style="left:{left}%;'
                         f'width:{pct}%;background:{COLORS[i%len(COLORS)]}"></i></div>'
                         f'<span>{v:.7g}</span></div>')
        chart += f'<article><small>METRIC {j+1:02}</small><h3>{safe(key)} · {safe(metric["unit"] or "无量纲")}</h3>{"".join(lines)}</article>'
    rows = ""
    for label, group, result in zip(labels, groups, results):
        cells = "".join(f'<td>{result[k]["value"]:.9g}</td>' for k in results[0])
        rows += f'<tr><th>{label}</th><td>{param(group)}</td>{cells}</tr>'
    columns = "".join(f'<th>{safe(k)} ({safe(m["unit"] or "1")})</th>' for k,m in results[0].items())
    design = record.get("design")
    plan_box = ""
    if design:
        plan_box = f"""<article style="margin-bottom:18px"><small>科研导师　/　实验设计建议</small>
<h3>对照与固定变量</h3><p>{safe(design['control'])}</p>
<h3>指标与判断标准</h3><p>{safe(design['metric'])}</p>
<details><summary>核对建议与实际执行</summary><p>原建议窗宽 {safe(design['windows'])}</p>
<p>实际窗宽 {safe([g['window'] for g in groups])}</p><p>局限　{safe(design['limit'])}</p></details>
</article>"""
    html = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>研迹 · 多组实验</title><style>
body{{margin:0;background:#f1f4f9;color:#172940;font:15px/1.65 "Segoe UI","Microsoft YaHei",sans-serif}}
header{{background:#10213d;color:white;padding:25px 6vw}}main{{max-width:1180px;width:90%;margin:26px auto}}
article{{background:white;padding:21px;border-radius:16px;border:1px solid #dee5ef;min-width:0;overflow-wrap:anywhere}}
section{{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));margin:18px 0}}
img{{width:100%}}small,a{{color:#3157c5;font-weight:bold}}a{{margin-right:17px}}
table{{width:100%;text-align:left;border-collapse:collapse;white-space:nowrap}}td,th{{padding:11px;border-bottom:1px solid #e9edf4}}
.bar{{display:grid;grid-template-columns:38px 1fr 95px;align-items:center;gap:6px;margin:10px 0}}
.bar div{{height:13px;position:relative;background:linear-gradient(90deg,#eef2fb 49.6%,#8897ad 50%,#eef2fb 50.4%)}}
i{{position:absolute;height:100%;border-radius:3px}}span{{text-align:right;font-variant-numeric:tabular-nums}}
h1,h3,p{{margin:6px 0;overflow-wrap:anywhere}}</style>
<header>研迹　/　参数实验　 ·　{len(groups)} 组　/　{record['rows']} 行<h1>{safe(p['title'])}</h1>{safe(p['question'])}</header>
<main>{plan_box}<article><small>研究假设</small><p>{safe(p['hypothesis'])}</p>
<p>来源　{safe(record['source'])}　·　观测列 {safe(record['column'])}　·　参考列 {safe(record['reference'] or '未选择')}</p>
<img src="figure.png" alt="实验曲线或首项指标柱状图"><p>{notes}</p>
<a href="figure.png" download>PNG 图</a><a href="figure.svg" download>SVG 矢量图</a><a href="results.json" download>完整记录</a></article>
<section>{chart}</section><article><h3>参数与结果</h3>各指标独立缩放，中心线表示零。<div style="overflow:auto">
<table><tr><th>组别</th><th>参数</th>{columns}</tr>{rows}</table></div>
<p>方案来源　{safe(record.get('mentor_plan') or '手动配置')}</p><details><summary>复现信息</summary><p>{safe(record['time'])} · Python {safe(record['python'])}</p>
数据 SHA-256　{safe(record['sha256'])}<p>脚本　{safe(record.get('script_sha256','内置居中滑动平均'))}</p></details>
</article></main></html>"""
    (study / "workbench.html").write_text(html, encoding="utf-8")
