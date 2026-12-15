"""R2 offline regression: a detected race must never look like a saved receipt.

Every project is synthetic and lives in a TemporaryDirectory. The injected
writes below model a second, non-cooperating writer arriving after a guide
mutation was computed but before Studio commits it. No network or model is used.
"""
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import hashlib
import json

import journey as j
import planner
import projects as lab
import research_guide as guided
import studio


@contextmanager
def temporary_library():
    with TemporaryDirectory(prefix="yanji-r2-") as folder:
        root = Path(folder) / "library"
        root.mkdir()
        yield root


def create(root, title="R2 合成项目"):
    return studio.action(
        root,
        "create",
        dict(title=title, raw="我对教室里的网络差异有初步想法，想先观察。",
             stage="explore", kind="课程报告", end="2027-01-10", profile={}),
    )


def disk(root, doc):
    return lab.read(Path(root) / doc["id"] / "journey.json")


def revision(root, doc):
    return hashlib.sha256((Path(root) / doc["id"] / "journey.json").read_bytes()).hexdigest()


def conflict(call):
    try:
        call()
    except ValueError as exc:
        message = str(exc)
        assert "保存冲突" in message and ("没有保存" in message or "没有写入" in message), message
        return message
    raise AssertionError("并发改动已被覆盖，操作仍被报告为成功")


def other_window(root, doc, marker):
    """Change one field on disk without Studio's lock, like an external writer."""
    path = Path(root) / doc["id"] / "journey.json"
    other = lab.read(path)
    other["request"] = marker
    lab.write(path, other)
    return other


def save_race(root):
    doc = create(root, "R2 注入保存")
    sid = doc["guide"]["current"]["id"]
    before = disk(root, doc)
    original = guided.save
    marker = "第二个写入者：保存时保留"
    canary = "CANARY_NOT_SAVED：这段文字没有被写进磁盘"

    def raced(data, step, text, today=None):
        outcome = original(data, step, text, today)
        other_window(root, doc, marker)
        # Returning the in-memory mutation is exactly what the old code did;
        # only the caller's commit check can distinguish it from a real save.
        assert outcome["changed"] and outcome["appended"]
        return outcome

    with patch.object(guided, "save", raced):
        conflict(lambda: studio.action(root, "guideSave",
                                       {"id": doc["id"], "rev": doc["rev"], "step": sid, "text": canary}))
    after = disk(root, doc)
    assert after["request"] == marker
    assert canary not in after.get("pages", {}).get(doc["stage"], {}).get("text", "")
    assert sid not in after.get("guided", {}).get("tracks", {}).get("explore", {}).get("records", {})
    assert after.get("guided") == before.get("guided")
    latest_rev = revision(root, doc)
    assert latest_rev != doc["rev"]

    # Explicit retry after the conflict reopens from the other writer's version.
    saved = studio.action(root, "guideSave",
                          {"id": doc["id"], "rev": latest_rev, "step": sid, "text": canary})
    committed = disk(root, doc)
    assert saved["rev"] == revision(root, doc) and saved["rev"] == studio.revision(Path(root) / doc["id"] / "journey.json")
    assert saved["text"] == committed["pages"][doc["stage"]]["text"]
    assert committed["request"] == marker, "重试覆盖了另一窗口的改动"
    assert committed["pages"][doc["stage"]]["text"].count(canary) == 1
    assert saved["guideReceipt"]["appended"] is True and saved["guideReceipt"]["changed"] is True

    # Retrying the request that already won is a receipt, not another append.
    again = studio.action(root, "guideSave",
                          {"id": doc["id"], "rev": latest_rev, "step": sid, "text": canary})
    final = disk(root, doc)
    assert final == committed and final["pages"][doc["stage"]]["text"].count(canary) == 1
    assert again["rev"] == saved["rev"]
    receipt = again["guideReceipt"]
    assert receipt["changed"] is False and receipt["alreadySaved"] is True
    assert receipt["kind"] == "save" and "appended" not in receipt

    # Same content without an intervening revision is also a no-op. A different
    # edit still carrying the old revision must be refused.
    unchanged = studio.action(root, "guideSave",
                              {"id": doc["id"], "rev": again["rev"], "step": sid, "text": canary})
    assert unchanged["guideReceipt"]["changed"] is False and disk(root, doc) == final
    conflict(lambda: studio.action(root, "guideSave",
                                   {"id": doc["id"], "rev": latest_rev, "step": sid, "text": "不同内容，不得覆盖"}))
    assert disk(root, doc) == final
    print("R2 save OK: injected write -> explicit conflict, other change preserved, retry appends once, same-content retry is idempotent")


