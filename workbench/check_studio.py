"""Headless Edge acceptance using only temporary projects."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import sys
import json
from unittest.mock import patch
import dsh_local
import studio
import projects
import manuscript_io
from playwright.sync_api import sync_playwright


def check(root, url, shots):
    with sync_playwright() as p:
        b=p.chromium.launch(channel="msedge",headless=True)
        page=b.new_page(viewport=dict(width=1280,height=820))
        page.set_default_timeout(4500)
        page.on("pageerror",lambda e: print(e))
        page.on("response",lambda r: print(r.status,r.url) if r.status>=400 else None)
        def shot(name):
            if shots:
                page.screenshot(path=str(shots/("studio-"+name+".png")),full_page=True)
        page.goto(url)
        page.wait_for_selector("#examples button")
        shot("home")
        assert not page.is_visible("#recent")
        page.set_viewport_size(dict(width=360,height=760))
        shot("phone")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.click("#start")
        page.wait_for_selector("#topics button:focus")
        page.keyboard.press("Enter")
        page.wait_for_selector("#raw:focus")
        page.click("#start")
        page.wait_for_selector("#title:focus")
        assert page.input_value("#stage")=="explore"
        page.click("#change")
        page.wait_for_selector("#raw:focus")
        page.fill("#raw","")
        page.set_viewport_size(dict(width=1280,height=820))
        page.set_input_files("#profileFile",dict(name="profile.json",mimeType="application/json",
            buffer=json.dumps({"profile":{"major":"电子信息","school":"不选学校","extra":"忽略"}}).encode()))
        page.click("#applyProfile")
        page.wait_for_selector("#profilePane",state="hidden")
        page.click("#examples button")
        page.focus("#raw")
        page.keyboard.press("Control+Enter")
        page.wait_for_selector("#title:focus")
        page.keyboard.press("Escape")
        page.wait_for_selector("#raw:focus")
        assert "课程论文" in page.input_value("#raw")
        page.keyboard.press("Control+Enter")
        page.fill("#title","语音降噪与音色保留")
        shot("plan")
        page.click("#create")
        page.wait_for_selector("#steps label")
        assert page.locator("#phase").input_value()=="write"
        body="## 研究问题\n改变平均窗宽，语音里的短促变化还能保留多少？\n## 方法\n用同一段合成信号，比较不同窗宽下的重建误差与处理时间。\n## 结果\n平均耗时为19ms。"
        page.fill("#draft",body)
        page.keyboard.press("Alt+j")
        page.keyboard.press("Control+End")
        page.keyboard.press("Control+s")
        page.wait_for_selector("main:not([inert]) #draft:focus")
        assert page.locator("#draft").evaluate("e=>e.selectionStart===e.value.length")
        page.check("#steps input")
        page.wait_for_selector("#state:has-text('已保存')")
        page.select_option("#phase","idea")
        page.wait_for_selector("#heading:has-text('研究笔记')")
        page.select_option("#phase","write")
        page.wait_for_selector("#heading:has-text('课程报告')")
        assert "19ms" in page.input_value("#draft")
        assert page.locator("#steps input").first.is_checked()
        page.click("#personalize summary")
        page.fill("#taskName","核对信号来源")
        page.fill("#criterion","写清采样率和来源")
        page.click("#applyStep")
        page.wait_for_selector("#today:has-text('核对信号来源')")
        page.click("#mentor")
        page.wait_for_selector("#advice:has-text('核对信号来源')")
        assert "采样率" in page.inner_text("#standard")
        page.click("#editing")
        page.select_option("#phase","idea")
        page.wait_for_selector("#heading:has-text('研究笔记')")
        assert "核对信号来源" not in page.inner_text("#steps")
        page.select_option("#phase","write")
        page.wait_for_selector("#today:has-text('核对信号来源')")
        assert page.locator("#steps input").first.is_checked()
        page.click("#personalize summary")
        page.click("#defaultStep")
        page.wait_for_selector("#today:has-text('列提纲')")
        assert "19ms" in page.input_value("#draft")
        shot("writing")
        page.click("summary:text('课程要求与实验记录')")
        page.fill("#records","平均耗时=12ms")
        page.click("#diagnose")
        page.wait_for_selector("#report")
        assert "不一致" in page.inner_text("#report")
        with page.expect_download() as download:
            page.click("#download")
        out=root/"test.docx"
        download.value.save_as(out)
        assert manuscript_io.load(out)[0].strip()==body
        page.fill("#draft","new")
        page.set_input_files("#file",out)
        page.click("#replace")
        page.wait_for_selector("#importer",state="hidden")
        page.click("#back")
        page.click("#projects button")
        page.wait_for_selector("#heading:has-text('课程报告')")
        assert "19ms" in page.input_value("#draft")
        page.click("#structure")
        page.select_option("#sections",index=1)
        page.click("#up")
        page.wait_for_selector("main:not([inert])")
        assert page.input_value("#draft").startswith("## 方法")
        page.click("#down")
        page.wait_for_selector("main:not([inert])")
        page.focus("#draft")
        page.keyboard.press("Control+End")
        page.fill("#ref","课堂实验记录（合成示例）")
        page.click("#cite")
        page.wait_for_selector("main:not([inert])")
        assert "[1] 课堂实验记录" in page.input_value("#draft")
        page.click("#archive")
        page.click("#checkpoint")
        page.wait_for_selector("main:not([inert])")
        assert "[1]" in page.inner_text("#past")
        page.fill("#draft","覆盖测试")
        page.click("#recover")
        page.wait_for_selector("#archivePane",state="hidden")
        assert "[1]" in page.input_value("#draft")
        page.click("#lab")
        page.click("#run")
        page.wait_for_selector("#chart div")
        assert page.locator("#chart div").count()==5
        assert "5 点" in page.inner_text("#interpret")
        shot("lab")
        for width in (320,390,760):
            page.set_viewport_size(dict(width=width,height=740))
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),("lab",width)
        page.set_viewport_size(dict(width=1280,height=820))
        page.select_option("#dataset","csv")
        page.set_input_files("#csv",dict(name="测量.csv",mimeType="text/csv",
            buffer=("测量,参考\n"+"1,1\n2,2\n"*10).encode()))
        page.wait_for_selector("#rows:has-text('20')")
        page.select_option("#reference","参考")
        page.fill("#unit","V")
        page.fill("#windows","1,3")
        page.click("#run")
        page.wait_for_selector("#origin:has-text('本地数据')")
        assert page.locator("#chart div").count()==2
        page.click("#record")
        page.wait_for_selector("#records")
        assert "1 点RMSE=0V" in page.input_value("#records")
        with patch.object(dsh_local,"probe",return_value=dict(ready=True,message="测试环境")) as probe, patch.object(dsh_local,"ask",return_value=dict(answer="据摘录“仅有两次观察”，证据有限。")) as mock:
            page.click("#lab")
            probe.return_value=dict(ready=False,message="未找到 Node.js")
            page.click("#discuss")
            page.select_option("#channel","dsh")
            page.click("#prepare")
            page.wait_for_selector("#consent")
            assert page.is_disabled("#send") and not mock.called
            assert page.text_content("#prefix")==dsh_local.PREFIX
            page.click("#dismiss")
            probe.return_value=dict(ready=True,message="模拟依赖已安装")
            page.click("#probe")
            page.wait_for_selector("#availability:has-text('模拟依赖已安装')")
            page.click("#prepare")
            page.wait_for_selector("#consent")
            spec=json.loads(page.inner_text("#spec"))
            summary=spec["context"]["实验摘要"]
            assert summary["指标"]=="RMSE" and len(summary["比较结果"])==2
            assert summary["有效样本数"]==18 and summary["来源"]=="本地数据"
            assert "测量" not in page.inner_text("#spec") and "19ms" not in page.inner_text("#spec")
            assert not mock.called
            page.fill("#question","哪组更好？")
            assert not page.is_visible("#consent")
            page.click("#prepare")
            page.click("#send")
            page.wait_for_selector("#retain")
            assert mock.call_count==1
            assert mock.call_args.args[0]["context"]["实验摘要"]==summary
            assert "实验记录" in page.inner_text("#reply")
            previous=page.inner_text("#reply")
            mock.side_effect=dsh_local.DshFailure("等待 DSH 超过 240 秒")
            page.fill("#question","还能比较什么？")
            page.click("#prepare")
            page.click("#send")
            page.wait_for_selector("#retry")
            assert mock.call_count==2 and "240 秒" in page.inner_text("#sendState")
            assert page.inner_text("#reply")==previous
            assert page.input_value("#question")=="还能比较什么？"
            page.click("#retry")
            page.wait_for_selector("#consent")
            assert mock.call_count==2
            page.click("#dismiss")
            mock.side_effect=None
            mock.reset_mock()
            page.select_option("#mode",index=2)
            page.fill("#question","能否外推？")
            page.fill("#source","模拟记录")
            page.fill("#excerpt","仅有两次观察")
            page.click("#prepare")
            page.wait_for_selector("#consent")
            assert "实验摘要" not in page.inner_text("#spec")
            assert not mock.called and "19ms" not in page.inner_text("#spec")
            page.click("#dismiss")
            assert not mock.called
            page.click("#prepare")
            page.click("#send")
            page.wait_for_selector("#retain")
            assert mock.call_count==1 and "均见于" in page.inner_text("#reply")
            page.click("#retain")
            page.wait_for_selector("#retain",state="hidden")
            assert "模拟记录" in page.text_content("#saved")
        for width in [320,390,830]:
            page.set_viewport_size(dict(width=width,height=800))
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.set_viewport_size(dict(width=1280,height=820))
        page.click("#bridge")
        page.fill("#summary","合成练习")
        page.click("#seePacket")
        page.wait_for_selector("#getPacket")
        with page.expect_download() as packet:
            page.click("#getPacket")
        parsed=json.loads(packet.value.path().read_text(encoding="utf8"))
        assert set(parsed["payload"])=={"stage","title","summary"}
        page.fill("#summary","更新")
        assert not page.is_visible("#getPacket")
        path=next(root.glob("*/journey.json"))
        assert projects.read(path)["profile"]=={"major":"电子信息"}
        assert list(path.parent.glob("draft-backups/*.json"))
        obj=projects.read(path)
        obj["external"]="外部更新"
        projects.write(path,obj)
        page.fill("#draft","冲突稿")
        page.click("#save")
        page.wait_for_selector("#error")
        assert "未覆盖" in page.inner_text("#error")
        assert projects.read(path)==obj
        b.close()


def three_paths(folder,url,shots=None):
    """Separate synthetic projects, from intake through reopen and DOCX export."""
    cases=[
        ("新手", "两周后交课程报告，还没选题", "write"),
        ("数据", "已有实验数据，先分析 CSV", "experiment"),
        ("文稿", "我有课程报告初稿，帮我修改", "write"),
    ]
    with sync_playwright() as engine:
        browser=engine.chromium.launch(channel="msedge",headless=True)
        for name,request,phase in cases:
            page=browser.new_page(viewport=dict(width=900,height=780))
            page.set_default_timeout(7000)
            page.goto(url)
            if name=="新手":
                page.fill("#raw",request)
            else:
                page.get_by_text("已有数据" if name=="数据" else "已有初稿",exact=True).click()
            page.click("#start")
            page.fill("#title",name)
            page.click("#create")
            page.wait_for_selector("#steps label")
            assert page.input_value("#phase")==phase
            if name=="新手":
                page.click("#goFirst")
                page.wait_for_selector("#draft:focus")
                assert page.input_value("#deadline")
                body="## 选题\n教室位置会影响网络延迟吗？\n## 方法\n同一设备在两个座位交替测量。"
            elif name=="数据":
                assert "核对已有数据" in page.inner_text("#steps")
                if shots:
                    page.screenshot(path=str(shots/"studio-start.png"),animations="disabled")
                page.fill("#draft","保留实验笔记")
                page.click("#goFirst")
                page.wait_for_selector("#upload")
                assert page.input_value("#dataset")=="csv"
                page.set_input_files("#csv",dict(name="数列.csv",mimeType="text/csv",
                    buffer=("输入,基线\n"+"1,1\n2,2\n"*12).encode()))
                page.wait_for_selector("#rows:has-text('24')")
                page.select_option("#reference","基线")
                page.fill("#windows","1,3")
                page.fill("#unit","V")
                page.click("#run")
                page.wait_for_selector("#delta:has-text('基准为零')")
                page.select_option("#baseline","1")
                assert "降低100%" in page.inner_text("#delta")
                if shots:
                    page.locator("#results").screenshot(path=str(shots/"compare.png"))
                page.select_option("#metric","输出均值")
                assert "%" not in page.inner_text("#delta")
                page.select_option("#metric","RMSE")
                page.click("#record")
                page.wait_for_selector("#records")
                assert page.input_value("#format")=="实验报告"
                assert "1 点RMSE=0V" in page.input_value("#records")
                body="## 结果\n1 点RMSE为0V。"
            else:
                original=folder/"original.docx"
                manuscript_io.export(original,"## 方法\n原始文本")
                before=original.read_bytes()
                with page.expect_file_chooser() as chooser:
                    page.click("#goFirst")
                chooser.value.set_files(original)
                page.click("#replace")
                page.wait_for_selector("#importer",state="hidden")
                assert "原始文本" in page.input_value("#draft")
                body="## 方法\n修订文本"
            page.fill("#draft",body)
            if name=="数据":
                page.click("#ledger summary")
                page.click("#audit")
                page.wait_for_selector("#sourceChoice")
                page.select_option("#sourceChoice",label=next(t for t in page.locator("#sourceChoice option").all_text_contents() if t.startswith("RMSE")))
                assert "1 点 RMSE=0" in page.inner_text("#measure")
                page.locator("#draft").evaluate("e=>e.setSelectionRange(5,e.value.length)")
                page.click("#linkClaim")
                page.wait_for_selector("#claims:has-text('待核查')")
                page.click("#diagnose")
                page.wait_for_selector("#report:has-text('1 条需复核')")
                page.get_by_text("定位原句",exact=True).click()
                assert page.locator("#draft").evaluate("e=>e.value.slice(e.selectionStart,e.selectionEnd)")=="1 点RMSE为0V。"
                page.get_by_text("去核对证据",exact=True).click()
                page.locator("#claims button").first.click()
                page.wait_for_selector("#claims:has-text('本人已核对')")
                page.fill("#draft",body.replace("0V","9V"))
                page.click("#audit")
                page.wait_for_selector("#claims:has-text('原句已改动')")
                page.fill("#draft",body)
            page.click("#diagnose")
            page.wait_for_selector("#report")
            assert "不一致" not in page.inner_text("#report")
            page.click("#back")
            page.locator("#projects button").filter(has_text=name).first.click()
            page.wait_for_selector("#draft")
            assert page.input_value("#draft")==body
            # A reopened project starts with one guided action; saving a draft
            # must not make the newcomer's next step disappear.
            assert page.is_visible("#welcome")
            assert page.locator("#goFirst").inner_text().strip()
            if name=="数据":
                page.click("#ledger summary")
                page.click("#audit")
                page.wait_for_selector("#claims:has-text('本人已核对')")
                key=page.input_value("#sourceChoice").split("/")[0]
                sample=next(folder.glob("*/runs/"+key+"/data.csv"))
                import json
                run=sample.parent/"run.json"
                original_run=run.read_bytes()
                altered=json.loads(original_run)
                altered["metrics"][0]["RMSE"]["value"]=9
                run.write_text(json.dumps(altered),encoding="utf8")
                page.click("#audit")
                page.wait_for_selector("#claims:has-text('证据失效')")
                assert page.locator("#sourceChoice option").count()==0
                run.write_bytes(original_run)
                page.click("#audit")
                page.wait_for_selector("#claims:has-text('本人已核对')")
                sample.write_bytes(b"changed")
                page.click("#audit")
                page.wait_for_selector("#claims:has-text('证据失效')")
                assert page.locator("#claims button").count()==1
                assert page.input_value("#draft")==body
                page.click("#download")
                page.wait_for_selector("#report:has-text('证据失效')")
                page.wait_for_selector("#exportAnyway")
                if shots:
                    page.locator("#report").screenshot(path=str(shots/"preflight.png"))
            with page.expect_download() as download:
                page.click("#exportAnyway" if name=="数据" else "#download")
            dest=folder/(name+".docx")
            download.value.save_as(dest)
            assert manuscript_io.load(dest)[0].strip()==body
            if name=="文稿":
                assert before==original.read_bytes()
            if name=="数据":
                page.select_option("#phase","experiment")
                page.wait_for_selector("#heading:has-text('研究笔记')")
                assert page.input_value("#draft")=="保留实验笔记"
            page.close()
            print(name,"OK")
        browser.close()


if __name__=="__main__":
    with TemporaryDirectory() as folder,studio.server(Path(folder)) as http:
        Thread(target=http.serve_forever,daemon=True).start()
        try:
            check(Path(folder),"http://"+http.local,Path(sys.argv[1]) if len(sys.argv)>1 else None)
            three_paths(Path(folder),"http://"+http.local,Path(sys.argv[1]) if len(sys.argv)>1 else None)
        finally:
            http.shutdown()
    print("studio OK")
