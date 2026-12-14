"""Optional offline browser verification for a 5-group tour report."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    for width in (1440, 390):
        page = browser.new_page(viewport=dict(width=width, height=900), offline=True, color_scheme="light")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(3000)
        page.goto(Path(sys.argv[1]).resolve().as_uri())
        assert page.locator(".bar").count() == 5, errors
        page.locator(".bar").nth(2).click()
        assert "5 点" in page.inner_text("#plotTitle")
        if len(sys.argv) > 2:
            page.screenshot(path=f"{sys.argv[2]}-{width}.png", full_page=True)
        page.select_option("#metric", "输出标准差")
        assert "G5" in page.inner_text("#insight")
        page.click("#theme")
        page.locator("#point").press("End")
        assert "154" in page.inner_text("#read")
        page.click("#jump")
        assert "5 点" in page.inner_text("#flow")
        page.select_option("#group", "4")
        assert "11 点" in page.inner_text("#flow")
        page.locator("nav button").last.click()
        assert page.locator("tr").count() == 6 and page.locator("a").count() == 3
        page.locator("td button").first.click()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors, errors
        print(width, "OK")
    browser.close()
