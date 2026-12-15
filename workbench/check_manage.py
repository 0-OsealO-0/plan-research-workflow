"""PM-01 project care: isolated backend, cross-process, and real Edge checks.

All projects, notes, data and external attachments here are synthetic fixtures.
No model is called and no non-loopback request is allowed.
"""
from contextlib import contextmanager
from datetime import date
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, sleep
from unittest.mock import patch
from urllib.parse import urlparse
import json
import os
import shutil
import subprocess
import sys

import projects
import studio
import studio_tools
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
TODAY = "2026-12-15"


def create(root, title, raw="已有初步想法，想研究教室座位与无线网络信号的关系。"):
    return studio.action(root, "create", dict(title=title, raw=raw, stage="idea", kind="课程报告", end="2027-01-10", profile={}))


def archive(root, label, title, draft=None):
    view = create(root, title)
    folder = root / view["id"]
    files = {
        "notes/research.md": f"# 合成研究笔记 · {label}\n\n保留已有记录，不可被整理动作覆盖。\n",
        "runs/classroom/measurements.csv": "seat,seconds\nfront,1.2\nback,3.4\n",
        "runs/classroom/run.json": json.dumps({"label": label, "synthetic": True}, ensure_ascii=False),
        "evidence/ledger.json": json.dumps({"claims": [{"id": label, "text": "仅用于测试的合成主张"}]}, ensure_ascii=False),
        "history/version-01.txt": f"{label}：历史版本仍可读取。\n",
        "mentor/thread.json": json.dumps({"messages": [{"role": "user", "text": f"{label}：我只发送这段虚构背景。"}]}, ensure_ascii=False),
        "custom/plan.json": json.dumps({"custom": ["保留我的自定义任务", "周五前整理记录"]}, ensure_ascii=False),
    }
    for relative, content in files.items():
        path = folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    if draft:
        journey = folder / "journey.json"
        data = projects.read(journey)
        page = data.setdefault("pages", {}).setdefault(data["stage"], {"done": [False, False, False]})
        page["text"] = draft
        projects.write(journey, data)
    return view, folder


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def expect_error(call, fragment):
    try:
        call()
    except Exception as exc:
        message = str(exc)
        assert fragment in message, message
        return message
    raise AssertionError("操作应当被拒绝：" + fragment)


def child_action(root, cmd, payload, ready=None):
    code = (
        "import json,sys; from pathlib import Path; sys.path.insert(0,'.'); import studio; "
        "root=Path(sys.argv[1]); cmd=sys.argv[2]; payload=json.loads(sys.argv[3]); "
        "ready=sys.argv[4]; Path(ready).write_text('ready',encoding='utf8') if ready else None; "
        "print('@@RESULT@@'+json.dumps(studio.action(root,cmd,payload),ensure_ascii=False))"
    )
    env = {**os.environ, "PYTHONUTF8": "1"}
    proc = subprocess.run([sys.executable, "-X", "utf8", "-c", code, str(root), cmd,
                           json.dumps(payload, ensure_ascii=False), str(ready or "")],
                          cwd=str(HERE), capture_output=True, text=True, encoding="utf-8", env=env, timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout.rsplit("@@RESULT@@", 1)[1].strip())


