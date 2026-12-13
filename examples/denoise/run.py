"""Build a new study directory. Never overwrite an existing study."""
import argparse
import csv
import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
from statistics import mean, stdev

import yaml
import filter_signal as f

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1] / "pom/scripts"
NAMES = ["平均均方根误差", "残余噪声幅度", "纯信号失真", "高频幅度保留率", "原始噪声幅度"]
EXPECTED = {5: [0.239481, 0.224421, 0.083144, 76.485339, 0.50251],
            11: [0.341644, 0.151391, 0.306141, 13.456867, 0.50251]}


def tool(name, *args, code=0):
    p = subprocess.run([sys.executable, "-X", "utf8", TOOLS / name, *args],
                       capture_output=True, encoding="utf-8")
    if p.returncode != code:
        raise RuntimeError(p.stdout + p.stderr)


def read(path):
    return json.loads(path.read_bytes())


def manuscript(folder, width):
    source = {}
    for field, name in [("file", "width.txt"), ("script", "filter_signal.py"), ("metrics", "metrics.json")]:
        source[field] = name
        key = "sha256" if field == "file" else field + "_sha256"
        if (folder / name).exists():
            source[key] = hashlib.sha256((folder / name).read_bytes()).hexdigest()
    claims, results, sentences = [], [], []
    for i, (name, value) in enumerate(zip(NAMES, EXPECTED[width]), 1):
        rid = f"R{i}"
        unit = "%" if i == 4 else ""
        text = f"{name}为 {value}{unit}。"
        sentences.append(text)
        claims.append(dict(id=f"C{i}", text=text, support="experiment", status="resolved",
                           falsifiable=True, evidence=dict(results=[rid], citations=[], sections=["§2"])))
        results.append(dict(id=rid, name=name, value=value, unit=unit, source=source.copy(),
                            locations=["§2", "图1"] if i <= 3 else ["§2"]))
    doc = dict(version=0.1, paper=dict(id="moving-average", title="滑动平均的降噪代价",
               type="experimental", language="zh"), claims=claims, results=results,
               contributions=[dict(id="K1", text="量化误差与失真", claims=[c["id"] for c in claims])],
               citations=[], simulation=[], redteam=[])
    (folder / "paper.yaml").write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf-8")
    draft = f"""# 滑动平均的降噪代价

## 1 方法
以 1000 Hz 采样叠加 10 Hz 和 80 Hz 正弦，幅度分别为 1 和 0.5。对每段两秒信号添加标准差 0.5 的高斯白噪声。
使用 {width} 点居中平均，舍弃首尾各五点，按种子 42 至 71 重复。对各次的误差、残余噪声及无噪声失真分别求 RMS 再取均值。高频分量按滤波器频响计算。

## 2 结果
{''.join(sentences)}

## 3 局限
此为合成信号的离线实验。滤波需要未来样本，结果不能直接用于评价实时延迟。
"""
    (folder / "draft.md").write_text(draft, encoding="utf-8")


def pipeline(folder, report, code):
    tool("pipeline.py", folder / "paper.yaml", "--draft", folder / "draft.md",
         "--mode", "release", "--evidence", "--out", folder / report, code=code)
    return read(folder / report / "report.json")


def plot(root, pairs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), width_ratios=[1.4, 1, 1], layout="constrained")
    fig.patch.set_facecolor("#fbfaf6")
    for ax, title in zip(axes, ["A   Waveform  /  seed 42", "B   Mean RMS by component", "C   Paired RMSE change"]):
        ax.set_facecolor("#fbfaf6")
        ax.set_title(title, loc="left", weight="bold", pad=14)
        ax.spines[["right", "top"]].set_visible(False)
        ax.grid(axis="y", color="#e1e1d9")
        ax.set_axisbelow(True)
    for j, (width, color) in enumerate([(5, "#00766e"), (11, "#d05b2b")]):
        _, curve, clean = f.trial(width, 42)
        if j == 0:
            axes[0].plot(range(5, 105), clean[:100], "--", color="#263548", label="Clean")
        axes[0].plot(range(5, 105), curve[:100], color=color, label=f"{width} pt")
        axes[1].bar([i + (j-.5)*.36 for i in range(3)], EXPECTED[width][:3], width=.36, color=color)
    axes[0].legend(ncol=3, fontsize=8, frameon=False, loc="lower left")
    axes[0].set(xlabel="Time (ms)", ylim=(-2.3, 2))
    axes[1].set_xticks(range(3), ["Total", "Noise", "Distortion"])
    axes[2].scatter(range(1, 31), pairs, color="#00766e", s=18)
    axes[2].axhline(mean(pairs), color="#d05b2b", linestyle="--")
    axes[2].set(xlabel="Trial", ylabel="11 pt minus 5 pt", ylim=(0, max(pairs)*1.15))
    fig.savefig(root / "figure.png", dpi=160)
    plt.close(fig)


def main(root):
    root.mkdir(parents=True)
    for width in (5, 11):
        folder = root / str(width)
        folder.mkdir()
        shutil.copyfile(HERE / "filter_signal.py", folder / "filter_signal.py")
        (folder / "width.txt").write_bytes(str(width).encode())
        if width == 5:
            manuscript(folder, 5)
        else:
            for name in ("paper.yaml", "draft.md"):
                shutil.copyfile(root / "5" / name, folder / name)
        baseline = ["--baseline", root / "5/run/snapshot.json"] if width == 11 else []
        tool("experiment.py", folder / "paper.yaml", "--run", "filter_signal.py",
             "--input", "width.txt", "--seed", "42", "--out", folder / "run", *baseline,
             code=int(width == 11))
        shutil.copyfile(folder / "run/metrics.json", folder / "metrics.json")
        observed = read(folder / "metrics.json")
        for i, value in enumerate(EXPECTED[width], 1):
            if observed[f"R{i}"]["value"] != value:
                raise ValueError("偏离固定基线，停止生成新稿")
        if width == 11:
            stale = pipeline(folder, "stale", 1)
            if not any(x[1] == "evidence" for x in stale["findings"]["blocks"]):
                raise ValueError("未阻断失效证据")
            changes = read(folder / "run/snapshot.json")["changes"]
            if [x["id"] for x in changes] != ["R1", "R2", "R3", "R4"]:
                raise ValueError("影响范围错误")
        manuscript(folder, width)
        pipeline(folder, "review", 0)
    pairs = []
    with (root / "trials.csv").open("w", encoding="utf-8", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(["seed", "rmse5", "rmse11", "difference"])
        for seed in range(42, 72):
            a, b = [f.trial(w, seed)[0][0] for w in (5, 11)]
            pairs.append(b-a)
            out.writerow([seed, a, b, b-a])
    margin = 2.04523 * stdev(pairs) / math.sqrt(len(pairs))
    if not all(x > 0 for x in pairs):
        raise ValueError("配对方向偏离预期")
    plot(root, pairs)
    text = (HERE / "study.md").read_text(encoding="utf-8")
    interval = f"[{mean(pairs)-margin:.6f}, {mean(pairs)+margin:.6f}]"
    if interval not in text:
        raise ValueError("区间与研究报告不同")
    (root / "study.md").write_text(text, encoding="utf-8")
    print(f"mean={mean(pairs):.6f}, CI=[{mean(pairs)-margin:.6f}, {mean(pairs)+margin:.6f}], "
          f"positive={sum(x > 0 for x in pairs)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output.resolve())
