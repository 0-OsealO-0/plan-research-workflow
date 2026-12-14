"""Render the numerical comparison as an offline report and publication assets."""
import base64
import json
from pathlib import Path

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

    samples = list(indices[::max(1, (len(indices)+2499)//2500)]) if curves else []
    if samples and samples[-1] != indices[-1]:
        samples.append(indices[-1])
    assets = {ext: base64.b64encode((study / ("figure." + ext)).read_bytes()).decode("ascii")
              for ext in ("png", "svg")}
    data = dict(record, assets=assets, state="完成", x=samples, input=[values[i] for i in samples],
                ref=[ref[i] for i in samples] if ref is not None else None,
                curves=[[curve[i-indices.start] for i in samples] for curve in curves.values()])
    template = Path(__file__).with_name("lens.html").read_text(encoding="utf-8-sig")
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    (study / "workbench.html").write_text(template.replace("__SERIES__", payload), encoding="utf-8")
