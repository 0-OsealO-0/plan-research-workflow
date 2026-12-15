"""YJ-BETA-03 r4: Trash admissions are single-use, including across real windows.

Synthetic projects and loopback HTTP only. No real archive or model is used.
"""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import sleep
from unittest.mock import patch
from urllib.parse import urlparse
import json
import os
import re

from playwright.sync_api import sync_playwright

import projects
import studio
from check_manage import archive, card_for, expect_error, new_page, open_manage, snapshot


def manifest_digest(files):
    raw = json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256(raw).hexdigest()


def stored_project_is(folder, expected):
    """Compare every project file byte-for-byte; only the Trash wrapper may be added."""
    actual = snapshot(folder)
    added = set(actual) - set(expected)
    assert added <= {projects.TRASH_META}, added
    assert all(actual.get(name) == digest for name, digest in expected.items()), (expected, actual)
    return actual


def one_token(token, pid):
    assert re.fullmatch(re.escape(pid) + r"--[0-9a-f]{32}", token), token
    return token


def stale(call):
    message = expect_error(call, "已过期")
    assert "请刷新" in message and "被拒绝" in message and "未改动任何文件" in message, message
    return message


def backend_checks(library):
    library.mkdir()
    original, folder = archive(library, "r4 后端原版", "回收站旧确认·后端原版")
    pid = original["id"]
    first = snapshot(folder)
    token1 = one_token(studio.action(library, "trash", {"id": pid})["token"], pid)
    assert token1 != pid and not folder.exists()
    stored_project_is(library / ".trash" / token1, first)
    assert studio.action(library, "restore", {"token": token1}) == {"id": pid}
    assert snapshot(folder) == first and not (library / ".trash" / token1).exists()
    stale(lambda: studio.action(library, "purge", {"token": token1}))
    stale(lambda: studio.action(library, "restore", {"token": token1}))
    assert snapshot(folder) == first

    # A new version changes both the display name and complete file contents.
    new_title = "回收站旧确认·后端新版"
    studio.action(library, "rename", {"id": pid, "title": new_title})
    (folder / "new.txt").write_text("仅为本轮合成的第二版新增证据。\n", encoding="utf-8", newline="\n")
    with (folder / "notes" / "research.md").open("a", encoding="utf-8", newline="\n") as stream:
        stream.write("第二版追加内容，第一版的旧确认不得删除它。\n")
    second = snapshot(folder)
    assert second != first and second["new.txt"] != first.get("new.txt")
    token2 = one_token(studio.action(library, "trash", {"id": pid})["token"], pid)
    assert token2 not in {token1, pid} and not folder.exists()
    closed2 = stored_project_is(library / ".trash" / token2, second)
    assert set(closed2) - set(second) == {projects.TRASH_META}
    row = next(row for row in projects.list_trash(library) if row["token"] == token2)
    assert row["id"] == pid and row["title"] == new_title
    stale(lambda: studio.action(library, "purge", {"token": token1}))
    stale(lambda: studio.action(library, "restore", {"token": token1}))
    assert stored_project_is(library / ".trash" / token2, second) == closed2
    assert studio.action(library, "restore", {"token": token2}) == {"id": pid}
    assert snapshot(folder) == second

    token3 = one_token(studio.action(library, "trash", {"id": pid})["token"], pid)
    assert len({pid, token1, token2, token3}) == 4 and not folder.exists()
    stored_project_is(library / ".trash" / token3, second)
    for old in (token1, token2):
        stale(lambda old=old: studio.action(library, "purge", {"token": old}))
        stale(lambda old=old: studio.action(library, "restore", {"token": old}))
        assert stored_project_is(library / ".trash" / token3, second), "a stale request changed the newer admission"
    assert studio.action(library, "restore", {"token": token3}) == {"id": pid}
    assert snapshot(folder) == second

    # A freshly issued token remains usable for the irreversible action.
    token4 = one_token(studio.action(library, "trash", {"id": pid})["token"], pid)
    assert len({pid, token1, token2, token3, token4}) == 5
    stored_project_is(library / ".trash" / token4, second)
    stale(lambda: studio.action(library, "restore", {"token": token3}))
    stale(lambda: studio.action(library, "purge", {"token": token3}))
    assert stored_project_is(library / ".trash" / token4, second)
    assert studio.action(library, "purge", {"token": token4}) == {"token": token4, "deleted": True}
    assert not (library / ".trash" / token4).exists() and not folder.exists()

    # Simulate the metadata write failing after the atomic directory move.
    # A deliberately dashed legacy id also checks that the entire id, not just
    # its first "--" segment, survives a metadata-free restore.
    synthetic_id = "legacy--dashed--project-001"
    made, generated = archive(library, "r4 元数据失败", "元数据写入失败仍可恢复")
    folder = library / synthetic_id
    os.rename(generated, folder)
    expected = snapshot(folder)
    actual_write = projects.write

    def fail_trash_metadata(path, data):
        if Path(path).name == projects.TRASH_META:
            raise OSError("synthetic metadata write failure after move")
        return actual_write(path, data)

    with patch.object(projects, "write", fail_trash_metadata):
        failed_token = one_token(studio.action(library, "trash", {"id": synthetic_id})["token"], synthetic_id)
    failed_folder = library / ".trash" / failed_token
    assert not (failed_folder / projects.TRASH_META).exists() and not folder.exists()
    stored_project_is(failed_folder, expected)
    row = next(row for row in projects.list_trash(library) if row["token"] == failed_token)
    assert row["id"] == synthetic_id and row["title"] == "元数据写入失败仍可恢复"
    assert studio.action(library, "restore", {"token": failed_token}) == {"id": synthetic_id}
    assert folder.is_dir() and snapshot(folder) == expected

    # Stored r3/r2 Trash data is still readable: both a bare stable id (with
    # metadata) and an old ten-hex collision suffix without metadata.
    legacy, generated = archive(library, "r4 旧回收站", "旧回收站仍可恢复")
    legacy_id = legacy["id"]
    legacy_expected = snapshot(generated)
    old_bare = legacy_id
    os.rename(generated, library / ".trash" / old_bare)
    projects.write(library / ".trash" / old_bare / projects.TRASH_META,
                   dict(originalId=legacy_id, title="旧回收站仍可恢复", deletedAt="2026-12-01 09:00"))
    row = next(row for row in projects.list_trash(library) if row["token"] == old_bare)
    assert row["id"] == legacy_id and row["title"] == "旧回收站仍可恢复"
    assert studio.action(library, "restore", {"token": old_bare}) == {"id": legacy_id}
    assert snapshot(generated) == legacy_expected
    old_collision = legacy_id + "--0123456789"
    os.rename(generated, library / ".trash" / old_collision)
    assert not (library / ".trash" / old_collision / projects.TRASH_META).exists()
    row = next(row for row in projects.list_trash(library) if row["token"] == old_collision)
    assert row["id"] == legacy_id and row["title"] == "旧回收站仍可恢复"
    assert studio.action(library, "restore", {"token": old_collision}) == {"id": legacy_id}
    assert snapshot(generated) == legacy_expected
    for retired in (old_bare, old_collision):
        stale(lambda retired=retired: studio.action(library, "purge", {"token": retired}))
        stale(lambda retired=retired: studio.action(library, "restore", {"token": retired}))
    fresh = one_token(studio.action(library, "trash", {"id": legacy_id})["token"], legacy_id)
    assert fresh not in {old_bare, old_collision}
    stored_project_is(library / ".trash" / fresh, legacy_expected)
    assert studio.action(library, "purge", {"token": fresh}) == {"token": fresh, "deleted": True}

    result = dict(checked="backend stale purge/restore, fresh restore/purge, metadata failure, legacy bare and r3 trash",
                  id=pid, tokens=[token1, token2, token3, token4],
                  v1_files=len(first), v1_manifest_sha256=manifest_digest(first),
                  v2_files=len(second), v2_manifest_sha256=manifest_digest(second),
                  metadata_failure_files=len(expected), metadata_failure_manifest_sha256=manifest_digest(expected),
                  legacy_tokens=[old_bare, old_collision], fresh_legacy_token=fresh)
    print("R4-BACKEND-EVIDENCE " + json.dumps(result, ensure_ascii=False, sort_keys=True))
    return result


