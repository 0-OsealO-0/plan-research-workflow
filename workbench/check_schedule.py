"""Synthetic deadline regression. No actual student folder is read."""
from datetime import date,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
import sys
from playwright.sync_api import sync_playwright
import studio,planner,journey

class Clock(date):
    @classmethod
    def today(cls):
        return cls(2026,12,15)


def check():
    start=Clock.today()
    end=date(2027,1,1)
    for text in ("一月一号","1月1日","2027-01-01"):
        assert planner.deadline(journey.intake(text)["due"],start)==end
    assert planner.deadline("2026年1月1日",start)==date(2026,1,1)
    assert set(planner.KIND_POLICIES)==set(journey.KINDS)
    assert len(journey.KINDS)==6 and len(journey.STAGES)==6
    for kind in journey.KINDS:
        for stage in journey.STAGES:
            for request,material in [("",""),("已有初稿","初稿"),("已有实验数据","实验数据")]:
                for span in (-1,0,1,2,3,4,7,17,90,365):
                    stop=start+timedelta(days=span)
                    data=dict(stage=stage,kind=kind,request=request,
                              brief={"material":material},schedule=planner.create({"due":stop.isoformat()},start))
                    marks,_=planner.milestones(data,start)
                    steps,dates,done=planner.plan(data,start)
                    assert len(steps)==4 and len(done)==4 and len(dates)==4
                    if span<0:
                        assert not marks and not any(dates)
                        assert planner.warnings(data,start)[0]["level"]=="expired"
                        continue
                    assert dates==sorted(dates)
                    assert dates[0]==start
                    if len(marks)>1 and steps[0][0]=="审阅已有草稿":
                        assert dates[1]==marks[0][1] and dates[2]==marks[1][1] and dates[3]==marks[2][1]
                    assert [t for _,t in marks]==sorted(t for _,t in marks)
                    assert marks[-1][1]==stop
                    if span:
                        assert dates[-1]<stop
                        assert marks[-1][0]=="最终截止"
                    else:
                        assert len(marks)==1 and marks[0][0]=="今天交付" and date.fromisoformat(dates[0].isoformat())==start
                    if span>0:
                        assert all(day>=start and day<=stop for day in dates)
    # A draft skips the blank-draft milestones and focuses on review, evidence, revision and delivery.
    for kind in journey.KINDS:
        no_draft=dict(stage="write",kind=kind,brief={},schedule=planner.create({"due":(start+timedelta(days=90)).isoformat()},start))
        draft=dict(stage="write",kind=kind,request="已有初稿",brief={"material":"初稿"},schedule=planner.create({"due":(start+timedelta(days=90)).isoformat()},start))
        labels=[name for name,_ in planner.milestones(draft,start)[0]]
        assert labels[0]=="完成草稿审阅" and "补充证据并修订" in labels and "完成初稿" not in labels
        assert planner.plan(draft,start)[0][0][0]=="审阅已有草稿"
        assert planner.has_draft(draft) and not planner.has_draft(no_draft)
        assert planner.plan(no_draft,start)[0][0][0]!="审阅已有草稿"
    # Existing experimental data is not routed through design and collection again.
    stop=start+timedelta(days=90)
    raw_data=dict(stage="experiment",kind="实验报告",request="数据还没有出来",brief={},schedule=planner.create({"due":stop.isoformat()},start))
    ready_data=dict(stage="experiment",kind="实验报告",request="已有实验数据",brief={"material":"实验数据"},schedule=planner.create({"due":stop.isoformat()},start))
    raw_marks,_=planner.milestones(raw_data,start); ready_marks,_=planner.milestones(ready_data,start)
    assert ready_marks[0][0]=="完成数据分析与记录" and raw_marks[0][0]=="完成实验与记录"
    assert ready_marks[0][1]<raw_marks[0][1]<stop
    ready_steps=planner.plan(ready_data,start)[0]
    assert ready_steps[0][0]=="核对已有数据"
    assert all("设计" not in "".join(step) and "采集" not in "".join(step) for step in ready_steps[:3])
    # Type and stage both change the allocations; long deadlines retain an early-stage cap.
    finish=lambda kind,stage: planner.milestones(dict(stage=stage,kind=kind,brief={},schedule=planner.create({"due":(start+timedelta(days=90)).isoformat()},start)),start)[0][0][1]
    assert len({finish(kind,"explore") for kind in journey.KINDS})>=4
    assert len({finish("毕业论文",stage) for stage in ("explore","idea","read","experiment")})>=3
    long=dict(stage="explore",kind="毕业论文",brief={},schedule=planner.create({"due":(start+timedelta(days=365)).isoformat()},start))
    long_marks,_=planner.milestones(long,start)
    assert long_marks[0][1]==start+timedelta(days=21)
    assert long_marks[-1][1]==start+timedelta(days=365) and long_marks[-1][1].year==2027
    assert long_marks[-2][1]==long_marks[-1][1]-timedelta(days=3)
    # Explanations are explicit about being local rules and assumptions.
    policy=planner.policy_explain(long,start)
    assert "毕业论文" in policy and "21 天" in policy and "经验" in policy
    assert any("不是" in item and "科学" in item for item in planner.ASSUMPTIONS)
    assert any("自然日" in item for item in planner.ASSUMPTIONS)
    assert any("不是对个人效率" in item for item in planner.ASSUMPTIONS)
    print("Planner invariants, six kinds x six stages, data/draft tracks, long/short/cross-year OK")

    def warnings(kind,stage,left,request="",material="",with_end=True):
        stop=start+timedelta(days=left)
        data=dict(stage=stage,kind=kind,request=request,brief={"material":material},
                  schedule=dict(start=start.isoformat(),end=stop.isoformat() if with_end else "",progress={}))
        return planner.warnings(data,start)

    w=warnings("毕业论文","explore",3,"还没有选题")
    assert w and w[0]["level"]=="tight" and "只剩 3 天" in w[0]["title"] and "毕业论文" in w[0]["title"] and "选题" in w[0]["title"]
    idea=warnings("毕业论文","idea",3,"有个模糊方向，但还没定题")
    assert idea and "仍在构思阶段" in idea[0]["title"] and "还没选题" not in str(idea)
    joined=w[0]["text"]+"".join(w[0]["actions"])
    assert "缩小" in joined and ("调整截止" in joined or "延期" in joined) and len(w[0]["actions"])>=2
    w=warnings("实验报告","experiment",1,"没有数据")
    joined=w[0]["text"]+"".join(w[0]["actions"])
    assert w[0]["level"]=="urgent" and w[0]["title"]=="明天截止，实验报告尚无可用数据"
    assert "不要编造数据" in joined and "延期" in joined
    w=warnings("文献综述","read",2,"正在读文献")
    joined=w[0]["text"]+"".join(w[0]["actions"])
    assert "只剩 2 天" in w[0]["title"] and "文献综述" in w[0]["title"] and "3–5" in joined and "最低" in joined
    w=warnings("课程报告","explore",0,"一点想法都没有")
    assert w[0]["level"]=="urgent" and "今天截止" in w[0]["title"] and "起步" in w[0]["title"]
    assert any("延期" in item for item in w[0]["actions"])
    # Existing outcomes suppress the "from scratch" alarms and change the recommendation.
    w=warnings("实验报告","experiment",1,"已有实验数据","实验数据")
    assert w[0]["title"]=="明天截止，已有实验数据" and "不用重新设计或采集" in w[0]["text"]
    assert all("尚无" not in w[0]["title"] for _ in [0])
    w=warnings("文献综述","experiment",2,"已有实验数据","实验数据")
    assert "文献综述" in w[0]["title"] and "不要求新做实验" in w[0]["text"]
    w=warnings("毕业论文","write",3,"已有初稿","初稿")
    joined=w[0]["text"]+"".join(w[0]["actions"])
    assert w[0]["level"]=="caution" and "已有初稿" in w[0]["title"] and "审阅" in joined and "修订" in joined and "补充" in joined
    assert "还没选题" not in w[0]["title"]
    w=warnings("课程报告","read",2,"已有初稿，正在核对文献","初稿")
    assert w[0]["level"]=="caution" and "已有初稿与手头材料" in w[0]["title"] and "起步阶段" not in w[0]["title"]
    w=warnings("课程报告","outcome",2,"已有结果，准备展示")
    assert w[0]["level"]=="caution" and "已进入成果整理" in w[0]["title"]
    assert warnings("毕业论文","write",30,"已有初稿","初稿")==[]
    assert warnings("课程报告","explore",0,"")[0]["level"]=="urgent"
    assert warnings("课程报告","write",0,"")[0]["title"]=="今天截止，尚未形成初稿"
    assert warnings("实验报告","experiment",0,"已有实验数据","实验数据")[0]["title"]=="今天截止，已有实验数据"
    assert warnings("毕业论文","write",0,"已有初稿","初稿")[0]["title"]=="今天截止，但已有初稿"
    assert warnings("文献综述","write",0,"只有检索笔记，还没有初稿")[0]["title"]=="今天截止，文献综述还没有初稿"
    assert warnings("课程报告","explore",-1,"")[0]["level"]=="expired"
    assert warnings("课程报告","explore",10,"",with_end=False)==[]
    print("Tight-deadline advice: thesis/lab/literature/zero-day and material-aware no-alarm cases OK")

    # Real novice wording: explicit "no topic/no idea" must steer the stage away
    # from generic writing, while baselines stay intact. Negative material
    # statements must never count as existing data or an existing draft.
    assert journey.suggest("三天后交毕业论文，我还没有选题")=="explore"
    assert journey.suggest("今天就要交课程报告，我完全没想法")=="explore"
    for raw in ("我完全没有科研想法","我一点想法都没有","没有任何研究头绪","想法全都没有"):
        assert journey.suggest(raw)=="explore",(raw,journey.suggest(raw))
    assert journey.intake("我完全没有科研想法")["material"]==""
    assert journey.suggest("课程报告下周就要交，可我还不知道写什么，老师说题目随便选")=="write"
    assert journey.intake("有初稿，但还没数据")["material"]=="初稿"
    assert journey.intake("有一些数据了，还没写报告")["material"]=="一些数据"
    assert journey.intake("没有数据，还没有初稿")["material"]==""
    signals=[
        ("有初稿，但还没数据",False,True),
        ("已经写好初稿了，但还没数据",False,True),
        ("有一些数据了，还没写报告",True,False),
        ("有一些实验数据，也写好了一版初稿",True,True),
        ("我没有实验数据",False,False),
        ("尚无初稿",False,False),
        ("没有实验数据，也没有初稿",False,False),
        ("已有文献检索结果，但还没有初稿",False,False),
        ("已经写好一版初稿，想请老师看看",False,True),
        ("上周写了一版初稿，还没有数据",False,True),
        ("初稿已经完成，还没做实验",False,True),
        ("数据已经出来了，但还没开始写",True,False),
        ("我刚采集完数据，还没有报告",True,False),
        ("已收集了一些数据，还没有初稿",True,False),
        ("已导出CSV，准备分析",True,False),
        ("已有问卷结果，可以继续分析",True,False),
        ("已记录检索结果，还需要筛选文献",False,False),
        ("已取得老师同意，还没有数据",False,False),
        # Future plans, conditional material, generic mentions, questions and
        # format names are not evidence of an existing outcome.
        ("等实验数据出来再写报告",False,False),
        ("先做实验，有了数据再写报告",False,False),
        ("希望在明天前有实验数据",False,False),
        ("需要从仪器导出CSV，还没有数据",False,False),
        ("有意义的数据才值得分析",False,False),
        ("处理所有数据之前先清洗",False,False),
        ("老师有没有给数据还不知道",False,False),
        ("本周要写完初稿",False,False),
        ("明天要有初稿",False,False),
        ("计划下周完成初稿",False,False),
        ("初稿周五前要写完",False,False),
        ("如果初稿写好了，就请老师看",False,False),
        ("如果结果出来了就告诉我",False,False),
        ("这门课有初稿要求",False,False),
        ("我有数据吗？",False,False),
    ]
    for raw,data_expected,draft_expected in signals:
        signal=dict(request=raw,brief=journey.intake(raw))
        assert planner.has_data(signal)==data_expected,(raw,signal,planner.has_data(signal))
        assert planner.has_draft(signal)==draft_expected,(raw,signal,planner.has_draft(signal))
    # A draft is already useful work even when the current phase selection is
    # earlier than writing. Every non-outcome phase uses the same review track.
    raw="已经写好初稿了，想请老师看看"
    for kind in journey.KINDS:
        for stage in journey.STAGES:
            draft=dict(stage=stage,kind=kind,request=raw,brief=journey.intake(raw),
                       schedule=planner.create({"due":(start+timedelta(days=30)).isoformat()},start))
            marks,message=planner.milestones(draft,start)
            steps,dates,done=planner.plan(draft,start)
            assert dates==sorted(dates) and len(steps)==4 and len(done)==4
            if stage=="outcome":
                assert marks[0][0]=="完成预演" and "已有初稿" not in planner.policy_explain(draft,start)
                continue
            assert steps[0][0]=="审阅已有草稿" and marks[0][0]=="完成草稿审阅",(kind,stage,marks,steps)
            assert "补充证据并修订" in [label for label,_ in marks] and "完成初稿" not in [label for label,_ in marks]
            policy=planner.policy_explain(draft,start)
            assert "已有初稿" in policy and "审阅" in policy and "科学结论" in policy
    assert any("普通重开不移动起点" in item for item in planner.ASSUMPTIONS)
    w=warnings("实验报告","explore",2,"已经有一些数据了，还没有选题","一些数据")
    assert w[0]["title"]=="只剩 2 天，已有实验数据但实验报告还在起步阶段" and "不必重做实验" in w[0]["text"]
    assert "尚无可用实验数据" not in str(w)
    future=warnings("实验报告","experiment",1,"等实验数据出来再写报告")
    assert future[0]["title"]=="明天截止，实验报告尚无可用数据",future
    planned_draft=warnings("课程报告","write",2,"本周要写完初稿")
    assert planned_draft[0]["title"]=="只剩 2 天，尚未形成初稿",planned_draft
    planned=dict(stage="explore",kind="实验报告",request="等实验数据出来再写报告",
                 brief=journey.intake("等实验数据出来再写报告"),schedule=planner.create({"due":(start+timedelta(days=1)).isoformat()},start))
    steps,_,_=planner.plan(planned,start)
    assert steps[0][0]!="核对已有数据"
    assert "已有" not in future[0]["title"] and "已有" not in planned_draft[0]["title"]
    print("Novice wording, negation, cross-stage review track and data-aware early advice OK")

    with TemporaryDirectory() as tmp,patch.object(studio,"date",Clock):
        folder=Path(tmp)
        d=studio.action(folder,"create",dict(stage="explore",kind="课程报告",
            raw="我还没想法",title="旧项目模拟",end="2027-01-01"))
        path=folder/d["id"]/"journey.json"
        data=studio.lab.read(path)
        data["schedule"]={"start":"2026-12-15","end":"2027-01-01","progress":{"explore":[True,False,False,False]},
                          "custom":{"explore":{"1":["自选任务","自选标准"]}}}
        studio.lab.write(path,data)
        before=path.read_bytes()
        opened=studio.action(folder,"open",{"id":d["id"]})
        assert opened["dates"][-1]=="2026-12-18" and opened["done"][0]
        assert opened["steps"][1][0]=="自选任务" and path.read_bytes()==before
        # A tight plan still creates; warnings are advice, never a creation gate.
        urgent=studio.action(folder,"create",dict(stage="explore",kind="毕业论文",
            raw="三天后交毕业论文，我还没有选题",title="紧迫期限也可创建",end="2026-12-18"))
        assert urgent["roadmap"]["warnings"][0]["level"]=="tight" and urgent["steps"]
        # A legacy project with material data keeps custom tasks and progress across reopen.
        d2=studio.action(folder,"create",dict(stage="experiment",kind="实验报告",
            raw="已有实验数据，准备写报告",title="旧数据项目",end="2026-12-18"))
        path2=folder/d2["id"]/"journey.json"
        old=studio.lab.read(path2)
        old["schedule"]["progress"]["experiment"]=[True,True,False,False]
        old["schedule"].setdefault("custom",{})["experiment"]={"2":["旧版自选分析","保留这条标准"]}
        studio.lab.write(path2,old); frozen=path2.read_bytes()
        reopened=studio.action(folder,"open",{"id":d2["id"]})
        assert reopened["done"][:2]==[True,True] and reopened["steps"][2][0]=="旧版自选分析"
        assert reopened["roadmap"]["warnings"][0]["title"]=="只剩 3 天，已有实验数据"
        assert path2.read_bytes()==frozen
    print("Legacy read-only reopen, custom/progress preservation and non-blocking tight creation OK")


