"""Trace declared experiment artifacts without executing project code."""
import hashlib
import json
import re
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path, PureWindowsPath


def audit(doc, root):
    root = Path(root).resolve()
    issues, traces = [], {}
    consumers = defaultdict(list)
    hashes, metrics = {}, {}

    def issue(level, key, message):
        issues.append((level, "evidence", str(key), message))

    def artifact(source, field, rid, row):
        name = source.get(field)
        if not name:
            issue("report", rid, f"缺少 source.{field}")
            return None
        try:
            if not isinstance(name, str) or PureWindowsPath(name).anchor or Path(name).is_absolute():
                raise ValueError("需要项目内相对路径")
            path = (root / name).resolve()
            path.relative_to(root)
            if not path.is_file():
                raise ValueError("文件不存在")
            if path not in hashes:
                digest = hashlib.sha256()
                with path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                hashes[path] = digest.hexdigest()
        except (ValueError, OSError, RuntimeError) as exc:
            issue("block", rid, f"{field} 路径越界或不可读：{name} ({exc})")
            return None
        key = "sha256" if field == "file" else field + "_sha256"
        expected = source.get(key)
        row[field] = dict(path=name, actual=hashes[path], expected=expected)
        if not expected:
            issue("report", rid, f"缺少 source.{key}")
        elif not re.fullmatch("[a-fA-F0-9]{64}", str(expected)) or str(expected).lower() != hashes[path]:
            issue("block", rid, f"{field} SHA-256 不符：{name}")
        return path

    results = doc.get("results") or []
    ids = {str(r.get("id")) for r in results}
    if not results and (doc.get("paper") or {}).get("type") == "experimental":
        issue("report", "paper", "实验论文缺少结果")
    for claim in doc.get("claims") or []:
        refs = (claim.get("evidence") or {}).get("results") or []
        if not isinstance(refs, list):
            issue("block", claim["id"], "evidence.results 应为列表")
            continue
        if claim.get("support") == "experiment" and not refs:
            issue("report", claim["id"], "实验主张未关联结果")
        for rid in map(str, refs):
            if rid not in ids:
                issue("block", claim["id"], f"引用不存在的结果 {rid}")
            consumers[rid].append(claim["id"])

    for result in results:
        rid = str(result.get("id"))
        if rid in traces or not result.get("id"):
            issue("block", rid, "结果 ID 缺失或重复")
            continue
        start = len(issues)
        locations = result.get("locations")
        if not isinstance(locations, list) or not any(str(x or "").strip() for x in locations):
            issue("report", rid, "缺少正文或图表位置")
            locations = []
        row = traces[rid] = dict(claims=consumers[rid], locations=locations)
        if not consumers[rid]:
            issue("report", rid, "未关联主张")
        source = result.get("source") or {}
        if not isinstance(source, dict):
            issue("block", rid, "source 应为映射")
            continue
        artifact(source, "file", rid, row)
        artifact(source, "script", rid, row)
        path = artifact(source, "metrics", rid, row)
        if path:
            try:
                if path not in metrics:
                    metrics[path] = json.loads(path.read_text(encoding="utf-8-sig"),
                                               parse_float=Decimal)
                record = metrics[path][rid]
                actual = Decimal(str(record["value"]))
                if (not actual.is_finite() or actual != Decimal(str(result["value"]))
                        or record["unit"] != result.get("unit")):
                    issue("block", rid, "实验输出与论文结果值或单位不符")
            except (KeyError, TypeError, ValueError, OSError, InvalidOperation):
                issue("block", rid, "实验输出不可读或缺少对应 value/unit")
        row["status"] = "PASS"
        for index in range(start, len(issues)):
            level, rule, key, message = issues[index]
            if level == "block":
                row["status"] = "BLOCK"
            elif row["status"] == "PASS":
                row["status"] = "INCOMPLETE"
            issues[index] = (level, rule, key,
                             f"{message}，需复核主张 {row['claims']}，位置 {locations}")
    return issues, traces
