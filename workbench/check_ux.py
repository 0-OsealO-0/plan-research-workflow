"""UX-02 offline browser acceptance with synthetic projects and no real model.

Edge runs against a temporary local server. Only loopback requests are allowed;
all input, records and file fixtures below are invented for this check.
Set YJ_UX_SHOTS to a directory to keep desktop/360px screenshots.
"""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlparse
import json
import os
import sys

import research_guide as guided
import journey as j
import planner
import studio
from playwright.sync_api import sync_playwright

TODAY = date(2026, 12, 15)
SHOTS = Path(os.environ["YJ_UX_SHOTS"]) if os.environ.get("YJ_UX_SHOTS") else None


def shot(page, name):
    if not SHOTS:
        return
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / name), full_page=True)


def open_workspace(page):
    page.wait_for_selector("#workspace:not([hidden])")
    page.wait_for_selector("#steps label", state="attached")


def new_offline_page(browser, url, width=1200, height=960):
    context = browser.new_context(viewport={"width": width, "height": height})
    blocked = []

    def route_only_local(route):
        host = urlparse(route.request.url).hostname
        if host in ("127.0.0.1", "localhost"):
            route.continue_()
        else:
            blocked.append(route.request.url)
            route.abort()

    context.route("**/*", route_only_local)
    page = context.new_page()
    page.set_default_timeout(9000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    return context, page, blocked, errors


def begin(page, raw, title):
    page.goto(page.url)
    page.wait_for_selector("#raw")
    page.fill("#raw", raw)
    page.click("#start")
    page.wait_for_selector("#title:focus")
    page.fill("#title", title)
    page.click("#create")
    open_workspace(page)


def reopen(page, title):
    page.goto(page.url)
    page.wait_for_selector("#recent:not([hidden])")
    page.locator("#projects button", has_text=title).click()
    open_workspace(page)


def enter_guide(page):
    page.wait_for_selector("#welcome:not([hidden])")
    assert page.locator("#welcome button.main:visible").count() == 1
    page.click("#goFirst")
    page.wait_for_selector("#guideInput:focus")
    page.wait_for_selector("#guideStudio:not([hidden]) #guideBody:not([hidden])")
    assert not page.is_visible("#importer") and not page.is_visible("#upload")
    assert "guiding" in page.get_attribute("#workspace", "class")
    assert not page.is_visible("#count"), "legacy phase checklist competes with the guided progress"
    assert page.is_visible("#phase"), "manual stage navigation stays available while guiding"


def write_step(page, value):
    page.fill("#guideInput", value)
    with page.expect_response(lambda r: r.url.endswith("/guideSave") and r.request.method == "POST") as response:
        page.click("#guideSave")
    assert response.value.status == 200, response.value.text()
    page.wait_for_function("() => !guideBusy")
    assert page.input_value("#draft").count(value) >= 1


def scenario_one(browser, url):
    """No idea: pick a real topic button -> observe -> next -> reopen -> resume -> advance."""
    context, page, blocked, errors = new_offline_page(browser, url)
    page.wait_for_selector("#topics button")
    # The optional Xian narrative is visible before any profile/project work.
    home = page.inner_text("#home")
    brand = page.inner_text(".brandBridge")
    assert "发现值得探索的方向" in brand and "让每一次好奇都有迹可循" in brand
    assert "没去过先见，也完全可以使用研迹" in brand
    page.locator("#topics button").first.click()
    chosen = page.input_value("#raw")
    assert len(chosen) > 8 and chosen in page.inner_text("#topics")
    page.click("#start")
    page.wait_for_selector("#title:focus")
    assert page.input_value("#stage") == "explore"
    assert "Word" not in page.inner_text("#firstPreview")
    title = "UX合成-没有想法"
    page.fill("#title", title)
    page.click("#create")
    open_workspace(page)
    page.wait_for_selector("#welcome:not([hidden])")
    assert page.input_value("#phase") == "explore"
    for field in ("#compassGoal", "#compassStage", "#compassTitle", "#firstTip", "#compassDone", "#compassGain"):
        assert page.inner_text(field).strip()
    assert page.inner_text("#goFirst") == "记下第一条观察"
    shot(page, "desktop-start.png")
    before = page.input_value("#draft")
    enter_guide(page)
    assert "undefined" not in page.inner_text("#guideStudio")
    assert "第 1 / 6 步" in page.inner_text("#guideKicker") and "我的记录 · 生活中的观察" in page.inner_text("#guideLabel")
    assert page.inner_text("#guideKicker").startswith("研究起步")
    assert page.locator("#guideInput").evaluate("x => document.activeElement === x")
    sample_frame = page.inner_text("#guideFrame")
    page.click("#guideUseFrame")
    assert sample_frame in page.input_value("#guideInput")
    assert page.input_value("#draft") == before, "sentence frame became evidence before consent"
    example = page.text_content("#guideExample")
    assert len(example) > 15 and "Wi-Fi" in example
    assert example not in page.input_value("#guideInput") and example not in before
    one = "晚自习时，我坐在教室最后一排，手机显示 Wi-Fi 只有一格；走到前排变成三格。我想知道这是不是只是当时网络波动。"
    page.fill("#guideInput", one)
    shot(page, "desktop-guide.png")
    with page.expect_response(lambda r: r.url.endswith("/guideSave") and r.request.method == "POST") as response:
        page.click("#guideSave")
    assert response.value.status == 200, response.value.text()
    page.wait_for_function("() => !guideBusy")
    assert "已保存到研究笔记" in page.inner_text("#guideSavedNote")
    assert one in page.input_value("#draft") and example not in page.input_value("#draft")
    assert "已留下 1 条研究记录" in page.inner_text("#guideCount")
    # Save success naturally opens the next step, without opening another window.
    assert "把好奇变成可以查一查的问题" in page.inner_text("#guideTitle")
    assert page.input_value("#guideInput") == ""
    second = "教室后排同学上网时，Wi-Fi 信号强度是否比前排弱？"
    write_step(page, second)
    assert "已留下 2 条研究记录" in page.inner_text("#guideCount")
    assert one in page.input_value("#draft") and second in page.input_value("#draft")
    page.close()

    page = context.new_page()
    page.set_default_timeout(9000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    page.wait_for_selector("#recent:not([hidden])")
    page.locator("#projects button", has_text=title).click()
    open_workspace(page)
    page.wait_for_selector("#guideStudio:not([hidden]) #guideBody:not([hidden])")
    assert page.input_value("#guideInput") == ""
    assert "2 条研究记录" in page.inner_text("#guideCount")
    assert one in page.input_value("#draft") and second in page.input_value("#draft")
    assert "你想比较什么的不同" in page.inner_text("#guideTitle")
    # Resume the next step, then finish the short ladder with distinct user text.
    more = [
        "在同一间教室、同一台设备和同一时段里，我改变的是座位：最后一排与前三排作比较。",
        "尽量保持同一台手机、同一时段、相同的网页和测速方式不变，并记下当时同时上网的人数。",
        "我准备记录 Wi-Fi 信号格数、网页打开所需秒数，以及加载失败次数，每处坐十分钟做三次。",
        "我猜想最后一排的信号更弱、网页加载更慢；如果差别很小，也可能主要是同时上网人数在影响。",
    ]
    for text in more:
        assert page.is_visible("#guideBody")
        write_step(page, text)
    assert page.is_visible("#guideComplete")
    assert "已经留下足迹" in page.inner_text("#guideTitle")
    assert "已留下 6 条研究记录" in page.inner_text("#guideCount")
    assert "6 / 6" in page.inner_text("#guideCount")
    final_draft = page.input_value("#draft")
    for text in [one, second] + more:
        assert text in final_draft
    assert page.is_enabled("#guideNextStage")
    target = page.get_attribute("#guideNextStage", "data-target")
    assert target, "no recommended next stage after completion"
    shot(page, "desktop-next.png")
    with page.expect_response(lambda r: r.url.endswith("/guideAdvance") and r.request.method == "POST") as advanced:
        page.click("#guideNextStage")
    assert advanced.value.status == 200
    page.wait_for_function("(t) => document.querySelector('#phase').value === t", arg=target)
    assert not page.is_visible("#guideStudio")
    # A stage switch shows that stage's own notebook. Returning to the
    # exploration notebook must reveal every saved record, not a fresh page.
    page.select_option("#phase", "explore")
    page.wait_for_function("() => doc.stage === 'explore' && el('phase').value === 'explore'")
    assert not page.is_visible("#guideStudio") and page.is_visible("#count")
    assert page.input_value("#draft") == final_draft
    assert page.input_value("#draft") == final_draft
    assert not blocked and not errors, (blocked, errors)
    print("UX flow 1 OK: topic -> frame/example boundary -> first note -> next -> save -> reopen -> advance ->", target)
    return context, page


def scenario_two(browser, url):
    """Existing tentative idea: question and hypothesis, skip/backfill, mobile 360px."""
    context, page, blocked, errors = new_offline_page(browser, url)
    title = "UX合成-初步想法"
    begin(page, "教室里的座位远近会影响 Wi-Fi 吗？", title)
    assert page.input_value("#phase") == "idea"
    assert not page.is_visible("#guideStudio")
    assert page.inner_text("#goFirst") == "开始记录"
    enter_guide(page)
    assert "undefined" not in page.inner_text("#guideStudio")
    assert "第 1 / 5 步" in page.inner_text("#guideKicker") and "我的记录 · 可以验证的研究问题" in page.inner_text("#guideLabel")
    assert "把好奇变成可以查一查的问题" in page.inner_text("#guideTitle")
    draft_before = page.input_value("#draft")
    question = "在教室同一时段上网时，与前三排相比，坐在后排时网页加载时间是否会变长？"
    write_step(page, question)
    assert question in page.input_value("#draft")
    for skipped in ("vary", "same", "measure"):
        with page.expect_response(lambda r: r.url.endswith("/guideSkip") and r.request.method == "POST") as response:
            page.click("#guideSkip")
        assert response.value.status == 200
        page.wait_for_function("() => !guideBusy")
        assert "已暂时跳过" in page.inner_text("#guideSavedNote")
        assert skipped not in ("observe",)
    assert "你预计会发生什么" in page.inner_text("#guideTitle")
    page.click("#guideUseFrame")
    frame_value = page.input_value("#guideInput")
    assert "在________保持不变时" in frame_value and "改变________" in frame_value
    assert frame_value.strip() not in page.input_value("#draft")
    hypothesis = "我猜想：在同一时段、同一设备和相同网页任务下，离 Wi-Fi 路由器越远的座位，网页加载越慢；但隔墙和同时使用人数也可能影响结果。"
    page.set_viewport_size({"width": 360, "height": 780})
    page.fill("#guideInput", hypothesis)
    page.locator("#guideExampleBox summary").click()
    assert page.is_visible("#guideExample")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "360px horizontal overflow"
    phase_box = page.locator("#phase").bounding_box()
    assert phase_box and phase_box["width"] >= 280, f"stage selector collapsed at 360px: {phase_box}"
    shot(page, "360-guide.png")
    page.set_viewport_size({"width": 1200, "height": 960})
    with page.expect_response(lambda r: r.url.endswith("/guideSave") and r.request.method == "POST") as response:
        page.click("#guideSave")
    assert response.value.status == 200
    page.wait_for_selector("#guideComplete:not([hidden])")
    assert page.inner_text("#guideTitle") == "这一程，按你的节奏走过。"
    summary = page.inner_text("#completeSummary")
    assert "2 条真实记录" in summary and "跳过了 3 步" in summary and "没有生成任何内容" in summary
    assert page.is_enabled("#guideNextStage")
    assert "进入「" in page.inner_text("#guideNextStage") and "回来补上" not in page.inner_text("#guideNextStage")
    assert question in page.input_value("#draft") and hypothesis in page.input_value("#draft")
    assert "在________保持不变时" not in page.input_value("#draft")
    # A skipped step is not completed. Going back and explicitly saving backfills it.
    page.locator("#guideRail button").nth(1).click()
    page.wait_for_selector("#guideBody:not([hidden])")
    assert "你想比较什么的不同" in page.inner_text("#guideTitle")
    added = "我想比较的是座位位置：在同一教室，分别坐最后一排和前三排。"
    write_step(page, added)
    page.wait_for_selector("#guideComplete:not([hidden])")
    assert "3 条真实记录" in page.inner_text("#completeSummary") and "跳过了 2 步" in page.inner_text("#completeSummary")
    assert added in page.input_value("#draft")
    assert added in page.input_value("#draft")
    target = page.get_attribute("#guideNextStage", "data-target")
    with page.expect_response(lambda r: r.url.endswith("/guideAdvance") and r.request.method == "POST") as advanced:
        page.click("#guideNextStage")
    assert advanced.value.status == 200
    page.wait_for_function("(t) => document.querySelector('#phase').value === t", arg=target)
    assert not page.is_visible("#guideStudio")
    page.select_option("#phase", "idea")
    page.wait_for_function("() => doc.stage === 'idea' && el('phase').value === 'idea'")
    assert question in page.input_value("#draft") and hypothesis in page.input_value("#draft") and added in page.input_value("#draft")
    assert not blocked and not errors, (blocked, errors)
    print("UX flow 2 OK: existing idea -> question -> skips -> hypothesis -> completion -> backfill ->", target)
    context.close()


def recovery(browser, url):
    """Network failure, rapid clicks, same-text idempotence and two-window conflict."""
    context, a, blocked, errors = new_offline_page(browser, url)
    title = "UX合成-容错与冲突"
    begin(a, "我自定的合成任务：我对食堂排队有一个初步想法。", title)
    assert a.input_value("#phase") == "idea"
    enter_guide(a)
    text = "我想弄清午餐高峰时，不同楼层的食堂窗口排队时间有什么差别。"
    a.fill("#guideInput", text)
    draft_before = a.input_value("#draft")
    failed = {"n": 0}

    def fail_once(route):
        if route.request.method == "POST" and failed["n"] == 0:
            failed["n"] += 1
            route.abort()
        else:
            route.continue_()

    a.route("**/guideSave", fail_once)
    a.click("#guideSave")
    a.wait_for_function("() => guideError.startsWith('未保存：') && !guideBusy")
    assert failed["n"] == 1 and a.input_value("#guideInput") == text
    assert a.input_value("#draft") == draft_before and not a.is_visible("#guideRetry")
    assert text not in a.input_value("#draft")
    a.unroute("**/guideSave", fail_once)
    with a.expect_response(lambda r: r.url.endswith("/guideSave") and r.request.method == "POST") as response:
        a.evaluate("() => { guideSave(guideStep()); guideSave(guideStep()); }")
    assert response.value.status == 200
    a.wait_for_function("() => !guideBusy")
    assert a.input_value("#draft").count(text) == 1, "two rapid clicks appended twice"
    old_rev = a.evaluate("doc.rev")
    receipt = a.evaluate("async ({id,rev}) => (await api('guideSave',{id,rev,step:'question',text:'" + text + "'})).guideReceipt", {"id": a.evaluate("doc.id"), "rev": old_rev})
    # Keep an unsaved local edit in A for the two-window race below.
    a.evaluate("() => { guideEditing='question'; renderGuide(); }")
    a.fill("#guideInput", text + "（未保存改动）")
    a.wait_for_function("() => !guideBusy")
    # Remove this local edit with a reload before testing the two-window race.
    assert receipt["changed"] is False and receipt["appended"] is False and receipt["revised"] is False, receipt
    a.close()

    a = context.new_page()
    a.set_default_timeout(9000)
    a.on("pageerror", lambda e: errors.append(str(e)))
    a.goto(url)
    reopen(a, title)
    a.wait_for_selector("#guideStudio:not([hidden])")
    # Open the saved step to edit, then leave that draft unsaved.
    a.locator("#guideRail button").first.click()
    assert text in a.input_value("#guideInput")
    a.fill("#guideInput", text + " 我还想补一句：靠窗窗口是否更快。")
    local_a = a.input_value("#guideInput")
    b = context.new_page()
    b.set_default_timeout(9000)
    b.on("pageerror", lambda e: errors.append(str(e)))
    b.goto(url)
    reopen(b, title)
    b.wait_for_selector("#guideStudio:not([hidden])")
    b.locator("#guideRail button").first.click()
    remote = text + " 另一个窗口写入了新的观察：面食窗口比米饭窗口更快。"
    b.fill("#guideInput", remote)
    b.click("#guideSave")
    b.wait_for_selector("#guideConfirm:not([hidden])")
    with b.expect_response(lambda r: r.url.endswith("/guideSave") and r.request.method == "POST") as saved_b:
        b.click("#guideConfirmSave")
    assert saved_b.value.status == 200, saved_b.value.text()
    # A still holds a stale rev and its unsaved text. Saving must not overwrite B.
    a.click("#guideSave")
    a.wait_for_selector("#guideConfirm:not([hidden])")
    assert local_a not in a.input_value("#draft")
    a.click("#guideConfirmSave")
    a.wait_for_selector("#guideRetry:not([hidden])")
    assert a.input_value("#guideInput") == local_a
    assert "另一个窗口先写入了进度" in a.inner_text("#guideStatus")
    assert a.locator("#guideInput").evaluate("x => document.activeElement === x") is False
    assert a.evaluate("doc.rev") != b.evaluate("doc.rev")
    assert remote not in a.input_value("#draft")
    a.click("#guideRetry")
    a.wait_for_function("() => guideNotice.includes('已载入最新进度') && !guideBusy")
    assert a.input_value("#guideInput") == local_a, "unsaved input lost while loading latest"
    assert a.input_value("#draft").count(remote) == 1
    assert "追加修订" in a.inner_text("#guideSave")
    assert a.is_visible("#guideRevisionNote")
    # No automatic append: user reviews the newer record and explicitly confirms.
    assert local_a not in a.input_value("#draft")
    a.click("#guideSave")
    a.wait_for_selector("#guideConfirm:not([hidden])")
    assert local_a not in a.input_value("#draft")
    with a.expect_response(lambda r: r.url.endswith("/guideSave") and r.request.method == "POST") as revised:
        a.click("#guideConfirmSave")
    assert revised.value.status == 200, revised.value.text()
    a.wait_for_function("() => !guideBusy")
    final = a.input_value("#draft")
    assert text in final and remote in final and local_a in final, "history or concurrent text was overwritten"
    assert final.count("我还想补一句") == 1
    b.close()
    a.goto(url)
    reopen(a, title)
    a.wait_for_selector("#guideStudio:not([hidden])")
    assert local_a in a.input_value("#draft") and remote in a.input_value("#draft")
    assert not blocked and not errors, (blocked, errors)
    print("UX recovery OK: failed save retained once; rapid clicks once; conflict -> explicit revision preserved A and B")
    context.close()


def mobile_home(browser, url):
    context, page, blocked, errors = new_offline_page(browser, url, width=360, height=780)
    page.wait_for_selector("#examples button")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    text = page.inner_text("#home")
    assert "没去过先见，也完全可以使用研迹" in text
    page.locator(".bridgeNote summary").click()
    text = page.inner_text("#home")
    assert "没有内置接收" in text and "不是双向同步" in text and "导出" in text
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    shot(page, "360-home.png")
    assert not blocked and not errors, (blocked, errors)
    context.close()
    print("360px home OK: optional Xian narrative and no horizontal overflow")


def backend_boundaries(root):
    """Old archive, custom title, stage independence, no provider env required."""
    raw = "我对校园植物的季节变化有一个初步想法。"
    brief = j.intake(raw)
    doc = {"title": "旧存档合成项目", "stage": "idea", "kind": j.kind(raw), "request": raw, "brief": brief,
           "draft": "这是升级前用户写下的正文，必须原样保留。", "profile": {}, "materials": [], "pages": {},
           "schedule": {"start": TODAY.isoformat(), "end": "2027-01-10", "progress": {}}}
    # Legacy archive has no guide key. Reading it may let existing planners
    # supply default checklists, but must keep all authored content.
    view = guided.view(json.loads(json.dumps(doc)))
    assert view["tracked"] and not view["started"] and view["current"]["id"] == "question"
    assert doc["draft"] == "这是升级前用户写下的正文，必须原样保留。" and "guide" not in doc
    view_again = guided.view(doc)
    assert doc["draft"] == "这是升级前用户写下的正文，必须原样保留。"
    assert doc["schedule"]["start"] == TODAY.isoformat() and doc["schedule"]["end"] == "2027-01-10"
    assert "guide" not in doc
    snapshot = json.dumps(doc, ensure_ascii=False, sort_keys=True)
    guided.view(doc)
    assert json.dumps(doc, ensure_ascii=False, sort_keys=True) == snapshot, "reading must stabilize after defaults are supplied"
    assert view_again["current"]["id"] == "question"
    print("legacy guided read-only compatibility OK; custom title supported; test process uses no model")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        root = Path(folder)
        backend_boundaries(root)
        with studio.server(root) as http:
            Thread(target=http.serve_forever, daemon=True).start()
            url = "http://" + http.local
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(channel="msedge", headless=True)
                    try:
                        ctx, _ = scenario_one(browser, url)
                        ctx.close()
                        scenario_two(browser, url)
                        recovery(browser, url)
                        mobile_home(browser, url)
                    finally:
                        browser.close()
            finally:
                http.shutdown()
    print("UX-02 OK: two guided scenarios, resume, skip/backfill, failure retry, double-click, conflict revision, 360px offline")
