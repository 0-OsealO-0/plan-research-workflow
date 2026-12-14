"""Verify the first-run flow in a temporary workspace, without DSH."""
import tempfile
import time
import tkinter as tk
from pathlib import Path
from unittest.mock import patch

import desktop
import discussion
import projects as lab


def check(root):
    win = tk.Tk()
    win.withdraw()
    ui = desktop.Desktop(win, root)
    with patch.object(desktop.webbrowser, "open") as opened:
        ui.tour()
        stop = time.monotonic()+60
        while ui.busy and time.monotonic()<stop:
            win.update()
            time.sleep(.05)
        opened.assert_called_once()
    run = ui.chosen()
    import archive_project
    zip_path = archive_project.backup(ui.project, root/"tour.zip")
    ui.load(archive_project.restore(root, zip_path))
    restored = ui.chosen()
    assert lab.record(restored)["groups"] == lab.read(run)["groups"]
    assert (restored.parent/"study/workbench.html").read_bytes() == (run.parent/"study/workbench.html").read_bytes()
    assert len(lab.read(run)["metrics"]) == 5
    assert "已完成实验 1" in ui.step.get()
    fields = ui.fields_now()
    with patch.object(lab, "review") as review:
        reply = root / "reply.json"
        lab.write(reply, dict(answer="复核参考信号"))
        review.return_value = reply
        discussion.send(ui.project, fields, "问题", {})
    assert "复核参考信号" in discussion.task(ui.project, fields, "基础", "追问")["task"]
    assert not list(discussion.history(ui.project, dict(fields, question="不同")))
    win.destroy()
    return run.parent / "study/workbench.html"


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        print(check(Path(root)))
    print("tour OK")
