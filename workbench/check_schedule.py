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
    for stage in journey.STAGES:
        for span in (-1,0,1,2,3,7,17,90,365):
            stop=start+timedelta(days=span)
            data=dict(stage=stage,kind="毕业论文",schedule=planner.create({"due":stop.isoformat()},start))
            marks,_=planner.milestones(data,start)
            _,dates,_=planner.plan(data,start)
            if span<0:
                assert not marks and not any(dates)
                continue
            assert dates==sorted(dates) and dates[0]==start
            assert [t for _,t in marks]==sorted(t for _,t in marks)
            assert marks[-1][1]==stop
            if span:
                assert dates[-1]<stop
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
        assert opened["dates"][-1]=="2026-12-17" and opened["done"][0]
        assert opened["steps"][1][0]=="自选任务" and path.read_bytes()==before
    print("Legacy read-only reopen and 6 stages x 9 deadlines OK")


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
        page.wait_for_selector("#previewDates:has-text('2026-12-17')")
        if shots:
            page.screenshot(path=str(shots/"schedule.png"),full_page=True,animations="disabled")
        page.click("#create")
        page.wait_for_selector("#steps:has-text('2026-12-17')")
        assert "2027-01-01" not in page.inner_text("#steps")
        for day in ("2026-12-24","2026-12-28","2026-12-31","2027-01-01"):
            assert day in page.inner_text("#deliveryDates")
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
        page.wait_for_selector("#deliveryDates:has-text('2026-12-31')")
        page.select_option("#phase","explore")
        page.wait_for_selector("#steps:has-text('2026-12-17')")
        assert page.input_value("#draft")=="synthetic note"
        assert page.locator("#steps input").first.is_checked()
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