def backend_checks(library, outside):
    library.mkdir()
    marker = outside / "原始材料绝不随项目删除.txt"
    outside.mkdir()
    marker.write_text("独立于研究书房的外部原件。", encoding="utf-8")

    # Same display titles are legal because durable ids are independent.
    triple = [create(library, "同名课程研究") for _ in range(3)]
    ids = [v["id"] for v in triple]
    assert len(set(ids)) == 3
    main, folder = archive(library, "主项目", "同名课程研究", "原始初稿：我的观察从晚自习后排开始。\n")
    before = snapshot(folder)
    original_meta = projects.read(folder / "project.json")
    original_journey = projects.read(folder / "journey.json")
    info = studio.action(library, "info", {"id": main["id"]})
    assert info["title"] == "同名课程研究" and info["kind"] == "课程报告"
    assert info["completed"] >= 0 and info["total"] > 0
    assert info["created"] and info["updated"] and info["stageLabel"]
    assert [row[2] for row in studio.action(library, "init", {})["recent"]].count("同名课程研究") == 4

    # Rename only the chosen display name; other same-name projects and all content stay intact.
    result = studio.action(library, "rename", {"id": main["id"], "title": "  整理后的名称  "})
    assert result == {"id": main["id"], "title": "整理后的名称"}
    after = snapshot(folder)
    assert {k: v for k, v in after.items() if k != "project.json"} == {k: v for k, v in before.items() if k != "project.json"}
    assert after["project.json"] != before["project.json"], "renaming must actually persist the new title"
    for key, value in original_meta.items():
        if key != "title":
            assert projects.read(folder / "project.json")[key] == value
    assert projects.read(folder / "journey.json") == original_journey
    assert studio.action(library, "info", {"id": main["id"]})["title"] == "整理后的名称"
    expect_error(lambda: studio.action(library, "rename", {"id": main["id"], "title": "  \n"}), "项目名称请填")
    assert projects.read(folder / "project.json")["title"] == "整理后的名称"

    # Moving to Trash preserves every project byte; the metadata wrapper is additive only.
    token = studio.action(library, "trash", {"id": main["id"]})["token"]
    assert not folder.exists() and (library / ".trash" / token).is_dir()
    closed = snapshot(library / ".trash" / token)
    assert all(closed[k] == v for k, v in after.items())
    listing = child_action(library, "init", {})  # a fresh process represents reopening Studio
    assert any(row["token"] == token and row["title"] == "整理后的名称" for row in listing["trash"])
    assert main["id"] not in [row[1] for row in listing["recent"]]
    expect_error(lambda: studio.action(library, "rename", {"id": main["id"], "title": "复活测试"}), "不在书房")
    expect_error(lambda: studio.action(library, "guideSave", {"id": main["id"], "rev": main["rev"], "step": "question", "text": "删除期间未保存的文字"}), "不在书房")
    expect_error(lambda: studio.action(library, "save", {"id": main["id"], "rev": main["rev"], "stage": main["stage"], "kind": main["kind"], "end": main["end"]}), "不在书房")
    assert not folder.exists(), "saves must never resurrect a trashed project"

    # Restore never replaces a colliding active directory, and recovers complete bytes otherwise.
    folder.mkdir()
    (folder / "occupant.txt").write_text("另一个同名编号目录，不可覆盖。", encoding="utf-8")
    expect_error(lambda: studio.action(library, "restore", {"token": token}), "为免覆盖")
    assert (folder / "occupant.txt").is_file() and (library / ".trash" / token).is_dir()
    shutil.rmtree(folder)
    assert studio.action(library, "restore", {"token": token}) == {"id": main["id"]}
    assert snapshot(folder) == after
    assert not (folder / ".yanji-trash.json").exists()
    assert projects.read(folder / "journey.json")["pages"][projects.read(folder / "journey.json")["stage"]]["text"] == "原始初稿：我的观察从晚自习后排开始。\n"
    assert studio.action(library, "open", {"id": main["id"]})["text"] == "原始初稿：我的观察从晚自习后排开始。\n"

    # A nested directory junction must stop permanent deletion before anything is touched.
    external_dir = outside / "linked-original"
    external_dir.mkdir()
    (external_dir / "keep.txt").write_text("联接目标中的原始材料", encoding="utf-8")
    link = library / main["id"] / "external-link"
    made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(external_dir)], capture_output=True)
    assert made.returncode == 0 and projects._is_link(link), made.stderr
    token = studio.action(library, "trash", {"id": main["id"]})["token"]
    trashed = library / ".trash" / token
    expect_error(lambda: studio.action(library, "purge", {"token": token}), "拒绝永久删除")
    assert (external_dir / "keep.txt").read_text(encoding="utf-8") == "联接目标中的原始材料"
    assert trashed.is_dir() and any(row["token"] == token for row in projects.list_trash(library))
    os.rmdir(trashed / "external-link")

    # A real deletion error after one file was removed rolls back and reports exact damage, never success.
    total, _ = projects._tree_counts(trashed)
    actual_remove = projects._remove_tree
    def broken_remove(staging):
        (staging / "notes" / "research.md").unlink()
        raise OSError("synthetic file lock")
    projects._remove_tree = broken_remove
    try:
        message = expect_error(lambda: studio.action(library, "purge", {"token": token}), "只完成了一部分")
    finally:
        projects._remove_tree = actual_remove
    assert f"原有 {total} 个文件" in message and "已删除 1 个" in message and f"剩余 {total - 1} 个" in message
    assert trashed.is_dir() and not (trashed / "notes" / "research.md").exists()
    assert any(row["token"] == token for row in projects.list_trash(library))
    assert projects.read(trashed / "project.json")["title"] == "整理后的名称"
    assert (library / ".trash").is_dir()
    assert not list((library / ".trash").glob(".purging-*"))

    def stop_before_any_removal(staging):
        raise OSError("synthetic occupied handle")
    projects._remove_tree = stop_before_any_removal
    try:
        message = expect_error(lambda: studio.action(library, "purge", {"token": token}), "没有删除文件")
    finally:
        projects._remove_tree = actual_remove
    assert "完整保留在回收站" in message and trashed.is_dir()
    assert studio.action(library, "purge", {"token": token}) == {"token": token, "deleted": True}
    assert not trashed.exists() and marker.read_text(encoding="utf-8") == "独立于研究书房的外部原件。"
    assert (external_dir / "keep.txt").is_file()

    # A real read-only root file fails before deletion reaches the identity files.
    # The rolled-back entry must stay visible in the Trash and retain all originals.
    readonly = create(library, "只读文件不可丢")
    readonly_token = studio.action(library, "trash", {"id": readonly["id"]})["token"]
    readonly_trash = library / ".trash" / readonly_token
    held = readonly_trash / "z-用户资料.txt"
    held.write_text("合成用户原始资料，文件属性只读。", encoding="utf-8")
    os.chmod(held, os.stat(held).st_mode & ~0o222)
    readonly_before = snapshot(readonly_trash)
    try:
        message = expect_error(lambda: studio.action(library, "purge", {"token": readonly_token}), "只完成了一部分")
        assert "退回回收站" in message
        # A read-only file can fail after another ordinary file was already unlinked.
        # The report must be honest about that partial deletion, while both identity
        # files (and thus the recoverable Trash entry) remain intact for inspection.
        assert readonly_trash.is_dir() and held.read_text(encoding="utf-8") == "合成用户原始资料，文件属性只读。"
        readonly_after = snapshot(readonly_trash)
        assert set(readonly_after) < set(readonly_before)
        assert all(readonly_after[name] == readonly_before[name] for name in readonly_after)
        assert any(row["token"] == readonly_token and row["title"] == "只读文件不可丢" for row in projects.list_trash(library))
    finally:
        os.chmod(held, os.stat(held).st_mode | 0o200)
    assert studio.action(library, "purge", {"token": readonly_token}) == {"token": readonly_token, "deleted": True}

    # Even if an earlier partial deletion already removed both identity files,
    # rollback restores a minimal index marker so the remaining files are not
    # stranded invisibly; a later purge can retry and finish the job.
    damaged = create(library, "索引丢失仍可见")
    damaged_token = studio.action(library, "trash", {"id": damaged["id"]})["token"]
    damaged_trash = library / ".trash" / damaged_token
    def broken_after_identity_loss(staging):
        for name in (projects.TRASH_META, "project.json"):
            (staging / name).unlink()
        raise OSError("synthetic failure after old metadata deletion order")
    projects._remove_tree = broken_after_identity_loss
    try:
        message = expect_error(lambda: studio.action(library, "purge", {"token": damaged_token}), "只完成了一部分")
    finally:
        projects._remove_tree = actual_remove
    assert "只完成了一部分" in message and "退回回收站" in message and damaged_trash.is_dir(), message
    assert not (damaged_trash / "project.json").exists(), "must not fabricate original research metadata"
    visible = {row["token"]: row for row in projects.list_trash(library)}
    assert damaged_token in visible and visible[damaged_token]["title"] == "索引丢失仍可见"
    assert projects.read(damaged_trash / projects.TRASH_META)["recoveredAfterPartialDeletion"] is True
    assert studio.action(library, "purge", {"token": damaged_token}) == {"token": damaged_token, "deleted": True}
    assert not damaged_trash.exists()

    # The route lookup, identity check and run creation share the root lock.
    # A Trash request arriving after a real experiment has started must wait;
    # after the experiment commits, the entire project moves as one tree and
    # restores without any recreated old-path directory.
    gap = create(library, "实验与回收站串行")
    gap_folder = library / gap["id"]
    entered, release = Event(), Event()
    original_route = studio_tools.journey.route
    outcomes = {}
    def paused_route(path):
        if path.name == gap["id"] and not entered.is_set():
            entered.set()
            assert release.wait(8), "test did not release paused route"
        return original_route(path)
    def run_experiment():
        try:
            outcomes["run"] = studio_tools.execute(gap_folder, "experiment", dict(demo=True, windows="1,3,5"))
        except BaseException as exc:
            outcomes["run_error"] = exc
            entered.set()
    def move_to_trash():
        try:
            outcomes["trash"] = studio.action(library, "trash", {"id": gap["id"]})
        except BaseException as exc:
            outcomes["trash_error"] = exc
    with patch.object(studio_tools.journey, "route", paused_route):
        runner = Thread(target=run_experiment)
        runner.start()
        assert entered.wait(5), "experiment did not reach route lookup"
        mover = Thread(target=move_to_trash)
        mover.start()
        try:
            sleep(0.3)
            assert mover.is_alive(), "Trash bypassed the experiment root lock"
            assert gap_folder.is_dir(), "project moved while experiment still owned the root lock"
        finally:
            release.set()
            runner.join(12)
            mover.join(12)
    assert not runner.is_alive() and not mover.is_alive()
    assert "run_error" not in outcomes and "trash_error" not in outcomes, (outcomes.get("run_error"), outcomes.get("trash_error"))
    saved_run_key = outcomes["run"]["key"]
    assert saved_run_key and outcomes["run"]["samples"] == 156
    assert not gap_folder.exists()
    gap_token = outcomes["trash"]["token"]
    gap_trash = library / ".trash" / gap_token
    assert gap_trash.is_dir() and projects.read(gap_trash / "project.json")["title"] == "实验与回收站串行"
    assert studio.action(library, "restore", {"token": gap_token})["id"] == gap["id"]
    assert gap_folder.is_dir()
    restored_runs = studio_tools.execute(gap_folder, "runs", {})
    assert len(restored_runs) == 1
    assert restored_runs[0]["key"] == saved_run_key

    # A separate OS process must wait for Studio's root lock before moving an active project.
    other = create(library, "跨进程整理")["id"]
    ready = outside / "child-ready.flag"
    code = (
        "import json,sys; from pathlib import Path; sys.path.insert(0,'.'); import studio; "
        "root=Path(sys.argv[1]); Path(sys.argv[3]).write_text('ready',encoding='utf8'); "
        "print('@@RESULT@@'+json.dumps(studio.action(root,'trash',{'id':sys.argv[2]}),ensure_ascii=False))"
    )
    with projects.project_lock(library):
        proc = subprocess.Popen([sys.executable, "-X", "utf8", "-c", code, str(library), other, str(ready)],
                                cwd=str(HERE), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                env={**os.environ, "PYTHONUTF8": "1"})
        deadline = monotonic() + 12
        while not ready.exists() and monotonic() < deadline:
            sleep(0.03)
        assert ready.exists(), "child did not reach its protected action"
        sleep(0.35)
        assert proc.poll() is None, "child ignored the cross-process lock"
        assert (library / other).is_dir()
    stdout, stderr = proc.communicate(timeout=15)
    assert proc.returncode == 0, stderr
    token_other = json.loads(stdout.rsplit("@@RESULT@@", 1)[1])["token"]
    assert not (library / other).exists() and (library / ".trash" / token_other).is_dir()

    # Old archives with only the original project.json shape remain manageable and keep extra fields.
    legacy = library / "legacy-old-001"
    legacy.mkdir()
    projects.write(legacy / "project.json", {"title": "旧版存档", "question": "旧问题", "hypothesis": "旧假设", "ownerMemo": "旧字段不丢"})
    old_hash = snapshot(legacy)
    assert any(row[1] == "legacy-old-001" for row in studio.action(library, "init", {})["recent"])
    studio.action(library, "rename", {"id": "legacy-old-001", "title": "旧版存档（改名）"})
    assert projects.read(legacy / "project.json")["ownerMemo"] == "旧字段不丢"
    old_token = studio.action(library, "trash", {"id": "legacy-old-001"})["token"]
    assert studio.action(library, "restore", {"token": old_token})["id"] == "legacy-old-001"
    legacy_after = snapshot(legacy)
    assert {k: v for k, v in legacy_after.items() if k != "project.json"} == {k: v for k, v in old_hash.items() if k != "project.json"}
    assert legacy_after["project.json"] != old_hash["project.json"]
    assert projects.read(legacy / "project.json")["hypothesis"] == "旧假设"
    print("PM-01 backend OK: duplicate names, rename, full recovery, external junction guard, exact partial failure, cross-process lock, legacy archive")