def skip_race(root):
    doc = create(root, "R2 注入跳过")
    sid = doc["guide"]["current"]["id"]
    before = disk(root, doc)
    original_pages = before["pages"]
    original = guided.skip
    marker = "第二个写入者：跳过时保留"

    def raced(data, step, today=None):
        outcome = original(data, step, today)
        other_window(root, doc, marker)
        assert outcome["changed"]
        return outcome

    with patch.object(guided, "skip", raced):
        conflict(lambda: studio.action(root, "guideSkip",
                                       {"id": doc["id"], "rev": doc["rev"], "step": sid}))
    after = disk(root, doc)
    assert after["request"] == marker and after["stage"] == "explore"
    assert sid not in after.get("guided", {}).get("tracks", {}).get("explore", {}).get("skipped", [])
    assert after.get("guided") == before.get("guided")

    retry = studio.action(root, "guideSkip", {"id": doc["id"], "rev": revision(root, doc), "step": sid})
    final = disk(root, doc)
    skips = final["guided"]["tracks"]["explore"]["skipped"]
    assert retry["rev"] == revision(root, doc) and final["request"] == marker
    assert skips.count(sid) == 1 and retry["guide"]["current"]["id"] != sid
    assert final["pages"] == original_pages, "跳过不能伪造研究记录"
    duplicate = studio.action(root, "guideSkip", {"id": doc["id"], "rev": retry["rev"], "step": sid})
    assert duplicate["guideReceipt"]["changed"] is False and disk(root, doc) == final
    print("R2 skip OK: injected write -> no skip/progress persisted, retry records exactly one skip")


def advance_race(root):
    doc = create(root, "R2 注入转换阶段")
    sid = doc["guide"]["current"]["id"]
    saved = studio.action(root, "guideSave",
                          {"id": doc["id"], "rev": doc["rev"], "step": sid, "text": "先记下我观察到的网络差异。"})
    for step in saved["guide"]["steps"]:
        if step["id"] != sid and step["status"] == "todo":
            saved = studio.action(root, "guideSkip",
                                  {"id": doc["id"], "rev": saved["rev"], "step": step["id"]})
    assert saved["guide"]["allHandled"] and saved["guide"]["next"]
    target = saved["guide"]["next"]["stage"]
    before = disk(root, saved)
    assert before["stage"] == "explore"
    original = guided.advance
    marker = "第二个写入者：转阶段时保留"

    def raced(data, dest, today=None):
        outcome = original(data, dest, today)
        other_window(root, saved, marker)
        assert dest == target and data["stage"] == target
        return outcome

    with patch.object(guided, "advance", raced):
        conflict(lambda: studio.action(root, "guideAdvance",
                                       {"id": saved["id"], "rev": saved["rev"], "target": target}))
    after = disk(root, saved)
    assert after["request"] == marker and after["stage"] == "explore", "冲突后却推进了阶段"
    assert after["guided"] == before["guided"]

    moved = studio.action(root, "guideAdvance",
                          {"id": saved["id"], "rev": revision(root, saved), "target": target})
    final = disk(root, saved)
    assert moved["rev"] == revision(root, saved)
    assert moved["stage"] == final["stage"] == target and final["request"] == marker
    assert final["pages"][doc["stage"]]["text"] == before["pages"][doc["stage"]]["text"]
    conflict(lambda: studio.action(root, "guideAdvance", {"id": saved["id"], "rev": saved["rev"], "target": target}))
    assert disk(root, saved) == final
    print("R2 advance OK: injected write -> no stage change or receipt, retry advances once and preserves the other change")


def storage_failure(root):
    doc = create(root, "R2 写入失败")
    sid = doc["guide"]["current"]["id"]
    original_write = lab.write
    path = Path(root) / doc["id"] / "journey.json"
    before = path.read_bytes()

    def fail(target, data):
        if Path(target) == path:
            raise OSError("synthetic disk full")
        return original_write(target, data)

    with patch.object(lab, "write", fail):
        try:
            studio.action(root, "guideSave", {"id": doc["id"], "rev": doc["rev"], "step": sid, "text": "不能丢失的输入"})
        except ValueError as exc:
            assert "未能确认保存结果" in str(exc) and "输入仍保留" in str(exc), exc
        else:
            raise AssertionError("写入失败却返回成功")
    assert path.read_bytes() == before
    assert "不能丢失的输入" not in lab.read(path).get("pages", {}).get(doc["stage"], {}).get("text", "")
    retry = studio.action(root, "guideSave", {"id": doc["id"], "rev": studio.revision(path), "step": sid, "text": "不能丢失的输入"})
    assert retry["guideReceipt"]["appended"] and retry["text"].count("不能丢失的输入") == 1
    print("R2 failure OK: disk error -> explicit failure, no disk/progress mutation, retry succeeds once")


if __name__ == "__main__":
    with temporary_library() as root:
        save_race(root)
        skip_race(root)
        advance_race(root)
        storage_failure(root)
    print("R2 consistency OK: injected guideSave/guideSkip/guideAdvance conflicts, retry, idempotence, storage failure")
