"""Yanji Studio. Serve only the local UI and explicit research actions."""
import csv
import hashlib
import series
import secrets
import dsh_local
import mentor_api
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import time
from datetime import date, datetime
import webbrowser
from threading import Lock

import delivery
import research_guide as guided
import studio_tools
import inspiration
import journey as j
import manuscript_io
import planner
import projects as lab

HERE = Path(__file__).parent
ASSETS = {"/tools.js": ("studio_tools.js","text/javascript; charset=utf-8"),"/": ("studio.html", "text/html; charset=utf-8"),
          "/ink.png": ("mountains.png","image/png"), "/mark.png": ("yanji.png","image/png")}


def revision(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""


def projects(root):
    return {p.parent.name:p.parent for p in root.glob("*/project.json")
            if p.is_file() and p.parent.resolve().parent == root.resolve()}


def roadmap(marks,message,data=None,today=None):
    result=dict(marks=[[label,day.isoformat()] for label,day in marks],message=message)
    if data is not None and today is not None:
        result.update(policy=planner.policy_explain(data,today),
                      warnings=planner.warnings(data,today),
                      assumptions=list(planner.ASSUMPTIONS))
    return result


def view(project, data, rev=None):
    today=date.today()
    steps, dates, done = planner.plan(data,today)
    kind = data["kind"]
    return dict(id=project.name, title=lab.read(project/"project.json")["title"],
                rev=revision(project/"journey.json") if rev is None else rev, stage=data["stage"], kind=kind,
                request=data.get("request",""), end=data["schedule"]["end"],
                roadmap=roadmap(*planner.milestones(data,today),data=data,today=today),today=today.isoformat(),steps=steps, dates=[str(d) if d else "" for d in dates], done=done,
                text=j.page(data)["text"], brief=data.get("briefs",{}).get(kind,data.get("request","")),
                records=data.get("evidence",{}).get(kind,""),
                firstAction=planner.first_action(data,today,steps=steps,done=done),
                guide=guided.view(data,today))


def read_snapshot(path):
    """Read text, parsed data and revision from the very same committed bytes."""
    raw=path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def commit_snapshot(project, data, expected):
    """Persist against the observed base revision and read back the committed bytes.

    Studio.action holds the cooperative cross-process lock across its
    read/check/mutate/replace sequence, so cooperating windows cannot interleave.
    The pre-write comparison is optimistic concurrency, not a filesystem CAS:
    a separate writer that ignores the lock can still replace journey.json
    between this check and lab.write.  The post-write comparison below detects
    unreadable or unexpectedly different bytes returned from disk; it cannot
    prove that a non-cooperating writer did not arrive in that gap.
    """
    path=project/"journey.json"
    if expected!=revision(path):
        raise ValueError("保存冲突：另一窗口已更新这个项目，本次没有写入。当前输入仍保留着，请先复制留底，再重新打开项目继续。")
    try:
        lab.write(path,data)
        committed,rev=read_snapshot(path)
    except (OSError,ValueError,TypeError) as exc:
        raise ValueError("未能确认保存结果。当前输入仍保留着，请重新打开项目核对后再决定是否重试。") from exc
    if committed!=data:
        raise ValueError("保存内容与写入结果不一致，未确认成功。当前输入仍保留着，请重新打开项目核对。")
    return committed,rev


def replay_csv(source,meta):
    raw,names,rows=series.load(source)
    if series.digest(raw)!=meta["sha256"]:
        return False
    name,reference=meta["column"],meta["reference"]
    values=series.column(rows,names.index(name),name)
    ref=series.column(rows,names.index(reference),reference) if reference else None
    groups=series.params(meta["parameters"],False,len(rows))
    if groups!=meta["groups"]:
        return False
    metrics,indices,_=series.moving(values,ref,groups,meta["unit"])
    return metrics==meta["metrics"] and len(indices)==meta["samples"]


def ledger(project,data,payload):
    """Snapshot built-in series only. Never run a script or read outside the run."""
    if data["stage"]!="write":
        raise ValueError("请在报告中核对证据")
    choices={}
    for path in lab.runs(project):
        try:
            folder=path.parent
            if folder.resolve().parent!=project.resolve()/"runs":
                continue
            raw=path.read_bytes()
            meta=json.loads(raw)
            if meta.get("template")!="series" or meta.get("state")!="完成" or "script_sha256" in meta:
                continue
            source=folder/("source"+Path(meta["source"]).suffix.lower())
            if source.suffix!=".csv" or not replay_csv(source,meta):
                continue
            normalized=folder/"data.csv"
            if not normalized.is_file():
                continue
            fingerprint=hashlib.sha256(raw).hexdigest()+revision(normalized)
            for metric in meta["metrics"][0]:
                rows=[f'{g["window"]} 点 {metric}={m[metric]["value"]}{m[metric]["unit"]}'
                      for g,m in zip(meta["groups"],meta["metrics"],strict=True)]
                label="合成练习" if meta.get("tour") else meta["column"]
                key=folder.name+"/"+metric
                choices[key]=dict(key=key,version=fingerprint,
                    detail=f'{label} · {folder.name} · 移动平均（已复算，{meta["samples"]} 个有效样本） · '+ "，".join(rows)+
                           " · 数据 SHA-256 "+meta["sha256"])
        except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,csv.Error,ArithmeticError):
            continue
    entries=data.get("claims",{}).get(data["kind"],[])
    text=j.page(data)["text"]
    op=payload.get("op","list")
    if op=="link":
        quote=payload["quote"].strip()
        choice=choices.get(payload["key"])
        if not choice or choice["version"]!=payload["version"]:
            raise ValueError("实验文件已变化，请刷新台账")
        if not quote or len(quote)>500 or text.count(quote)!=1:
            raise ValueError("请在正文中选中一处唯一的结论，最多 500 字")
        if any(e["quote"]==quote and e["version"]==choice["version"] and e["key"]==choice["key"] for e in entries):
            raise ValueError("已关联这条证据")
        entries.append(dict(choice,quote=quote,checked=""))
    elif op in ("verify","remove"):
        idx=payload["index"]
        if type(idx)!=int or not 0<=idx<len(entries):
            raise ValueError("请刷新台账")
        item=entries[idx]
        if op=="remove":
            entries.pop(idx)
        else:
            if choices.get(item["key"],{}).get("version")!=item["version"] or text.count(item["quote"])!=1:
                raise ValueError("正文或实验已变化，请重新关联")
            item["checked"]=time.strftime("%Y-%m-%d %H:%M")
    elif op!="list":
        raise ValueError("未知操作")
    if op!="list":
        data.setdefault("claims",{})[data["kind"]]=entries
    rows=[]
    for item in entries:
        if choices.get(item["key"],{}).get("version")!=item["version"]:
            status="证据失效 · 文件缺失、变化或复算不符"
        elif text.count(item["quote"])!=1:
            status="待核查 · 原句已改动或重复"
        else:
            status="本人已核对" if item["checked"] else "待核查"
        rows.append(dict(item,status=status))
    return dict(entries=rows,choices=list(choices.values()))


