"""Synthetic only. Even unintended DSH calls fail closed under the module patch."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import sync_playwright

import dsh_local
import projects
import studio
import studio_tools


def expect_blocked(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("unexpected context accepted")


def boundaries(root):
    data=dict(stage="write",kind="课程报告",pages={},materials=[],coach_notes=[dict(text="旧笔记")])
    for i in range(4):
        studio_tools.update_turn(data,dict(cmd="remember",question=f"问题{i}",answer=f"建议{i}",history=[]))
    choices=[dict(turn=n["turn"],answer=False) for n in studio_tools.turns(data)]
    query=dict(mode=0,question="下一步？",source="",excerpt="",history=choices[:3])
    assert len(studio_tools.mentor_spec(data,query)["context"]["引用轮次"])==3
    for invalid in (choices,choices[:1]*2,[dict(turn="unknown",answer=True)]):
        expect_blocked(lambda:studio_tools.mentor_spec(data,dict(query,history=invalid)))
    for variant in (dict(stage="read"),dict(kind="毕业论文"),dict(coach_notes=[])):
        expect_blocked(lambda:studio_tools.mentor_spec(dict(data,**variant),query))
    for mode in [1,2,3]:
        expect_blocked(lambda:studio_tools.mentor_spec(data,dict(query,mode=mode)))
    project=root/"sample"
    preview=studio_tools.mentor_spec(data,dict(query,progress=True))
    tickets=studio.Confirmations()
    ticket=tickets.issue(project,preview)
    data["schedule"]["progress"]["课程报告"][0]=True
    changed=studio_tools.mentor_spec(data,dict(query,progress=True))
    expect_blocked(lambda:tickets.consume(project,dict(ticket=ticket,confirmed=changed)))
    expect_blocked(lambda:tickets.consume(project,dict(ticket=ticket,confirmed=preview)))


def check(root,url,mock,shots):
    with sync_playwright() as driver:
        browser=driver.chromium.launch(channel="msedge",headless=True)
        page=browser.new_page(viewport=dict(width=1280,height=920))
        page.set_default_timeout(7000)
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(url)
        page.fill("#raw","电子信息专业，下周交课程报告。未选中的原始要求。")
        page.click("#start")
        page.fill("#title","合成课程报告")
        page.click("#create")
        page.fill("#draft","不应发送的私人草稿占位符")
        page.click("#mentor")
        page.wait_for_selector("#continuity")
        page.select_option("#channel","dsh")
        q="降噪后如何量化音色变化？"
        answer="比较频谱差异，并保留未处理的对照。"
        mock.return_value={"answer":answer}
        page.fill("#question",q)
        def preview():
            page.click("#prepare")
            page.wait_for_selector("#consent")
            return json.loads(page.text_content("#spec"))
        initial=preview()
        assert initial["context"]=={"问题":q} and not mock.called
        page.click("#send")
        page.wait_for_selector("#retain")
        assert mock.call_count==1 and mock.call_args.args[0]==initial
        path=next(root.glob("*/journey.json"))
        assert not projects.read(path).get("coach_notes")
        page.click("#retain")
        page.wait_for_selector("#turns section")
        assert page.inner_text("#unresolved").startswith("1")
        page.click("#back")
        page.click("#projects button")
        page.check("#steps input")
        page.click("#mentor")
        page.wait_for_selector("#turns section")
        question="完成第一步后，下一步具体怎么做？"
        page.fill("#question",question)
        assert preview()["context"]=={"问题":question}
        page.check("[data-turn]")
        assert not page.is_visible("#consent")
        minimal=preview()["context"]
        assert minimal["引用轮次"]==[dict(编号="R1",问题=q,状态="待解决")]
        assert answer not in str(minimal) and "当前进度" not in minimal
        page.check(".withAnswer")
        page.check("#shareProgress")
        expanded=preview()
        assert expanded["context"]["当前进度"]["已完成"]==[1]
        assert answer in str(expanded) and "占位符" not in str(expanded) and "未选中的原始要求" not in str(expanded)
        assert mock.call_count==1
        page.click("#dismiss")
        assert mock.call_count==1
        if shots:
            page.locator("#mentorPane").screenshot(path=str(shots/"studio-mentor32.png"))
        page.set_viewport_size(dict(width=360,height=800))
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.set_viewport_size(dict(width=1280,height=920))
        mock.side_effect=dsh_local.DshFailure("模拟超时")
        preview()
        page.click("#send")
        page.wait_for_selector("#retry")
        assert page.input_value("#question")==question and mock.call_count==2
        assert len(projects.read(path)["coach_notes"])==1
        page.click("#retry")
        page.wait_for_selector("#consent")
        assert mock.call_count==2
        mock.side_effect=None
        mock.return_value={"answer":"根据 [R1]，把未处理频谱作为对照，再列出指标。"}
        page.click("#send")
        page.wait_for_selector("#retain")
        assert mock.call_args.args[0]==expanded and mock.call_count==3
        assert not page.is_checked("[data-turn]") and not page.is_checked("#shareProgress")
        page.click("#retain")
        page.wait_for_selector("#turns section:nth-child(2)")
        notes=projects.read(path)["coach_notes"]
        assert notes[1]["references"]==[notes[0]["turn"]]
        page.locator("#turns button").last.click()
        page.wait_for_selector("#unresolved:has-text('1 个')")
        assert projects.read(path)["coach_notes"][0]["resolved"]
        page.locator("#turns button").last.click()
        page.wait_for_selector("#unresolved:has-text('2 个')")
        page.locator("[data-turn]").last.check()
        page.fill("#question","不应跨模式出现")
        page.select_option("#mode",index=1)
        assert page.input_value("#question")=="" and not page.is_visible("#continuity")
        page.fill("#question","如何选题")
        assert "引用轮次" not in preview()["context"]
        page.select_option("#mode",index=0)
        assert not page.is_visible("#consent")
        assert page.input_value("#question")=="不应跨模式出现"
        assert not page.locator("[data-turn]").last.is_checked()
        assert not errors,errors
        page.fill("#question","重启后不要保留的草稿")
        page.check("[data-turn]")
        old=preview()
        ticket=http.confirmations.issue(path.parent,old)
        page.close()
        http.shutdown()
        with studio.server(root) as fresh:
            expect_blocked(lambda:fresh.confirmations.consume(path.parent,dict(ticket=ticket,confirmed=old)))
            Thread(target=fresh.serve_forever,daemon=True).start()
            try:
                page=browser.new_page()
                page.set_default_timeout(7000)
                page.goto("http://"+fresh.local)
                page.click("#projects button")
                page.click("#mentor")
                page.wait_for_selector("#unresolved:has-text('2 个')")
                assert page.input_value("#question")=="" and not page.is_visible("#consent")
                assert page.locator("#continuity input:checked").count()==0
                page.select_option("#channel","dsh")
                page.fill("#question","从头开始")
                assert preview()["context"]=={"问题":"从头开始"} and mock.call_count==3
            finally:
                fresh.shutdown()
        browser.close()


if __name__=="__main__":
    import sys
    with TemporaryDirectory() as d,studio.server(Path(d)) as http:
        boundaries(Path(d))
        Thread(target=http.serve_forever,daemon=True).start()
        try:
            with patch.object(dsh_local,"probe",return_value=dict(ready=True,message="模拟环境")), patch.object(dsh_local,"ask") as mock:
                check(Path(d),"http://"+http.local,mock,Path(sys.argv[1]) if len(sys.argv)>1 else None)
        finally:
            http.shutdown()
    print("continuity OK")
