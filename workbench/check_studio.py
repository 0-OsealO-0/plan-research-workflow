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
        with patch.object(dsh_local,"ask",return_value=dict(answer="据摘录“仅有两次观察”，证据有限。")) as mock:
            page.click("#lab")
            page.click("#discuss")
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


if __name__=="__main__":
    with TemporaryDirectory() as folder,studio.server(Path(folder)) as http:
        Thread(target=http.serve_forever,daemon=True).start()
        try:
            check(Path(folder),"http://"+http.local,Path(sys.argv[1]) if len(sys.argv)>1 else None)
        finally:
            http.shutdown()
    print("studio OK")