def action(root, cmd, payload):
    # One shared root lock covers Studio saves and project management in every
    # cooperating process. Without it, two service processes could both pass the
    # revision check before either one replaced journey.json.
    with lab.project_lock(root):
        return locked_action(root, cmd, payload)


def locked_action(root, cmd, payload):
    today=date.today()
    if cmd=="roadmap":
        end=date.fromisoformat(payload["end"]) if payload.get("end") else None
        raw=payload.get("raw","") if isinstance(payload.get("raw",""),str) else ""
        brief=j.intake(raw)
        return planner.preview(payload["stage"],payload.get("kind") or "课程报告",end,
                               today,today,request=raw,material=brief.get("material",""))
    if cmd=="profile":
        return dict(fields=j.FIELDS,values=j.profile(payload))
    if cmd=="recommend":
        profile=j.profile(dict(schema=j.SCHEMA,type="profile",payload=payload["profile"])) if payload["profile"] else {}
        return [dict(t._asdict(),reason=reason) for _,t,reason in inspiration.rank(profile)]
    if cmd=="init":
        recent=[]
        for key,p in projects(root).items():
            try:
                meta=lab.read(p/"project.json")
                modified=max(x.stat().st_mtime for x in [p/"project.json",p/"journey.json"] if x.exists())
                recent.append([modified,key,meta["title"]])
            except (ValueError,KeyError,OSError,TypeError):
                continue
        return dict(recent=sorted(recent,reverse=True),trash=lab.list_trash(root),stages={k:v[0] for k,v in j.STAGES.items()},
                    kinds=list(j.KINDS),topics=[t._asdict() for t in inspiration.TOPICS])
    if cmd=="rename":
        pid=payload.get("id")
        if not isinstance(pid,str): raise ValueError("项目无效，请刷新后重试。")
        return lab.rename(root,pid,payload.get("title"))
    if cmd=="trash":
        pid=payload.get("id")
        if not isinstance(pid,str): raise ValueError("项目无效，请刷新后重试。")
        return dict(token=lab.trash(root,pid))
    if cmd=="restore":
        return lab.restore(root,payload.get("token"))
    if cmd=="purge":
        return lab.purge(root,payload.get("token"))
    if cmd=="info":
        pid=payload.get("id")
        project=projects(root).get(pid) if isinstance(pid,str) else None
        if project is None:
            raise ValueError("这个项目已不在书房中，可能在回收站。请返回首页刷新。")
        meta=lab.read(project/"project.json")
        data=j.route(project)
        done=planner.plan(data,today)[2]
        modified=max(x.stat().st_mtime for x in [project/"project.json",project/"journey.json"] if x.exists())
        return dict(id=pid,title=meta["title"],
                    created=datetime.fromtimestamp(project.stat().st_ctime).strftime("%Y-%m-%d %H:%M"),
                    updated=datetime.fromtimestamp(modified).strftime("%Y-%m-%d %H:%M"),
                    stage=data["stage"],stageLabel=j.STAGES[data["stage"]][0],kind=data["kind"],end=data["schedule"]["end"],
                    completed=sum(bool(x) for x in done),total=len(done))
    if cmd in ("suggest","create"):
        raw=payload["raw"].strip()
        if not 0<len(raw)<=2000:
            raise ValueError("请用 1 到 2000 字描述任务")
        brief=j.intake(raw)
        has_series=planner.has_data({"request":raw,"brief":brief})
        if cmd=="suggest":
            return dict(hasSeries=has_series,materials=planner.material_status({"request":raw,"brief":brief}),
                        stage=j.suggest(raw),kind=j.kind(raw),end=planner.create(brief,today)["end"],brief=brief)
    if cmd in ("create","save"):
        stage,kind=payload["stage"],payload["kind"]
        if stage not in j.STAGES or kind not in j.KINDS:
            raise ValueError("请重新选择阶段和文体")
        end=payload["end"]
        if end:
            end=date.fromisoformat(end).isoformat()
    if cmd=="create":
        profile=payload.get("profile",{})
        if profile:
            profile=j.profile(dict(schema=j.SCHEMA,type="profile",payload=profile))
            if profile.get("major") and not brief.get("major"):
                brief["major"]=profile["major"]
        project=lab.save(root,dict(title=payload["title"].strip() or raw[:32],
                         question=raw,hypothesis="尚未提出假设，待研究后补充"))
        pages={}
        for t in inspiration.TOPICS:
            if t.question==raw and stage=="explore":
                pages[stage]=inspiration.seed(t)
        data=dict(stage=stage,kind=kind,request=raw,brief=brief,profile=profile,materials=[],pages=pages,
                  schedule=dict(start=today.isoformat(),end=end,progress={}))
        lab.write(project/"journey.json",data)
        committed,rev=read_snapshot(project/"journey.json")
        return view(project,committed,rev)
    pid=payload.get("id")
    project=projects(root).get(pid) if isinstance(pid,str) else None
    if project is None:
        raise ValueError("项目已不在书房中，可能已被移入回收站。这次操作没有保存；当前输入仍保留着，请复制留底后返回首页恢复或重新打开项目。")
    path=project/"journey.json"
    version=revision(path)
    data=j.route(project)
    if path.exists() and data!=lab.read(path):
        raise ValueError("项目格式不兼容，已保留原文件")
    if cmd=="open":
        result=view(project,data)
        if result["rev"]!=version:
            raise ValueError("项目刚刚更新，请重新打开")
        return result
    if cmd in ("guideSave","guideSkip","guideAdvance"):
        if version!=payload["rev"]:
            # Retrying the exact save that already won the race is harmless:
            # never append the same block twice and never pretend another edit won.
            current,current_rev=read_snapshot(path) if path.exists() else (data,version)
            if cmd=="guideSave" and guided.same(current,payload.get("step"),payload.get("text","")):
                result=view(project,current,current_rev)
                result["guideReceipt"]=dict(kind="save",changed=False,alreadySaved=True)
                return result
            raise ValueError("保存冲突：另一窗口已更新这个项目。这段输入还在这里，没有保存；请先复制，再重新打开项目继续。")
        if cmd=="guideSave":
            outcome=guided.save(data,payload.get("step"),payload.get("text",""),today)
        elif cmd=="guideSkip":
            outcome=guided.skip(data,payload.get("step"),today)
        else:
            outcome=guided.advance(data,payload.get("target"),today)
        changed=bool(outcome.get("changed",True))
        if changed:
            committed,saved_rev=commit_snapshot(project,data,version)
        else:
            # Confirm that "no change" is also the actual committed snapshot.
            committed,saved_rev=read_snapshot(path) if path.exists() else (data,version)
        result=view(project,committed,saved_rev)
        result["guideReceipt"]=dict(outcome,kind=cmd,changed=bool(outcome.get("changed",True)))
        return result
    if version!=payload["rev"]:
        raise ValueError("保存冲突：另一窗口已修改这个项目，未覆盖。当前输入仍保留着，请先复制，再重新打开。")
    if cmd=="ledger":
        result=ledger(project,data,payload)
        if version!=revision(path):
            raise ValueError("项目已变化，请重新打开")
        if payload.get("op","list")!="list":
            _,saved_rev=commit_snapshot(project,data,version)
            return dict(result,rev=saved_rev)
        return dict(result,rev=version)
    if cmd=="milestone":
        planner.customize(data,today,payload["index"],payload["values"])
        if version!=revision(path):
            raise ValueError("项目已更新，请重新打开后再调整")
        committed,saved_rev=commit_snapshot(project,data,version)
        return view(project,committed,saved_rev)
    if cmd=="packet":
        return j.packet(data["stage"],payload["title"],payload["summary"],payload["contribution"],
                        payload["link"],payload["result"])
    if cmd in ("remember","resolve"):
        studio_tools.update_turn(data,dict(payload,cmd=cmd))
        if version!=revision(path):
            raise ValueError("项目已更新，请重新打开。")
        committed,saved_rev=commit_snapshot(project,data,version)
        return dict(rev=saved_rev,turns=studio_tools.turns(committed))
    if cmd=="note":
        data.setdefault("coach_notes",[]).append(dict(date=today.isoformat(),stage=data["stage"],
            mode="研究书房",text="【AI 建议 · 待核实】"+payload["note"][:64000]))
        committed,saved_rev=commit_snapshot(project,data,version)
        return dict(rev=saved_rev)
    if cmd!="save":
        raise ValueError("操作不可用")
    _,_,done=planner.plan(data,today)
    if len(payload["done"])!=4 or not all(type(x) is bool for x in payload["done"]):
        raise ValueError("进度格式错误")
    done[:]=payload["done"]
    old_text=j.page(data)["text"]
    j.save_page(data,payload["text"],j.page(data)["done"])
    if data["stage"]=="write":
        data.setdefault("briefs",{})[data["kind"]]=payload["brief"]
        data.setdefault("evidence",{})[data["kind"]]=payload["records"]
    if end!=data["schedule"]["end"] or stage!=data["stage"]:
        data["schedule"].update(start=today.isoformat(),end=end)
    if version!=revision(path):
        raise ValueError("保存期间项目发生变化，请复制草稿后重新打开")
    if version and (payload.get("backup") or (payload["text"]!=old_text and
            time.time()-max((f.stat().st_mtime for f in (project/"draft-backups").glob("*.json")),default=0)>600)):

        folder=project/"draft-backups"
        folder.mkdir(exist_ok=True)
        lab.write(folder/(lab.stamp()+".json"),lab.read(path))
    data.update(stage=stage,kind=kind)
    committed,saved_rev=commit_snapshot(project,data,version)
    return view(project,committed,saved_rev)


