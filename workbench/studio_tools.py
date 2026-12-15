"""Local writing revisions, numeric experiments and explicit mentor requests."""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import coach
import dsh_local
import journey
import manuscript_io as io
import projects as lab
import series


def versions(project, data):
    result=[]
    for path in sorted((project/"draft-backups").glob("*.json"),reverse=True):
        try:
            raw=lab.read(path)
            if "pages" in raw:
                page=raw["pages"].get(data["kind"] if data["stage"]=="write" else data["stage"])
            elif data["stage"]=="write" and raw.get("kind")==data["kind"]:
                page=raw
            else:
                continue
            if page and isinstance(page.get("text"),str):
                result.append((path.stem,datetime.fromtimestamp(path.stat().st_mtime).strftime("%m-%d %H:%M:%S"),page["text"]))
        except (OSError,ValueError,TypeError,AttributeError):
            continue
    return result


def cite(text,offset,reference):
    reference=" ".join(reference.split())
    if not reference or len(reference)>2000:
        raise ValueError("请填写 1 到 2000 字的真实出处")
    bib=io.BIB.search(text)
    if not 0<=offset<=len(text) or (bib and offset>=bib.start()):
        raise ValueError("请先把光标放到参考文献之前的正文中")
    number=max(io.cite_ids(text),default=0)+1
    value=text[:offset]+f"[{number}]"+text[offset:]
    if not bib:
        value+="\n\n## 参考文献"
    return value.rstrip()+f"\n[{number}] {reference}"


def run_summary(path):
    r=lab.read(path)
    if r.get("state")!="完成" or r.get("template")!="series":
        return None
    return dict(key=path.parent.name,source=r["source"],time=r["time"][:16].replace("T"," "),
                groups=r["groups"],metrics=r["metrics"],column=r["column"],reference=r["reference"],
                demo=r.get("tour",False),samples=r.get("samples"),sha256=r.get("sha256",""))


def experiment(project,p):
    with TemporaryDirectory() as temp:
        if p["demo"]:
            path=lab.HERE/"signal.csv"
            name,ref,unit="observed","clean","V"
        else:
            path=Path(temp)/"data.csv"
            path.write_text(p["csv"],encoding="utf8",newline="")
            name,ref,unit=p["column"],p["reference"],p["unit"].strip()
        raw,names,rows=series.load(path)
        if len(rows)>50000 or len(raw)>4000000:
            raise ValueError("预览版最多读取 5 万行、4 MB 的 CSV")
        if not name or name not in names or (ref and ref not in names) or name==ref:
            raise ValueError("请选择观测列。参考列必须不同，也可以留空。")
        series.params(p["windows"],False,len(rows))
        return run_summary(series.run(project,path,series.digest(raw),name,ref,unit,p["windows"],tour=p["demo"]))


def experiment_context(project,key,metric):
    path=next((r for r in lab.runs(project) if r.parent.name==key),None)
    run=run_summary(path) if path else None
    if not run or metric not in ("RMSE","输出均值","输出标准差"):
        raise ValueError("请选择已完成的滑动平均实验和数值指标")
    rows=[]
    for group,metrics in zip(run["groups"],run["metrics"],strict=True):
        if set(group)!={"window"} or metric not in metrics:
            raise ValueError("仅支持滑动平均实验")
        item=metrics[metric]
        rows.append(dict(窗宽=group["window"],数值=item["value"],单位=item["unit"]))
    return dict(来源="合成练习" if run["demo"] else "本地数据",有效样本数=run["samples"],
                有参考列=bool(run["reference"]),指标=metric,比较结果=rows)


def execute(project,cmd,p):
    data=journey.route(project)
    if cmd=="versions":
        history=versions(project,data)
        if "key" in p:
            return next(t for k,_,t in history if k==p["key"])
        return [[k,date,len(t)] for k,date,t in history]
    if cmd=="cite":
        return cite(p["text"],p["offset"],p["reference"])
    if cmd=="move":
        return io.move(p["text"],p["index"],p["direction"])
    if cmd=="runs":
        return [r for path in lab.runs(project) if (r:=run_summary(path))]
    if cmd=="columns":
        with TemporaryDirectory() as temp:
            path=Path(temp)/"data.csv"
            path.write_text(p["csv"],encoding="utf8",newline="")
            _,names,rows=series.load(path)
            return dict(names=names,count=len(rows))
    if cmd=="experiment":
        return experiment(project,p)
    if cmd=="probe":
        return dsh_local.probe()
    if cmd=="guide":
        action,standard=coach.current(data)
        return dict(action=action,standard=standard,checks=coach.CHECKS,topics=coach.TOPICS,notes=[n["text"] for n in data.get("coach_notes",[])])
    if cmd in ("prompt","ask"):
        mode=p["mode"]
        spec=coach.task(data,coach.MODES[0 if mode==3 else mode],p["question"],p["source"],p["excerpt"])
        if mode==3:
            spec["context"]["实验摘要"]=experiment_context(project,p["run"],p["metric"])
            spec["task"]=("只根据摘要解读滑动平均实验，解释指标、参数差异和局限，并提出下一个对照。"
                          "标准差较小不等于更准确，不推断显著性或因果，不把合成练习当实测。")
        if cmd=="prompt":
            return spec
        if p.get("confirmed")!=spec:
            raise ValueError("任务已变化，请重新预览后再发送。")
        try:
            result=dsh_local.ask(spec)
        except OSError as exc:
            raise dsh_local.DshFailure("无法准备本地 DSH 工作目录，请检查临时目录权限。") from exc
        note=coach.quote_note(result["answer"],p["excerpt"]) if p["mode"]==2 else ""
        return dict(answer=result["answer"],note=note)
    raise ValueError("未知操作")