def browser_test(http,folder,shots):
    with sync_playwright() as engine:
        browser=engine.chromium.launch(channel="msedge",headless=True)
        page=browser.new_page(viewport=dict(width=1280,height=900))
        page.set_default_timeout(7000)
        page.goto("http://"+http.local)
        page.fill("#raw","一月一号之前完成毕业论文，目前还没有选题")
        page.click("#start")
        page.select_option("#stage","explore")
        assert page.input_value("#due")=="2027-01-01"
        assert page.is_enabled("#kind") and page.locator("#kind option").count()==6
        page.select_option("#kind","毕业论文")
        preview=page.locator("#previewDates")
        page.wait_for_selector("#previewDates:has-text('时间是怎么分配的')")
        text=preview.inner_text()
        for expected in ("2026-12-17","2026-12-23","2026-12-28","2026-12-29","2027-01-01","当前阶段的四步","现在开始","这些日期怎么估的"):
            assert expected in text,(expected,text)
        if shots:
            page.screenshot(path=str(shots/"schedule.png"),full_page=True,animations="disabled")
        page.click("#create")
        page.wait_for_selector("#steps:has-text('2026-12-17')")
        assert "2027-01-01" not in page.inner_text("#steps")
        for day in ("2026-12-23","2026-12-28","2026-12-29","2027-01-01"):
            assert day in page.inner_text("#deliveryDates")
        assert "时间是怎么分配的" in page.inner_text("#deliveryDates")
        page.check("#steps input")
        page.fill("#draft","synthetic note")
        page.click("#back")
        page.click("#projects button")
        page.wait_for_selector("#deliveryDates:has-text('毕业论文')")
        assert page.locator("#steps input").first.is_checked()
        assert page.input_value("#draft")=="synthetic note"
        page.select_option("#phase","write")
        page.wait_for_selector("#heading:has-text('毕业论文')")
        assert "摘要与关键词" in page.input_value("#draft")
        page.fill("#deadline","2026-01-01")
        page.wait_for_selector("#deliveryDates:has-text('已过')")
        page.fill("#deadline","2027-01-01")
        page.wait_for_selector("#deliveryDates:has-text('2026-12-29')")
        page.select_option("#phase","explore")
        page.wait_for_selector("#steps:has-text('2026-12-17')")
        assert page.input_value("#draft")=="synthetic note"
        assert page.locator("#steps input").first.is_checked()
        tight=browser.new_page(viewport=dict(width=1280,height=900))
        tight.set_default_timeout(7000)
        tight.goto("http://"+http.local)
        tight.fill("#raw","三天后交毕业论文，我还没有选题")
        tight.click("#start")
        tight.wait_for_selector("#previewDates:has-text('期限提醒')")
        assert tight.input_value("#stage")=="explore" and tight.input_value("#kind")=="毕业论文"
        tight_preview=tight.inner_text("#previewDates")
        assert "只剩 3 天，毕业论文还没选题" in tight_preview and "时间是怎么分配的" in tight_preview
        assert "已有实验数据" not in tight_preview
        tight.click("#create")
        tight.wait_for_selector("#deliveryDates:has-text('只剩 3 天，毕业论文还没选题')")
        assert "缩小" in tight.inner_text("#deliveryDates") and tight.is_enabled("#save")
        tight.close()
        browser.close()
    print("Preview, reopen, past year warning, deadline edit and thesis OK")


if __name__=="__main__":
    check()
    with TemporaryDirectory() as tmp,patch.object(studio,"date",Clock),studio.server(Path(tmp)) as http:
        Thread(target=http.serve_forever,daemon=True).start()
        try:
            browser_test(http,Path(tmp),Path(sys.argv[1]) if len(sys.argv)>1 else None)
        finally:
            http.shutdown()
