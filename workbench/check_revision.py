"""R1 regression: one material decision drives preview, creation and real actions.

Synthetic text/files only. Browser runs use Edge headless and a temporary
server/root; no model, DSH account, network service or private material.
"""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import json
import sys

import journey as j
import manuscript_io
import planner
import studio
from playwright.sync_api import sync_playwright

TODAY = date(2026, 12, 15)
# raw, suggested stage, draft state, data state, destination, visible label
CASES = [
    ("下周交课程报告，还没有初稿。", "write", "absent", "unknown", "text", "写第一句"),
    ("已有数据，还没有初稿。", "experiment", "absent", "yes", "csv", "导入已有数据"),
    ("已有初稿，帮我修改课程报告。", "write", "yes", "unknown", "word", "导入已有初稿"),
    ("没有实验数据，准备设计实验。", "experiment", "unknown", "absent", "text", "记录实验设想"),
    ("已有实验数据，想分析结果。", "experiment", "unknown", "yes", "csv", "导入已有数据"),
    ("毕业论文尚未选题。", "explore", "unknown", "unknown", "text", "记下第一条观察"),
    ("已写部分内容，但还没有完整初稿。", "write", "partial", "unknown", "text", "接着写正文"),
]


def matrix():
    for raw, stage, draft, data, target, label in CASES:
        brief = j.intake(raw)
        d = {"request": raw, "brief": brief}
        assert j.suggest(raw) == stage, (raw, j.suggest(raw), stage)
        assert j.draft_status(d) == draft, (raw, j.draft_status(d), draft)
        assert j.data_status(d) == data, (raw, j.data_status(d), data)
        intent = planner.preview(stage, j.kind(raw), TODAY, TODAY, TODAY, raw, brief.get("material", ""))
        action = intent["firstAction"]
        assert (action["target"], action["label"]) == (target, label), (raw, action)
        assert intent["materials"] == {"draft": draft, "data": data}, (raw, intent["materials"])
        # The same structured instruction survives creating a document and
        # looking at it again, not just a call to the preview endpoint.
        with TemporaryDirectory() as folder:
            from projects import save, write
            root = Path(folder)
            project = save(root, dict(title="合成项目", question=raw, hypothesis="尚未提出假设，待研究后补充"))
            data_doc = dict(stage=stage, kind=j.kind(raw), request=raw, brief=brief, profile={},
                            materials=[], pages={}, schedule=dict(start=TODAY.isoformat(), end=intent["dates"][-1], progress={}))
            write(project / "journey.json", data_doc)
            reopened = studio.view(project, json.loads((project / "journey.json").read_text(encoding="utf-8")))
            assert reopened["firstAction"] == action, (raw, reopened["firstAction"], action)
        print(f"matrix {stage:10} draft={draft:7} data={data:7} {target:4} {label}")
    # Controls: a complete draft is positive; partial text is not a complete draft.
    for raw, draft, target in [
        ("写了一版初稿", "yes", "word"), ("初稿已经完成", "yes", "word"),
        ("写了部分初稿", "partial", "text"), ("写了一点内容，但还没有初稿", "partial", "text"),
        ("请帮我看看这份 Word 初稿。", "yes", "word"), ("这份 Word 初稿还没写。", "absent", "text"),
    ]:
        d = {"request": raw, "brief": {k: v for k, v in j.intake(raw).items()}}
        a = planner.first_action({"request": raw, "brief": j.intake(raw), "stage": "write", "kind": j.kind(raw)}, TODAY)
        assert j.draft_status(d) == draft and a["target"] == target, (raw, j.draft_status(d), a)
    print("controls OK")


def open_workspace(page):
    page.wait_for_selector("#workspace:not([hidden])")
    page.wait_for_selector("#steps label")


def reopen(page, url, title):
    page.goto(url)
    page.wait_for_selector("#recent:not([hidden])")
    button = page.locator("#projects button", has_text=title)
    button.wait_for()
    button.click()
    open_workspace(page)


def focus_ready(page):
    target = "guideInput" if page.input_value("#phase") in ("explore", "idea") else "draft"
    page.wait_for_function("(id) => document.activeElement && document.activeElement.id === id", arg=target)


def click_action(page, target, title, docx=None):
    with page.expect_file_chooser() as chooser:
        page.click("#goFirst")
    assert target == "word", (title, "unexpected file chooser")
    assert not page.is_visible("#welcome")
    chooser.value.set_files(docx)
    page.wait_for_selector("#importer:not([hidden]) > #preview")
    return chooser