def new_page(browser, url, width=1200, height=1000):
    context = browser.new_context(viewport={"width": width, "height": height})
    blocked, errors = [], []
    def route_only_local(route):
        if urlparse(route.request.url).hostname in ("127.0.0.1", "localhost"):
            route.continue_()
        else:
            blocked.append(route.request.url)
            route.abort()
    context.route("**/*", route_only_local)
    page = context.new_page()
    page.set_default_timeout(10000)
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(url)
    return context, page, blocked, errors


def card_for(page, title):
    return page.locator("#projects .projectCard").filter(has=page.locator(".projectOpen strong", has_text=title)).first


def open_manage(page, title):
    page.get_by_role("button", name="管理项目：" + title, exact=True).first.click()
    page.wait_for_selector(".projectMenu")


def browser_checks(browser, url, library, outside, shots):
    # Two equal titles prove controls attach to the chosen stable id, not a title lookup.
    title, duplicate = "同名课堂观察", "同名课堂观察"
    context, page, blocked, errors = new_page(browser, url)
    page.wait_for_selector("#recent:not([hidden])")
    assert page.locator("#projects .projectCard").count() == 3
    assert page.locator(".projectOpen strong", has_text=title).count() == 2
    assert page.locator("#trashToggle").is_visible()
    first_more = card_for(page, title).locator(".projectMore")
    assert first_more.get_attribute("aria-label").startswith("管理项目：")
    first_more.click()
    assert page.locator(".projectMenu").count() == 1
    assert first_more.get_attribute("aria-expanded") == "true" or page.locator("#projects .projectMore").first.get_attribute("aria-expanded") == "true"
    if shots:
        page.screenshot(path=str(shots / "pm01-desktop-menu.png"), full_page=True)
    page.get_by_role("button", name="查看项目信息", exact=True).click()
    page.wait_for_selector(".projectInfo")
    assert "课程报告" in page.inner_text(".projectInfo") and "研究阶段" in page.inner_text(".projectInfo")
    page.wait_for_function("() => document.activeElement === document.querySelector('.projectInfo h4')")
    page.keyboard.press("Escape")
    assert page.locator(".projectMenu,.projectInfo").count() == 0
    page.wait_for_function("() => document.activeElement?.classList.contains('projectMore')")

    # Rename: invalid input stays editable with inline reason; cancel/Escape never commit.
    open_manage(page, title)
    page.get_by_role("button", name="重命名", exact=True).click()
    field = page.locator("[data-part=rename-input]")
    assert field.evaluate("x => document.activeElement === x")
    field.fill("   ")
    with page.expect_response(lambda r: r.url.endswith("/rename")) as failed:
        field.press("Enter")
    assert failed.value.status != 200
    page.wait_for_selector(".projectError")
    assert "项目名称请填" in page.inner_text(".projectError")
    assert page.locator("[data-part=rename-input]").input_value() == "   "
    assert page.locator(".projectOpen strong", has_text=title).count() == 2
    page.fill("[data-part=rename-input]", "不应保存的草稿")
    page.click("[data-part=rename-cancel]")
    assert page.locator(".projectEditor").count() == 0
    assert page.locator(".projectOpen strong", has_text=title).count() == 2
    assert page.locator(".projectOpen strong", has_text="不应保存的草稿").count() == 0
    open_manage(page, title)
    page.get_by_role("button", name="重命名", exact=True).click()
    page.fill("[data-part=rename-input]", "不应保存的 Esc 草稿")
    page.keyboard.press("Escape")
    assert page.locator(".projectEditor").count() == 0 and page.locator(".projectOpen strong", has_text=title).count() == 2

    renamed = "课堂观察·已整理"
    open_manage(page, title)
    page.get_by_role("button", name="重命名", exact=True).click()
    page.fill("[data-part=rename-input]", "  " + renamed + "  ")
    with page.expect_response(lambda r: r.url.endswith("/rename")) as renamed_response:
        page.locator("[data-part=rename-input]").press("Enter")
    assert renamed_response.value.status == 200
    page.wait_for_function("title => [...document.querySelectorAll('.projectOpen strong')].some(x => x.textContent === title)", arg=renamed)
    assert page.locator(".projectOpen strong", has_text=title).count() == 1
    assert renamed in page.inner_text("#state") and "保持不变" in page.inner_text("#state")
    active = studio.action(library, "init", {})["recent"]
    assert sorted(row[2] for row in active) == sorted([title, renamed, "编辑中的合成项目"])

    # Reviewer R3: a management mutation may commit before /init refresh fails.
    # Exercise all four real routes with one injected local refresh fault; the
    # backend is the source of truth, and the UI must report success + stale
    # snapshot with a read-only retry, never invite a duplicate destructive click.
    refresh_fault = {"armed": False, "hits": 0}
    def local_refresh_fault(route):
        if refresh_fault["armed"] and urlparse(route.request.url).path == "/init":
            refresh_fault["armed"] = False
            refresh_fault["hits"] += 1
            route.fulfill(status=503, content_type="application/json", body=json.dumps("合成的首页读取失败"))
        else:
            route.continue_()
    page.route("**/init", local_refresh_fault)
    final_title = "课堂观察·已整理（首页已核对）"
    open_manage(page, renamed)
    page.get_by_role("button", name="重命名", exact=True).click()
    page.fill("[data-part=rename-input]", "  " + final_title + "  ")
    refresh_fault["armed"] = True
    with page.expect_response(lambda r: r.url.endswith("/rename")) as committed_rename:
        page.locator("[data-part=rename-input]").press("Enter")
    assert committed_rename.value.status == 200
    page.wait_for_selector("#error .errorRetry")
    assert refresh_fault["hits"] == 1
    listed_titles = page.locator("#projects .projectOpen strong").all_text_contents()
    assert final_title in listed_titles and renamed not in listed_titles
    assert "已经成功保存并生效" in page.inner_text("#error") and "首页刷新失败" in page.inner_text("#error") and "不必重复提交" in page.inner_text("#error"), page.inner_text("#error")
    assert "已重命名为" in page.inner_text("#state") and "首页列表已按确认结果更新" in page.inner_text("#state")
    assert page.locator("#error .errorRetry").is_visible()
    assert next(row[2] for row in studio.action(library, "init", {})["recent"] if row[1] == first["id"]) == final_title
    page.wait_for_function("title => document.activeElement?.dataset.part === 'more' && document.activeElement.closest('.projectCard')?.querySelector('.projectOpen strong')?.textContent === title", arg=final_title)
    with page.expect_response(lambda r: urlparse(r.url).path == "/init" and r.request.method == "POST") as rename_refreshed:
        page.click("#refreshLibrary")
    assert rename_refreshed.value.status == 200
    page.wait_for_function("() => document.querySelector('#error').hidden")
    assert "已重新读取首页" in page.inner_text("#state")
    page.wait_for_function("() => document.activeElement?.classList.contains('projectMore')")
    renamed = final_title

    # Trash commits; the stale refresh must still remove the row locally and
    # admit the confirmed move. Retrying /init must not attempt /trash again.
    refresh_fault["armed"] = True
    open_manage(page, renamed)
    page.get_by_role("button", name="移至回收站…", exact=True).click()
    with page.expect_response(lambda r: r.url.endswith("/trash")) as committed_trash:
        card_for(page, renamed).locator(".projectDelete .dangerConfirm").click()
    assert committed_trash.value.status == 200
    page.wait_for_selector("#error .errorRetry")
    assert refresh_fault["hits"] == 2
    assert page.locator(".projectOpen strong", has_text=renamed).count() == 0
    assert "移入回收站" in page.inner_text("#state") and "首页列表已按确认结果更新" in page.inner_text("#state")
    assert "已经成功保存并生效" in page.inner_text("#error") and "不必重复提交" in page.inner_text("#error")
    backend_after_trash = studio.action(library, "init", {})
    assert not any(row[1] == first["id"] for row in backend_after_trash["recent"])
    assert any(row["title"] == renamed for row in backend_after_trash["trash"])
    with page.expect_response(lambda r: urlparse(r.url).path == "/init" and r.request.method == "POST") as trash_refreshed:
        page.click("#refreshLibrary")
    assert trash_refreshed.value.status == 200
    page.wait_for_function("() => document.querySelector('#error').hidden")
    assert "已重新读取首页" in page.inner_text("#state") and page.locator(".projectOpen strong", has_text=renamed).count() == 0
    page.wait_for_function("() => document.activeElement?.classList.contains('projectMore')")

    # Restore commits; with a failed refresh the row is immediately back home
    # and no longer offered as a Trash item. The retry is a read only.
    refresh_fault["armed"] = True
    page.click("#trashToggle")
    page.wait_for_selector("#trashPanel:not([hidden]) .trashItem")
    with page.expect_response(lambda r: r.url.endswith("/restore")) as committed_restore:
        page.get_by_role("button", name="恢复项目", exact=True).click()
    assert committed_restore.value.status == 200
    page.wait_for_selector("#error .errorRetry")
    assert refresh_fault["hits"] == 3
    assert page.locator(".projectOpen strong", has_text=renamed).count() == 1 and page.locator("#trashPanel .trashItem").count() == 0
    assert "已恢复" in page.inner_text("#state") and "首页列表已按确认结果更新" in page.inner_text("#state")
    assert "已经成功保存并生效" in page.inner_text("#error")
    page.wait_for_function("title => document.activeElement?.dataset.part === 'more' && document.activeElement.closest('.projectCard')?.querySelector('.projectOpen strong')?.textContent === title", arg=renamed)
    with page.expect_response(lambda r: urlparse(r.url).path == "/init" and r.request.method == "POST") as restore_refreshed:
        page.click("#refreshLibrary")
    assert restore_refreshed.value.status == 200
    page.wait_for_function("() => document.querySelector('#error').hidden")
    assert "已重新读取首页" in page.inner_text("#state") and any(row[1] == first["id"] for row in studio.action(library, "init", {})["recent"])

    # Real URL trash button first, then a background project menu and a purge
    # confirm. Escape must dismiss the trash layer before an unrelated menu.
    open_manage(page, renamed)
    page.get_by_role("button", name="移至回收站…", exact=True).click()
    card_for(page, renamed).locator(".projectDelete .dangerConfirm").click()
    page.wait_for_selector("#trashToggle:has-text('1')")
    page.click("#trashToggle")
    open_manage(page, title)
    assert page.locator(".projectMenu").count() == 1 and page.locator("#trashPanel .trashItem").count() == 1
    page.locator("#trashPanel .trashItem").get_by_role("button", name="永久删除…", exact=True).click()
    assert page.locator(".trashConfirm").count() == 1 and page.locator(".projectMenu").count() == 1
    page.keyboard.press("Escape")
    assert page.locator(".trashConfirm").count() == 0 and page.locator(".projectMenu").count() == 1 and page.locator("#trashPanel .trashItem").count() == 1
    page.keyboard.press("Escape")
    assert page.locator("#trashPanel").is_hidden() and page.locator(".projectMenu").count() == 1
    page.keyboard.press("Escape")
    assert page.locator(".projectMenu").count() == 0
    page.wait_for_function("() => document.activeElement?.classList.contains('projectMore')")

    # Purge commits and removes the Trash row locally even when /init fails.
    page.click("#trashToggle")
    page.locator("#trashPanel .trashItem").get_by_role("button", name="永久删除…", exact=True).click()
    refresh_fault["armed"] = True
    with page.expect_response(lambda r: r.url.endswith("/purge")) as committed_purge:
        page.locator("#trashPanel .dangerConfirm").click()
    assert committed_purge.value.status == 200
    page.wait_for_selector("#error .errorRetry")
    assert refresh_fault["hits"] == 4
    assert page.locator("#trashPanel .trashItem").count() == 0 and page.locator(".projectOpen strong", has_text=renamed).count() == 0
    assert "已永久删除" in page.inner_text("#state") and "首页列表已按确认结果更新" in page.inner_text("#state")
    assert "已经成功保存并生效" in page.inner_text("#error") and "不必重复提交" in page.inner_text("#error")
    assert not (library / ".trash").exists() or not any((library / ".trash").iterdir())
    # Purge has no remaining row to focus; focus stays on the still-present
    # Trash toggle (currently empty), not on the removed destructive button.
    page.wait_for_function("() => document.activeElement?.id === 'trashToggle'")
    # Supply a fresh synthetic project for the downstream UI scenarios; the
    # previous fixture was deliberately purged and is never resurrected.
    renamed = "课堂观察·二次核对"
    fresh, fresh_folder = archive(library, "丙项目", renamed, draft)
    fixture_hashes["notes/research.md"] = sha256((fresh_folder / "notes/research.md").read_bytes()).hexdigest()
    with page.expect_response(lambda r: urlparse(r.url).path == "/init" and r.request.method == "POST") as purge_refreshed:
        page.click("#refreshLibrary")
    assert purge_refreshed.value.status == 200
    page.wait_for_function("() => document.querySelector('#error').hidden")
    assert "已重新读取首页" in page.inner_text("#state") and page.locator(".projectOpen strong", has_text=renamed).count() == 1

    # Delete asks inline, cancel leaves everything, confirm moves and announces recoverability.
    card = card_for(page, renamed)
    open_manage(page, renamed)
    page.get_by_role("button", name="移至回收站…", exact=True).click()
    warning = card.locator(".projectDelete")
    assert renamed in warning.inner_text() and "可以恢复" in warning.inner_text() and "原始文件不会被删除" in warning.inner_text()
    assert page.locator(".projectDelete").count() == 1 and page.locator("#workspace:visible").count() == 0
    warning.get_by_role("button", name="取消", exact=True).click()
    assert page.locator(".projectDelete").count() == 0 and page.locator(".projectOpen strong", has_text=renamed).count() == 1
    open_manage(page, renamed)
    page.get_by_role("button", name="移至回收站…", exact=True).click()
    card_for(page, renamed).locator(".projectDelete .dangerConfirm").click()
    page.wait_for_function("() => document.querySelector('#state').textContent.includes('移入回收站')")
    page.wait_for_selector("#trashToggle:has-text('1')")
    assert page.locator(".projectOpen strong", has_text=renamed).count() == 0
    assert page.locator(".projectOpen strong", has_text=title).count() == 1
    assert "移入回收站" in page.inner_text("#state") and "恢复" in page.inner_text("#state")
    page.click("#trashToggle")
    page.wait_for_selector("#trashPanel:not([hidden]) .trashItem")
    assert renamed in page.inner_text("#trashPanel") and "恢复项目" in page.inner_text("#trashPanel")
    if shots:
        page.screenshot(path=str(shots / "pm01-desktop-trash.png"), full_page=True)

    # Restart: reload from disk still shows recoverable Trash; no automatic purge.
    page.reload()
    page.wait_for_selector("#trashToggle:has-text('1')")
    page.click("#trashToggle")
    assert page.locator("#trashPanel .trashItem").count() == 1 and renamed in page.inner_text("#trashPanel")
    with page.expect_response(lambda r: r.url.endswith("/restore")) as restored:
        page.locator("#trashPanel .trashItem").get_by_role("button", name="恢复项目", exact=True).click()
    assert restored.value.status == 200
    page.wait_for_function("title => [...document.querySelectorAll('.projectOpen strong')].some(x=>x.textContent===title)", arg=renamed)
    assert "已恢复" in page.inner_text("#state") and "保留" in page.inner_text("#state")
    assert page.locator("#projects .projectOpen small").count() == 3
    open_project = card_for(page, renamed).locator(".projectOpen")
    open_project.click()
    page.wait_for_selector("#workspace:not([hidden])")
    page.wait_for_selector("#steps label", state="attached")
    assert "原始合成正文" in page.input_value("#draft"), "restored draft must open in the real editor"
    # Back home: the saved sentinel and all sidecar files must still be present on disk.
    page.click("#back")
    page.wait_for_selector("#home:not([hidden])")
    restored_folder = next((library / row[1] for row in studio.action(library, "init", {})["recent"] if row[2] == renamed))
    assert "原始合成正文" in studio.action(library, "open", {"id": restored_folder.name})["text"]
    assert sha256((restored_folder / "notes/research.md").read_bytes()).hexdigest() == fixture_hashes["notes/research.md"]
    assert (outside / "外部原件.txt").is_file()

    # Trash again, inspect irreversible warning, cancel, then confirm on the same inline panel.
    open_manage(page, renamed)
    page.get_by_role("button", name="移至回收站…", exact=True).click()
    card_for(page, renamed).locator(".projectDelete .dangerConfirm").click()
    page.wait_for_selector("#trashToggle:has-text('1')")
    page.click("#trashToggle")
    row = page.locator("#trashPanel .trashItem").first
    row.get_by_role("button", name="永久删除…", exact=True).click()
    confirm = row.locator(".trashConfirm")
    assert renamed in confirm.inner_text() and "不可恢复" in confirm.inner_text() and "原始文件" in confirm.inner_text()
    assert page.locator(".trashConfirm").count() == 1
    if shots:
        page.screenshot(path=str(shots / "pm01-desktop-confirm.png"), full_page=True)
    confirm.get_by_role("button", name="取消", exact=True).click()
    assert page.locator(".trashConfirm").count() == 0 and page.locator("#trashPanel .trashItem").count() == 1
    row.get_by_role("button", name="永久删除…", exact=True).click()
    with page.expect_response(lambda r: r.url.endswith("/purge")) as purged:
        row.locator(".dangerConfirm").click()
    assert purged.value.status == 200
    page.wait_for_function("() => !document.querySelector('#trashPanel .trashItem')")
    assert "已永久删除" in page.inner_text("#state") and "不可恢复" in page.inner_text("#state")
    assert not restored_folder.exists() and (outside / "外部原件.txt").read_text(encoding="utf-8") == "只属于测试的外部原始材料"
    assert sha256((outside / "外部原件.txt").read_bytes()).hexdigest() == fixture_hashes["external"]
    assert not blocked and not errors, (blocked, errors)
    context.close()

    # Another real window deletes the open project; both guided-save and ordinary save keep local text.
    editor_ctx, editor, blocked_a, errors_a = new_page(browser, url)
    editor.wait_for_selector("#recent:not([hidden])")
    editor.locator(".projectOpen", has_text="编辑中的合成项目").click()
    editor.wait_for_selector("#workspace:not([hidden])")
    editor.wait_for_selector("#goFirst"); editor.click("#goFirst")
    editor.wait_for_selector("#guideInput:focus")
    local_text = "这是我还在写的观察：后排信号变弱，不应在删除后消失于界面。"
    editor.fill("#guideInput", local_text)
    before_rev = editor.evaluate("doc.rev")
    remover_ctx, remover, blocked_b, errors_b = new_page(browser, url)
    remover.wait_for_selector("#recent:not([hidden])")
    open_manage(remover, "编辑中的合成项目")
    remover.get_by_role("button", name="移至回收站…", exact=True).click()
    card_for(remover, "编辑中的合成项目").locator(".projectDelete .dangerConfirm").click()
    remover.wait_for_selector("#trashToggle:has-text('1')")
    with editor.expect_response(lambda r: r.url.endswith("/guideSave") and r.request.method == "POST") as stale:
        editor.click("#guideSave")
    assert stale.value.status != 200
    editor.wait_for_function("() => !guideBusy")
    assert editor.input_value("#guideInput") == local_text
    assert editor.evaluate("doc.rev") == before_rev
    assert editor.locator("#guideRetry").is_hidden(), "loading a deleted project cannot be offered as a retry"
    status_text = editor.inner_text("#guideStatus")
    assert "移入回收站" in status_text and "没有被覆盖" in status_text and "返回首页" in status_text and "恢复项目" in status_text, status_text
    assert not (library / "编辑中的合成项目").exists(), "stale editor must not resurrect the deleted project"
    # Ordinary save also fails honestly and leaves the typed正文 untouched for copying.
    marker_text = "\n隔离补充：这段正文也不能被覆盖。"
    editor.fill("#draft", editor.input_value("#draft") + marker_text)
    with editor.expect_response(lambda r: r.url.endswith("/save") and r.request.method == "POST") as stale_save:
        editor.click("#save")
    assert stale_save.value.status != 200
    editor.wait_for_function("() => !document.querySelector('#error').hidden")
    assert marker_text in editor.input_value("#draft") and "不在书房" in editor.inner_text("#error")
    # Restoring in the other window makes a new open successful; old buffered text never auto-commits.
    remover.click("#trashToggle")
    with remover.expect_response(lambda r: r.url.endswith("/restore")) as recovered:
        remover.get_by_role("button", name="恢复项目", exact=True).click()
    assert recovered.value.status == 200
    remover.wait_for_selector(".projectOpen:has-text('编辑中的合成项目')")
    restored_id = next(row[1] for row in studio.action(library, "init", {})["recent"] if row[2] == "编辑中的合成项目")
    saved = projects.read(library / restored_id / "journey.json")
    saved_pages = "\n".join(page.get("text", "") for page in saved.get("pages", {}).values())
    assert local_text not in saved_pages and marker_text not in saved_pages
    assert not blocked_a and not errors_a and not blocked_b and not errors_b, (blocked_a, errors_a, blocked_b, errors_b)
    editor_ctx.close(); remover_ctx.close()

    # 360px: no clipping, every action reachable; one inline surface at a time.
    mobile_ctx, mobile, blocked_m, errors_m = new_page(browser, url, width=360, height=780)
    mobile.wait_for_selector("#recent:not([hidden])")
    assert mobile.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    mobile.get_by_role("button", name="管理项目：同名课堂观察", exact=True).last.click()
    mobile.get_by_role("button", name="重命名", exact=True).click()
    assert mobile.locator("[data-part=rename-input]").is_visible()
    assert mobile.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    if shots:
        mobile.screenshot(path=str(shots / "pm01-360-rename.png"), full_page=True)
    mobile.click("[data-part=rename-cancel]")
    open_manage(mobile, "编辑中的合成项目")
    mobile.get_by_role("button", name="移至回收站…", exact=True).click()
    assert mobile.locator(".projectDelete").is_visible()
    assert mobile.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    if shots:
        mobile.screenshot(path=str(shots / "pm01-360-delete.png"), full_page=True)
    mobile.locator(".projectDelete .dangerConfirm").click()
    mobile.wait_for_selector("#trashToggle:has-text('1')")
    mobile.click("#trashToggle")
    mobile.locator(".trashItem").first.get_by_role("button", name="永久删除…", exact=True).click()
    assert mobile.locator(".trashConfirm").is_visible() and mobile.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    if shots:
        mobile.screenshot(path=str(shots / "pm01-360-confirm.png"), full_page=True)
    mobile.keyboard.press("Escape")
    assert mobile.locator(".trashConfirm").count() == 0
    assert mobile.locator("#trashPanel .trashItem").count() == 1
    assert not blocked_m and not errors_m, (blocked_m, errors_m)
    mobile_ctx.close()
    print("PM-01 browser OK: inline menu/info/rename, invalid and cancelled edits, duplicate-name targeting, trash/reload/restore, irreversible confirm, deleted-project edit conflict, 360px")


