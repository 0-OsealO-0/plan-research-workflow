"""Headless Edge acceptance using only temporary projects."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import sys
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
        page.click("#examples button")
        page.click("#start")
        page.fill("#title","语音降噪与音色保留")
        page.click("#create")
        page.wait_for_selector("#steps label")
        assert page.locator("#phase").input_value()=="write"
        body="## 研究问题\n改变平均窗宽，语音里的短促变化还能保留多少？\n## 方法\n用同一段合成信号，比较不同窗宽下的重建误差与处理时间。\n## 结果\n平均耗时为19ms。"
        page.fill("#draft",body)
        page.check("#steps input")
        page.wait_for_selector("#state:has-text('已保存')")
        page.select_option("#phase","idea")
        page.wait_for_selector("#heading:has-text('研究笔记')")
        page.select_option("#phase","write")
        page.wait_for_selector("#heading:has-text('课程报告')")
        assert "19ms" in page.input_value("#draft")
        assert page.locator("#steps input").first.is_checked()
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
        for width in [390,830]:
            page.set_viewport_size(dict(width=width,height=800))
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        path=next(root.glob("*/journey.json"))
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