def verify_action(page, target, title, docx=None):
    """Click the visible control, then check the destination (never just text)."""
    if target == "word":
        body = page.input_value("#draft")
        click_action(page, target, title, docx)
        assert "R1 合成初稿标记" in page.inner_text("#preview")
        assert page.input_value("#draft") == body, "import preview changed the live body"
        page.click("#replace")
        page.wait_for_selector("#importer", state="hidden")
        assert "R1 合成初稿标记" in page.input_value("#draft")
    elif target == "csv":
        page.click("#goFirst")
        page.wait_for_function("document.activeElement && document.activeElement.id === 'csv'")
        assert not page.is_visible("#importer") and page.is_visible("#upload")
        assert page.input_value("#dataset") == "csv" and "selected" in page.get_attribute("#lab", "class")
        page.set_input_files("#csv", dict(name="r1-synthetic.csv", mimeType="text/csv",
                                         buffer=b"signal,trial\n1,1\n2,2\n3,1\n4,2\n"))
        page.wait_for_selector("#rows:has-text('4')")
    else:
        page.click("#goFirst")
        if page.input_value("#phase") in ("explore", "idea"):
            # UX-02: these two stages now open the offline guided editor;
            # only a confirmed save appends to the research notebook.
            page.wait_for_function("document.activeElement && document.activeElement.id === 'guideInput'")
            assert page.is_visible("#guideStudio") and page.is_visible("#guideBody")
        else:
            focus_ready(page)
        assert not page.is_visible("#importer") and not page.is_visible("#upload")
    assert not page.is_visible("#welcome")


def browser_matrix(root, url, docx_path):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        for number, (raw, stage, draft, data, target, label) in enumerate(CASES):
            title = f"R1合成{number + 1}"
            page = browser.new_page(viewport=dict(width=1100, height=820))
            page.set_default_timeout(8000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)
            page.fill("#raw", raw)
            page.click("#start")
            page.wait_for_selector("#title:focus")
            assert page.input_value("#stage") == stage
            expected_tip = planner.first_action({"request": raw, "brief": j.intake(raw), "stage": stage, "kind": page.input_value("#kind")}, date.today())["tip"]
            page.wait_for_function("(label) => document.querySelector('#firstPreview').textContent.includes(label)", arg="建好项目后　" + label)
            assert page.inner_text("#firstPreview") == "建好项目后　" + label + "。" + expected_tip
            page.fill("#title", title)
            page.click("#create")
            open_workspace(page)
            page.wait_for_selector("#welcome:not([hidden])")
            assert page.input_value("#phase") == stage and page.input_value("#kind") == page.input_value("#kind")
            assert page.inner_text("#goFirst") == label and page.inner_text("#firstTip") == expected_tip
            assert page.locator("#steps label").count() == 4
            # Existing user text must survive both entering the action and reopening.
            original = "" if target == "word" else "合成保留正文：" + title
            page.fill("#draft", original)
            if target == "word":
                with page.expect_response(lambda r: r.url.endswith("/save") and r.request.method == "POST") as saved:
                    page.click("#save")
                assert saved.value.status == 200
            if target in ("text", "csv"):
                verify_action(page, target, title, docx_path)
                assert page.input_value("#draft") == original
                if target == "csv":
                    with page.expect_response(lambda r: r.url.endswith("/save") and r.request.method == "POST") as saved:
                        page.click("#save")
                    assert saved.value.status == 200
                    page.locator("#editing").click()
                else:
                    with page.expect_response(lambda r: r.url.endswith("/save") and r.request.method == "POST") as saved:
                        page.click("#save")
                    assert saved.value.status == 200
            else:
                assert original == page.input_value("#draft")
            page.close()
            # A brand-new page/document must arm the same actual destination.
            reopened = browser.new_page(viewport=dict(width=1100, height=820))
            reopened.set_default_timeout(8000)
            reopened.on("pageerror", lambda e: errors.append(str(e)))
            reopen(reopened, url, title)
            reopened.wait_for_selector("#welcome:not([hidden])")
            assert reopened.input_value("#phase") == stage
            assert reopened.inner_text("#goFirst") == label and reopened.inner_text("#firstTip") == expected_tip
            assert reopened.input_value("#draft") == original or target == "word"
            verify_action(reopened, target, title, docx_path)
            reopened.close()
            assert not errors, (title, errors)
            print(f"browser create+reopen {title} OK -> {target}")
        browser.close()


