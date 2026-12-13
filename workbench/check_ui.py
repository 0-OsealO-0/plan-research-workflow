"""Optional browser acceptance for a freshly built denoising demo."""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


def check(page, width):
    errors = []
    requests = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append(r.url) if r.url.startswith("http") else None)
    page.set_default_timeout(4000)
    page.goto(Path(sys.argv[1]).resolve().as_uri())

    def visit(i):
        page.locator("nav button").nth(i).click()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), i

    assert page.locator("tbody tr").count() == 5
    if len(sys.argv) > 2:
        page.screenshot(path=f"{sys.argv[2]}-{width}.png", full_page=True)
    page.locator("#trial").press("End")
    assert "71" in page.inner_text("#tip")
    visit(2)
    page.click("#toggle")
    assert page.locator("tbody tr").count() == 4
    page.click("tbody button")
    assert page.locator("[data-trace]").count() == 5
    page.select_option("#metric", "4")
    assert "C5" in page.inner_text("#app")
    visit(4)
    assert "PASS" in page.inner_text("#app")
    page.select_option("#version", "1")
    assert "BLOCK" in page.inner_text("#app")
    page.select_option("#version", "0")
    assert "BLOCK" not in page.inner_text("#app")
    visit(1)
    page.fill("[name=h]", "第二版假设 <b>测试</b>")
    page.click("form button")
    page.reload()
    assert "待复核" in page.inner_text("#app")
    assert "<b>测试</b>" in page.inner_text("#app")
    visit(5)
    with page.expect_download() as download:
        page.click("#download")
    spec = json.loads(download.value.path().read_bytes())
    assert "第二版假设" in spec["task"] and "PASS" in spec["task"] and "snapshot" in spec["task"]
    assert spec["files"] == []
    visit(3)
    visit(0)
    assert not errors and not requests, (errors, requests)
    print(width, "OK")


with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    for w in [1440, 390]:
        context = browser.new_context(viewport={"width": w, "height": 930}, offline=True)
        check(context.new_page(), w)
        context.close()
    browser.close()
