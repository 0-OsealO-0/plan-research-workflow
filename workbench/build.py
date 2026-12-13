"""Bundle an experiment snapshot and optional pipeline reports as one offline page."""
import argparse
import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def report(path, paper):
    if not path:
        return None
    raw = read(path)
    if Path(os.path.abspath(raw["paper"])) != Path(os.path.abspath(paper)):
        raise ValueError("报告记录的论文路径不同，请为当前稿重新生成报告")
    facts = raw["findings"]
    return dict(verdict=raw["verdict"], time=raw["generated_at"], coverage=raw["coverage"],
                issues=facts["blocks"] + facts["reports"], evidence=facts.get("evidence") or {},
                reasons=raw["reasons"])


def bundle(snapshot, paper, current=None, previous=None, trials=None, metadata=None):
    src = read(snapshot)
    doc = yaml.safe_load(paper.read_text(encoding="utf-8-sig"))
    if str(doc["paper"]["id"]) != src["project"]:
        raise ValueError("快照与论文项目 ID 不同")
    data = {k: src[k] for k in ("project", "timestamp", "results", "before", "changes",
                                "seed", "files", "entry", "python")}
    data.update(title=doc["paper"]["title"],
                names={str(r["id"]): r["name"] for r in doc["results"]},
                claims={str(c["id"]): c["text"] for c in doc.get("claims") or []},
                reports=[report(current, paper), report(previous, paper)], trials=[])
    if trials:
        with trials.open(encoding="utf-8-sig") as stream:
            data["trials"] = [[int(r["seed"]), float(r["rmse5"]), float(r["rmse11"])]
                              for r in csv.DictReader(stream)]
        data.update(question="平均窗越长，重建波形就越准确吗？",
                    hypothesis="若需保留 80 Hz 分量，5 点窗的平均重建误差低于 11 点窗。")
    if metadata:
        data.update(metadata, template=True)
    page = (HERE / "index.html").read_text(encoding="utf-8-sig")
    return page.replace("__STUDY__", json.dumps(data, ensure_ascii=False,
                                                 allow_nan=False).replace("<", "\\u003c"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo", type=Path, help="复跑仓库内的降噪示例，使用全新目录")
    group.add_argument("--study", type=Path, help="已有降噪示例输出目录")
    group.add_argument("--snapshot", type=Path)
    for flag in ("paper", "current", "previous", "out"):
        p.add_argument("--" + flag, type=Path)
    a = p.parse_args()
    root = a.demo or a.study
    if root and any((a.paper, a.current, a.previous)):
        p.error("--demo 和 --study 自动定位文件，不能额外传入论文或报告")
    if a.demo:
        subprocess.run([sys.executable, "-X", "utf8", HERE.parent / "examples/denoise/run.py",
                        a.demo], check=True)
    if root:
        folder = root / "11"
        html = bundle(folder / "run/snapshot.json", folder / "paper.yaml",
                      folder / "review/report.json", folder / "stale/report.json", root / "trials.csv")
    else:
        if not a.paper:
            p.error("--snapshot 需要 --paper")
        html = bundle(a.snapshot, a.paper, a.current, a.previous)
    out = a.out or (root or a.snapshot.parent) / "workbench.html"
    with out.open("x", encoding="utf-8") as stream:
        stream.write(html)
    print(os.path.abspath(out))


if __name__ == "__main__":
    main()