def stage_switch(root, url, docx_path):
    """Change the real select and compare preview, create and button focus."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport=dict(width=1100, height=820))
        page.set_default_timeout(8000)
        page.goto(url)
        raw = "下周交课程报告，还没有初稿。"
        page.fill("#raw", raw)
        page.click("#start")
        page.wait_for_selector("#title:focus")
        for stage, target, label in [("explore", "text", "记下第一条观察"), ("idea", "text", "开始记录"),
                                     ("read", "text", "开始记录"), ("experiment", "text", "记录实验设想"),
                                     ("outcome", "text", "整理成果"), ("write", "text", "写第一句")]:
            page.select_option("#stage", stage)
            page.wait_for_function("(label) => document.querySelector('#firstPreview').textContent.includes(label)", arg="建好项目后　" + label)
            assert "建好项目后　" + label + "。" in page.inner_text("#firstPreview")
            if stage in ("explore", "experiment", "outcome", "write"):
                title = "切换" + stage
                page.fill("#title", title)
                page.click("#create")
                open_workspace(page)
                page.wait_for_selector("#welcome:not([hidden])")
                assert page.input_value("#phase") == stage and page.inner_text("#goFirst") == label
                page.click("#goFirst")
                focus_ready(page)
                assert not page.is_visible("#importer") and not page.is_visible("#upload")
                page.goto(url)
                page.wait_for_selector("#projects button")
                raw = "下周交课程报告，还没有初稿。"
                page.fill("#raw", raw)
                page.click("#start")
                page.wait_for_selector("#title:focus")
        # Existing data is positive only in its relevant stage, never after a
        # manual switch to writing/outcome/exploration.
        page.goto(url)
        page.wait_for_selector("#examples button")
        raw = "已有实验数据，想分析结果。"
        page.fill("#raw", raw)
        page.click("#start")
        page.wait_for_selector("#title:focus")
        for stage, target, label in [("write", "text", "写第一句"), ("outcome", "text", "整理成果"),
                                     ("explore", "text", "记下第一条观察"), ("experiment", "csv", "导入已有数据")]:
            page.select_option("#stage", stage)
            page.wait_for_function("(label) => document.querySelector('#firstPreview').textContent.includes(label)", arg="建好项目后　" + label)
            tip = page.inner_text("#firstPreview")
            if target == "csv":
                assert "先核对观测列和单位" in tip
            else:
                assert "导入已有数据" not in tip and "已有数据" not in tip
            page.fill("#title", "切换数据" + stage)
            page.click("#create")
            open_workspace(page)
            page.wait_for_selector("#welcome:not([hidden])")
            assert page.input_value("#phase") == stage and page.inner_text("#goFirst") == label
            if target == "csv":
                page.click("#goFirst")
                page.wait_for_function("document.activeElement && document.activeElement.id === 'csv'")
                assert page.is_visible("#upload") and page.input_value("#dataset") == "csv"
            else:
                page.click("#goFirst")
                focus_ready(page)
                assert not page.is_visible("#upload") and not page.is_visible("#importer")
            page.goto(url)
            page.wait_for_selector("#examples button")
            page.fill("#raw", raw)
            page.click("#start")
            page.wait_for_selector("#title:focus")
        page.goto(url)
        page.wait_for_selector("#examples button")
        raw = "已有初稿，帮我修改课程报告。"
        page.fill("#raw", raw)
        page.click("#start")
        page.wait_for_selector("#title:focus")
        page.select_option("#stage", "outcome")
        page.locator("#firstPreview").filter(has_text="建好项目后　整理成果").wait_for()
        assert "导入已有初稿" not in page.inner_text("#firstPreview")
        page.select_option("#stage", "explore")
        page.locator("#firstPreview").filter(has_text="建好项目后　导入已有初稿").wait_for()
        page.fill("#title", "切换已有草稿")
        page.click("#create")
        open_workspace(page)
        page.wait_for_selector("#welcome:not([hidden])")
        assert page.input_value("#phase") == "explore" and page.inner_text("#goFirst") == "导入已有初稿"
        assert "已有初稿" in page.inner_text("#firstTip")
        click_action(page, "word", "切换已有草稿", docx_path)
        assert "R1 合成初稿标记" in page.inner_text("#preview")
        page.click("#cancel")
        assert page.is_visible("#importer") is False
        page.close()
        browser.close()
    print("manual stage switching: preview == created button == real destination OK")


if __name__ == "__main__":
    matrix()
    with TemporaryDirectory() as folder:
        root = Path(folder)
        docx_path = root / "r1-original.docx"
        manuscript_io.export(docx_path, "## 初稿\nR1 合成初稿标记：原有内容不能被静默覆盖。")
        with studio.server(root) as http:
            Thread(target=http.serve_forever, daemon=True).start()
            try:
                browser_matrix(root, "http://" + http.local, docx_path)
                stage_switch(root, "http://" + http.local, docx_path)
            finally:
                http.shutdown()
    print("R1 revision OK: 7 material cases, real buttons, fresh reopen, stage switch")