if __name__ == "__main__":
    shots = Path(os.environ["YJ_PM01_SHOTS"]) if os.environ.get("YJ_PM01_SHOTS") else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="yanji-pm01-") as temp:
        base = Path(temp)
        backend_checks(base / "backend-library", base / "backend-outside")

        library, outside = base / "ui-library", base / "ui-outside"
        outside.mkdir()
        sentinel_external = outside / "外部原件.txt"
        sentinel_external.write_text("只属于测试的外部原始材料", encoding="utf-8")
        draft = "原始合成正文：晚自习后排 Wi-Fi 格数更少；仅用于界面测试。\n"
        archive(library, "乙项目", "同名课堂观察")
        first, first_folder = archive(library, "甲项目", "同名课堂观察", draft)
        editing, _ = archive(library, "编辑项目", "编辑中的合成项目")
        fixture_hashes = snapshot(first_folder)
        fixture_hashes["external"] = sha256(sentinel_external.read_bytes()).hexdigest()
        with studio.server(library) as http:
            Thread(target=http.serve_forever, daemon=True).start()
            url = "http://" + http.local
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(channel="msedge", headless=True)
                    try:
                        browser_checks(browser, url, library, outside, shots)
                    finally:
                        browser.close()
            finally:
                http.shutdown()
    print("PM-01 OK: synthetic isolated backend, restart/process lock, real Chromium UI, 360px; no real model or external requests")