def open_trash(page, token=None):
    toggle = page.locator("#trashToggle")
    if toggle.get_attribute("aria-expanded") != "true":
        toggle.click()
    if token:
        page.wait_for_selector(f'#trashPanel .trashItem[data-token="{token}"]')
    else:
        page.wait_for_selector("#trashPanel:not([hidden]) .trashItem")
    return page.locator("#trashPanel .trashItem")


def move_by_ui(page, title, pid):
    open_manage(page, title)
    page.get_by_role("button", name="移至回收站…", exact=True).click()
    with page.expect_response(lambda r: urlparse(r.url).path == "/trash" and r.request.method == "POST") as response:
        card_for(page, title).locator(".projectDelete .dangerConfirm").click()
    assert response.value.status == 200
    token = response.value.json()["token"]
    page.wait_for_selector(f'#projects .projectCard[data-id="{pid}"]', state="detached", timeout=10000)
    open_trash(page, token)
    return token


def stale_body(response):
    assert response.status == 400, (response.status, response.text())
    body = response.json()
    assert isinstance(body, str) and "已过期" in body and "请刷新" in body and "被拒绝" in body, body
    return body


def trash_window_checks(browser, url, library, shots):
    title1, title2 = "双窗旧确认·甲原版", "双窗旧确认·乙新版"
    made, folder = archive(library, "r4 双窗旧确认", title1)
    pid = made["id"]
    first = snapshot(folder)
    ctx_a, page_a, blocked_a, errors_a = new_page(browser, url)
    ctx_b, page_b, blocked_b, errors_b = new_page(browser, url)
    page_a.wait_for_selector("#recent:not([hidden])")
    page_b.wait_for_selector("#recent:not([hidden])")
    assert page_a.locator("#projects .projectCard").count() == page_b.locator("#projects .projectCard").count() == 1

    # Window A prepares the destructive confirmation for admission #1 and leaves it open.
    token1 = one_token(move_by_ui(page_a, title1, pid), pid)
    row_a = page_a.locator(f'#trashPanel .trashItem[data-token="{token1}"]')
    row_a.get_by_role("button", name="永久删除…", exact=True).click()
    old_confirm = row_a.locator(".trashConfirm")
    old_confirm.wait_for(state="visible")
    assert "不可恢复" in old_confirm.inner_text()
    if shots:
        page_a.screenshot(path=str(shots / "r4-dual-old-confirm.png"), full_page=True)

    # Window B independently reloads, restores #1, renames, adds new.txt, and moves version 2.
    page_b.reload()
    page_b.wait_for_selector("#recent:not([hidden])")
    open_trash(page_b, token1)
    row_b = page_b.locator(f'#trashPanel .trashItem[data-token="{token1}"]')
    with page_b.expect_response(lambda r: urlparse(r.url).path == "/restore" and r.request.method == "POST") as restored:
        row_b.get_by_role("button", name="恢复项目", exact=True).click()
    assert restored.value.status == 200 and restored.value.json() == {"id": pid}
    page_b.wait_for_selector(f'#projects .projectCard[data-id="{pid}"]')
    assert snapshot(folder) == first
    open_manage(page_b, title1)
    page_b.get_by_role("button", name="重命名", exact=True).click()
    page_b.locator("[data-part=rename-input]").fill(title2)
    with page_b.expect_response(lambda r: urlparse(r.url).path == "/rename" and r.request.method == "POST") as renamed:
        page_b.get_by_role("button", name="保存名称", exact=True).click()
    assert renamed.value.status == 200 and renamed.value.json() == {"id": pid, "title": title2}
    page_b.wait_for_selector(f'#projects .projectCard[data-id="{pid}"] .projectOpen strong:has-text("{title2}")')
    (folder / "new.txt").write_text("仅为本轮双窗口回归合成的第二版新文件。\n", encoding="utf-8", newline="\n")
    second = snapshot(folder)
    assert second != first and "new.txt" in second and "new.txt" not in first
    assert projects.read(folder / "project.json")["title"] == title2
    token2 = one_token(move_by_ui(page_b, title2, pid), pid)
    assert token2 not in {pid, token1} and not folder.exists()
    stored2 = stored_project_is(library / ".trash" / token2, second)
    assert set(stored2) - set(second) == {projects.TRASH_META}
    row = next(row for row in projects.list_trash(library) if row["token"] == token2)
    assert row["id"] == pid and row["title"] == title2
    assert projects.read(library / ".trash" / token2 / "project.json")["title"] == title2

    # The old window still visibly holds confirmation #1. Its one click must be rejected,
    # with no retry against #2 and no automatic re-confirmation of the refreshed row.
    assert old_confirm.is_visible() and row_a.get_attribute("data-token") == token1
    purge_requests = []
    def record_purge(request):
        if request.method == "POST" and urlparse(request.url).path == "/purge":
            purge_requests.append(request.url)
    page_a.on("request", record_purge)
    with page_a.expect_response(lambda r: urlparse(r.url).path == "/purge" and r.request.method == "POST") as rejected:
        old_confirm.locator(".dangerConfirm").click()
    message = stale_body(rejected.value)
    page_a.wait_for_selector(f'#trashPanel .trashItem[data-token="{token2}"]')
    page_a.wait_for_selector("#trashPanel .trashError")
    assert "已过期" in message and "请刷新" in message and "/.trash/" not in message
    alert = page_a.locator("#trashPanel .trashError")
    assert alert.is_visible() and "已过期" in alert.inner_text() and "请刷新" in alert.inner_text()
    assert page_a.locator("#trashPanel .trashItem").count() == 1
    assert page_a.locator(f'#trashPanel .trashItem[data-token="{token1}"]').count() == 0
    newest_a = page_a.locator(f'#trashPanel .trashItem[data-token="{token2}"]')
    assert title2 in newest_a.inner_text() and newest_a.get_by_role("button", name="永久删除…", exact=True).is_visible()
    assert page_a.locator(".trashConfirm").count() == 0
    assert newest_a.get_by_role("button", name="确认永久删除", exact=True).count() == 0
    sleep(0.25)
    assert len(purge_requests) == 1, purge_requests
    stale_purge_count = len(purge_requests)
    if shots:
        page_a.screenshot(path=str(shots / "r4-dual-stale-purge-rejected.png"), full_page=True)
    assert stored_project_is(library / ".trash" / token2, second) == stored2, "old confirmation deleted or altered version 2"
    assert not folder.exists() and not (library / ".trash" / token1).exists()

    # The refreshed newest row can be restored using #2; all files of version 2 survive.
    with page_a.expect_response(lambda r: urlparse(r.url).path == "/restore" and r.request.method == "POST") as fresh_restore:
        newest_a.get_by_role("button", name="恢复项目", exact=True).click()
    assert fresh_restore.value.status == 200 and fresh_restore.value.json() == {"id": pid}
    page_a.wait_for_selector(f'#projects .projectCard[data-id="{pid}"]')
    assert snapshot(folder) == second and projects.read(folder / "project.json")["title"] == title2

    # A third admission is distinct. Permanent deletion works only after a fresh two-step confirm.
    token3 = one_token(move_by_ui(page_a, title2, pid), pid)
    assert len({pid, token1, token2, token3}) == 4 and not folder.exists()
    stored_project_is(library / ".trash" / token3, second)
    row3 = page_a.locator(f'#trashPanel .trashItem[data-token="{token3}"]')
    row3.get_by_role("button", name="永久删除…", exact=True).click()
    confirm3 = row3.locator(".trashConfirm")
    confirm3.wait_for(state="visible")
    with page_a.expect_response(lambda r: urlparse(r.url).path == "/purge" and r.request.method == "POST") as fresh_purge:
        confirm3.locator(".dangerConfirm").click()
    assert fresh_purge.value.status == 200 and fresh_purge.value.json() == {"token": token3, "deleted": True}
    row3.wait_for(state="detached")
    assert not (library / ".trash" / token3).exists() and not folder.exists()
    assert not blocked_a and not errors_b and not blocked_b and not errors_a, (blocked_a, errors_a, blocked_b, errors_b)
    ctx_a.close()
    ctx_b.close()

    # A second two-window case exercises the other stale verb: Restore.
    title1r, title2r = "双窗旧恢复·甲原版", "双窗旧恢复·乙新版"
    made_r, folder_r = archive(library, "r4 双窗旧恢复", title1r)
    pid_r = made_r["id"]
    first_r = snapshot(folder_r)
    ctx_c, page_c, blocked_c, errors_c = new_page(browser, url)
    ctx_d, page_d, blocked_d, errors_d = new_page(browser, url)
    page_c.wait_for_selector("#recent:not([hidden])")
    page_d.wait_for_selector("#recent:not([hidden])")
    old_token = one_token(move_by_ui(page_c, title1r, pid_r), pid_r)
    old_restore = page_c.locator(f'#trashPanel .trashItem[data-token="{old_token}"]').get_by_role("button", name="恢复项目", exact=True)
    assert old_restore.is_visible()  # Window C keeps this old control; it is not clicked yet.
    page_d.reload()
    page_d.wait_for_selector("#recent:not([hidden])")
    open_trash(page_d, old_token)
    with page_d.expect_response(lambda r: urlparse(r.url).path == "/restore" and r.request.method == "POST") as restored_d:
        page_d.locator(f'#trashPanel .trashItem[data-token="{old_token}"]').get_by_role("button", name="恢复项目", exact=True).click()
    assert restored_d.value.status == 200 and restored_d.value.json() == {"id": pid_r}
    page_d.wait_for_selector(f'#projects .projectCard[data-id="{pid_r}"]')
    assert snapshot(folder_r) == first_r
    open_manage(page_d, title1r)
    page_d.get_by_role("button", name="重命名", exact=True).click()
    page_d.locator("[data-part=rename-input]").fill(title2r)
    with page_d.expect_response(lambda r: urlparse(r.url).path == "/rename" and r.request.method == "POST") as renamed_r:
        page_d.get_by_role("button", name="保存名称", exact=True).click()
    assert renamed_r.value.status == 200
    page_d.wait_for_selector(f'#projects .projectCard[data-id="{pid_r}"] .projectOpen strong:has-text("{title2r}")')
    (folder_r / "new-after-restore.txt").write_text("旧恢复按钮不可作用于这个第二版。\n", encoding="utf-8", newline="\n")
    second_r = snapshot(folder_r)
    assert second_r != first_r
    new_token = one_token(move_by_ui(page_d, title2r, pid_r), pid_r)
    assert new_token not in {pid_r, old_token} and not folder_r.exists()
    stored_r = stored_project_is(library / ".trash" / new_token, second_r)
    assert old_restore.is_visible(), "window C must still hold the old control until it tries to use it"
    restore_requests = []
    def record_restore(request):
        if request.method == "POST" and urlparse(request.url).path == "/restore":
            restore_requests.append(request.url)
    page_c.on("request", record_restore)
    with page_c.expect_response(lambda r: urlparse(r.url).path == "/restore" and r.request.method == "POST") as rejected_restore:
        old_restore.click()
    stale_body(rejected_restore.value)
    page_c.wait_for_selector(f'#trashPanel .trashItem[data-token="{new_token}"]')
    page_c.wait_for_selector("#trashPanel .trashError")
    alert_r = page_c.locator("#trashPanel .trashError")
    assert alert_r.is_visible() and "恢复未完成" in alert_r.inner_text() and "已过期" in alert_r.inner_text() and "请刷新" in alert_r.inner_text()
    assert page_c.locator(f'#trashPanel .trashItem[data-token="{old_token}"]').count() == 0
    assert page_c.locator("#trashPanel .trashItem").count() == 1
    assert page_c.locator(f'#projects .projectCard[data-id="{pid_r}"]').count() == 0
    sleep(0.25)
    assert len(restore_requests) == 1, restore_requests
    stale_restore_count = len(restore_requests)
    assert stored_project_is(library / ".trash" / new_token, second_r) == stored_r
    if shots:
        page_c.screenshot(path=str(shots / "r4-dual-stale-restore-rejected.png"), full_page=True)
    with page_c.expect_response(lambda r: urlparse(r.url).path == "/restore" and r.request.method == "POST") as fresh_restore_r:
        page_c.locator(f'#trashPanel .trashItem[data-token="{new_token}"]').get_by_role("button", name="恢复项目", exact=True).click()
    assert fresh_restore_r.value.status == 200 and fresh_restore_r.value.json() == {"id": pid_r}
    page_c.wait_for_selector(f'#projects .projectCard[data-id="{pid_r}"]')
    assert snapshot(folder_r) == second_r and projects.read(folder_r / "project.json")["title"] == title2r
    assert not blocked_c and not errors_c and not blocked_d and not errors_d, (blocked_c, errors_c, blocked_d, errors_d)
    ctx_c.close()
    ctx_d.close()

    result = dict(checked="two independent browser contexts/windows for stale purge and stale restore",
                  id=pid, tokens=[token1, token2, token3], title_old=title1, title_new=title2,
                  version1_files=len(first), version1_manifest_sha256=manifest_digest(first),
                  version2_files=len(second), version2_manifest_sha256=manifest_digest(second),
                  version2_files_sha256=second, stale_purge_requests=stale_purge_count,
                  post_refresh_purge_requests=len(purge_requests) - stale_purge_count,
                  reject_body=message,
                  restore_case=dict(id=pid_r, tokens=[old_token, new_token], version2_files=len(second_r),
                                    version2_manifest_sha256=manifest_digest(second_r),
                                    stale_restore_requests=stale_restore_count,
                                    post_refresh_restore_requests=len(restore_requests) - stale_restore_count))
    print("R4-UI-EVIDENCE " + json.dumps(result, ensure_ascii=False, sort_keys=True))
    return result


if __name__ == "__main__":
    shots = Path(os.environ["YJ_R4_SHOTS"]) if os.environ.get("YJ_R4_SHOTS") else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="yanji-r4-trash-") as temp:
        base = Path(temp)
        backend = backend_checks(base / "backend-library")
        library = base / "ui-library"
        with studio.server(library) as http:
            Thread(target=http.serve_forever, daemon=True).start()
            url = "http://" + http.local
            try:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(channel="msedge", headless=True)
                    try:
                        ui = trash_window_checks(browser, url, library, shots)
                    finally:
                        browser.close()
            finally:
                http.shutdown()
    print("R4 trash admission OK: single-use UUID tokens, explicit stale rejection, metadata-failure recovery, legacy Trash, full SHA256 snapshots, two-window purge/restore regressions")
