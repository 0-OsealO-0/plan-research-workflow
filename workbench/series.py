"""Paired parameter sweeps over numeric CSV/XLSX columns."""
import csv
import hashlib
import json
import math
import platform
import statistics
from datetime import datetime
from io import BytesIO, StringIO
from pathlib import Path

import projects as lab


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    raw = path.read_bytes()
    suffix = path.suffix.lower()
    if suffix == ".csv":
        table = list(csv.reader(StringIO(raw.decode("utf-8-sig")), strict=True))
    elif suffix == ".xlsx":
        import openpyxl
        book = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=False)
        try:
            table = list(book.worksheets[0].values)
        finally:
            book.close()
    else:
        raise ValueError("仅支持 UTF-8 CSV 或 XLSX")
    if len(table) < 2:
        raise ValueError("需要表头和至少一行数据")
    names = [str(x or "").strip() for x in table[0]]
    if not all(names) or len(set(names)) != len(names):
        raise ValueError("表头不能为空或重复")
    if any(len(r) != len(names) for r in table[1:]):
        raise ValueError("各行列数必须一致")
    return raw, names, table[1:]


def column(rows, index, name):
    values = []
    for i, row in enumerate(rows, 2):
        x = row[index]
        try:
            if type(x) not in (str, float, int) or not math.isfinite(float(x)):
                raise ValueError
            values.append(float(x))
        except (ValueError, OverflowError):
            raise ValueError(f"{name} 第 {i} 行不是有限数值，请检查空值、日期或公式") from None
    return values


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("JSON 字段重复")
    return obj


def parse(text):
    def invalid(value):
        raise ValueError(f"不接受非有限数值 {value}")
    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid)


def params(text, scripted, length):
    if scripted:
        groups = parse(text)
    else:
        groups = [dict(window=int(x.strip())) for x in text.replace("，", ",").split(",")]
        if any(not 1 <= g["window"] <= length or g["window"] % 2 == 0 for g in groups):
            raise ValueError("居中窗宽必须是正奇数，且不能超过数据行数")
    if not isinstance(groups, list) or not 1 <= len(groups) <= 24 or not all(isinstance(g, dict) for g in groups):
        raise ValueError("请给出 1 到 24 个参数对象构成的数组")
    keys = {json.dumps(g, sort_keys=True, allow_nan=False) for g in groups}
    if len(keys) != len(groups):
        raise ValueError("参数组重复")
    return groups


def moving(values, ref, groups, unit):
    edge = max(g["window"] for g in groups) // 2
    indices = range(edge, len(values)-edge)
    curves = {}
    results = []
    for g in groups:
        w = g["window"]
        k = w // 2
        total = math.fsum(values[edge-k:edge+k+1])
        curve = []
        for i in indices:
            if i > edge:
                total = math.fsum([total, -values[i-k-1], values[i+k]])
            curve.append(total/w)
        curves[str(w)] = curve
        metrics = {"输出均值": dict(value=statistics.mean(curve), unit=unit),
                   "输出标准差": dict(value=statistics.pstdev(curve), unit=unit)}
        if ref is not None:
            mse = statistics.mean((y-ref[i])**2 for y, i in zip(curve, indices))
            metrics["RMSE"] = dict(value=math.sqrt(mse), unit=unit)
        results.append(metrics)
    return results, indices, curves


def validate(results):
    previous = None
    for i, row in enumerate(results, 1):
        if not isinstance(row, dict) or not row:
            raise ValueError(f"第 {i} 组没有指标")
        schema = {}
        for name, metric in row.items():
            if (not name.strip() or not isinstance(metric, dict)
                    or not isinstance(metric.get("unit"), str)
                    or type(metric.get("value")) not in (float, int)
                    or not math.isfinite(metric["value"])):
                raise ValueError(f"第 {i} 组 {name} 需要有限数值 value 和字符串 unit")
            schema[name] = metric["unit"]
        if previous is not None and schema != previous:
            raise ValueError(f"第 {i} 组指标名或单位与首组不同，停止比较")
        previous = schema


def scripted(folder, data, code, groups):
    result = []
    for i, group in enumerate(groups, 1):
        cwd = folder / f"group-{i:02}"
        cwd.mkdir()
        (cwd / "data.csv").write_bytes(data)
        (cwd / "experiment.py").write_bytes(code)
        lab.write(cwd / "params.json", group)
        proc = lab.command(["experiment.py"], cwd, 60)
        (cwd / "stderr.txt").write_text(proc.stderr, encoding="utf8")
        if proc.returncode:
            raise ValueError(f"第 {i} 组脚本失败：{proc.stderr[-500:]}")
        result.append(parse(proc.stdout))
        validate(result)
    return result


def run(project, path, expected, name, reference, unit, text, code=None, plan=None, tour=False):
    # Read the project before creating anything, and create only the run folder:
    # mkdir(parents=True) here used to recreate a trashed project's old path as
    # an empty zombie.  The root lock in studio_tools.execute protects the
    # normal request path; this ordering also keeps failed preflight read-only.
    metadata = lab.read(project/"project.json")
    runs = project / "runs"
    if lab._is_link(runs):
        raise ValueError("实验目录异常，未创建运行记录。")
    runs.mkdir(exist_ok=True)
    folder = runs / lab.stamp()
    folder.mkdir()
    record = dict(tour=tour, template="series", project=metadata,
                  state="运行中", time=datetime.now().astimezone().isoformat(),
                  python=platform.python_version(), column=name, reference=reference,
                  source=path.name, mentor_plan=plan, sha256=expected, unit=unit, parameters=text)
    target = folder / "run.json"
    lab.write(target, record)
    try:
        if plan and code is None:
            import mentor
            origin = project / "plans" / plan
            if lab.read(origin / "context.json")["fields"] != record["project"]:
                raise ValueError("研究问题已变化，请重新确认实验方案")
            record["design"] = mentor.validate(lab.read(origin / "plan.json"))
        raw, names, rows = load(path)
        if digest(raw) != expected:
            raise ValueError("数据已改变，请重新选择文件")
        if reference == name:
            raise ValueError("参考列不能与观测列相同")
        values = column(rows, names.index(name), name)
        ref = column(rows, names.index(reference), reference) if reference else None
        groups = params(text, code is not None, len(rows))
        record.update(groups=groups, rows=len(rows))
        (folder / ("source" + path.suffix.lower())).write_bytes(raw)
        data = StringIO()
        writer = csv.writer(data)
        writer.writerow(["value", "reference"] if ref is not None else ["value"])
        writer.writerows(zip(values, ref) if ref is not None else zip(values))
        normalized = data.getvalue().encode()
        (folder / "data.csv").write_bytes(normalized)
        if code is None:
            results, indices, curves = moving(values, ref, groups, unit)
            record.update(samples=len(indices), first=indices.start)
        else:
            record["script_sha256"] = digest(code)
            results = scripted(folder, normalized, code, groups)
            indices, curves = range(len(values)), {}
        validate(results)
        record["metrics"] = results
        study = folder / "study"
        study.mkdir()
        from series_view import render
        render(study, record, indices, curves, values, ref)
        lab.write(study / "results.json", record | {"state": "完成"})
        record["state"] = "完成"
    except Exception as exc:
        record.update(state="失败", error=str(exc))
        raise
    finally:
        lab.write(target, record)
    return target