class Confirmations:
    """Keep only short-lived hashes, never project text or model credentials."""
    def __init__(self):
        self.entries={}
        self.lock=Lock()

    @staticmethod
    def fingerprint(project,spec):
        body=json.dumps([project.name,dsh_local.PREFIX,spec],sort_keys=True,ensure_ascii=False)
        return hashlib.sha256(body.encode()).digest()

    def issue(self,project,spec):
        now=time.monotonic()
        key=secrets.token_urlsafe(24)
        with self.lock:
            self.entries={k:v for k,v in self.entries.items() if v[0]>now}
            if len(self.entries)>=128:
                self.entries.pop(next(iter(self.entries)))
            self.entries[key]=(now+600,self.fingerprint(project,spec))
        return key

    def consume(self,project,payload):
        with self.lock:
            entry=self.entries.pop(payload.get("ticket",""),None)
        if (not entry or entry[0]<=time.monotonic() or
                entry[1]!=self.fingerprint(project,payload.get("confirmed"))):
            raise ValueError("本次预览已失效或使用过，未发送。请重新预览并确认。")


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send_data(self,body,mime="application/json",status=200):
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host")!=self.server.local or self.path not in ASSETS:
            return self.send_error(404)
        file,mime=ASSETS[self.path]
        self.send_data((HERE/file).read_bytes(),mime)

    def do_POST(self):
        if (self.headers.get("Host")!=self.server.local or
                self.headers.get("Origin")!="http://"+self.server.local or
                self.headers.get("X-Yanji")!="studio"):
            return self.send_error(403)
        try:
            length=int(self.headers.get("Content-Length","0"))
            if not 0<=length<=25*1024**2:
                raise ValueError("文件过大，请控制在 25 MB 以内")
            raw=self.rfile.read(length)
            self.server.active=time.monotonic()
            if self.path=="/import":
                with tempfile.TemporaryDirectory() as folder:
                    path=Path(folder)/"input.docx"
                    path.write_bytes(raw)
                    result=manuscript_io.load(path)
            else:
                payload=json.loads(raw)
                if self.path.startswith("/tool/"):
                    project=projects(self.server.root)[payload["id"]]
                    cmd=self.path[6:]
                    if cmd=="manual":
                        spec=studio_tools.execute(project,"prompt",payload)
                        return self.send_data(json.dumps(dict(spec=spec)).encode())
                    if cmd=="settings":
                        info=self.server.settings.change(payload)
                        return self.send_data(json.dumps(info).encode())
                    if cmd in ("apiPreview","apiSend"):
                        config=self.server.settings.snapshot(payload.get("handle"))
                        spec=None if payload.get("test") is True else studio_tools.execute(project,"prompt",payload)
                        packet=mentor_api.packet(config,spec)
                        if cmd=="apiPreview":
                            result=dict(url=packet["url"],body=packet["body"],
                                        ticket=self.server.confirmations.issue(project,packet))
                        else:
                            self.server.confirmations.consume(project,dict(ticket=payload.get("ticket"),confirmed=packet))
                            answer=mentor_api.send(config,packet["body"])
                            note=studio_tools.coach.quote_note(answer,payload["excerpt"]) if spec and payload["mode"]==2 else ""
                            result=dict(answer=answer,note=note)
                        return self.send_data(json.dumps(result).encode())
                    if cmd=="ask":
                        # Rebuild locally: a JS round trip turns 0.0 into 0.
                        current=studio_tools.execute(project,"prompt",payload)
                        self.server.confirmations.consume(project,dict(ticket=payload.get("ticket"),confirmed=current))
                    result=studio_tools.execute(project,cmd,payload)
                    if cmd=="prompt":
                        result=dict(spec=result,prefix=dsh_local.PREFIX,
                                    ticket=self.server.confirmations.issue(project,result))
                    return self.send_data(json.dumps(result,ensure_ascii=False,allow_nan=False).encode())
                if self.path=="/export":
                    with tempfile.TemporaryDirectory() as folder:
                        path=Path(folder)/"draft.docx"
                        manuscript_io.export(path,payload["text"])
                        return self.send_data(path.read_bytes(),"application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                if self.path=="/review":
                    project=projects(self.server.root)[payload["id"]]
                    result=delivery.review(payload["text"],payload["brief"],payload["records"],j.route(project))
                elif self.path=="/alive":
                    result=True
                else:
                    with self.server.lock:
                        result=action(self.server.root,self.path[1:],payload)
            self.send_data(json.dumps(result,ensure_ascii=False).encode())
        except Exception as exc:
            reason=str(exc) if isinstance(exc,(ValueError,dsh_local.DshFailure)) else "读取或保存失败，请检查文件和项目状态。"
            self.send_data(json.dumps(reason).encode(),status=400)


def server(root,settings_path=None):
    root.mkdir(exist_ok=True,parents=True)
    http=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    http.lock=Lock()
    http.confirmations=Confirmations()
    http.settings=mentor_api.Settings(settings_path or root/"test-api.bin")
    http.root=root
    http.local="127.0.0.1:"+str(http.server_port)
    http.active=time.monotonic()
    http.timeout=2
    return http


if __name__=="__main__":
    import sys
    if "--self-test" in sys.argv:
        from urllib.request import urlopen
        from threading import Thread
        with tempfile.TemporaryDirectory() as folder, server(Path(folder)) as app:
            Thread(target=app.serve_forever, daemon=True).start()
            with urlopen("http://"+app.local+"/",timeout=5) as response:
                assert "研究书房" in response.read().decode()
            project=action(Path(folder),"create",dict(stage="write",kind="课程报告",raw="测试",title="练习",end=""))
            target=Path(folder)/project["id"]
            summary=studio_tools.execute(target,"experiment",dict(demo=True,windows="1,3,5"))
            assert len(summary["metrics"])==3
            assert studio_tools.execute(target,"guide",{})["standard"]
            assert b"resetTools" in (HERE/"studio_tools.js").read_bytes()
            app.shutdown()
        sys.exit(0)
    with server(lab.ROOT,Path(os.environ["LOCALAPPDATA"])/"YanjiStudio"/"mentor.bin") as app:
        webbrowser.open("http://"+app.local+"/")
        while time.monotonic()-app.active<3600:
            app.handle_request()
