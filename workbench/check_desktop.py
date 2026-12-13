"""Run a disposable project and GUI smoke test. Does not contact DSH."""
import tempfile
import time
import tkinter as tk
from pathlib import Path
from unittest.mock import patch

import desktop
import projects as lab


def check(root):
    window = tk.Tk()
    window.withdraw()
    ui = desktop.Desktop(window, root)
    ui.example()
    ui.fields["title"].insert("end", " · 验收")
    ui.run()
    deadline = time.monotonic() + 120
    while ui.busy and time.monotonic() < deadline:
        window.update()
        time.sleep(.05)
    path = ui.chosen()
    assert path and lab.read(path)["state"] == "完成"
    assert " · 验收" in (path.parent / "study/workbench.html").read_text(encoding="utf-8")
    assert "0.100693" in lab.brief(path)["task"]
    ui.preview()
    window.update()
    panel = window.grab_current()
    assert panel is not None
    buttons = [w for w in panel.winfo_children() if isinstance(w, tk.Button)]
    assert buttons and buttons[0].winfo_ismapped()
    panel.destroy()
    old = path.read_bytes()
    with patch.object(lab, "command", side_effect=RuntimeError("synthetic failure")):
        try:
            lab.run_demo(ui.project)
        except RuntimeError:
            pass
    assert path.read_bytes() == old
    assert lab.read(lab.runs(ui.project)[0])["state"] == "失败"
    ui.new()
    ui.example()
    ui.save()
    assert len(ui.paths) == 2
    ui.load(path.parents[2])
    assert len(ui.items) == 2
    ui.custom()
    window.update()
    dialog = window.grab_current()

    def widgets(parent):
        for child in parent.winfo_children():
            yield child
            yield from widgets(child)

    controls = {w.cget("text"):w for w in widgets(dialog) if isinstance(w, tk.Button)}
    data = root / "data.csv"
    data.write_bytes(b"value,reference\n" + b"2,1\n"*15)
    with patch("tkinter.filedialog.askopenfilename", return_value=str(data)):
        controls["导入文件"].invoke()
    window.update()
    assert controls["运行并生成对比图"].winfo_ismapped()
    controls["运行并生成对比图"].invoke()
    deadline = time.monotonic() + 30
    while ui.busy and time.monotonic() < deadline:
        window.update()
        time.sleep(.05)
    assert not ui.busy and lab.read(ui.chosen())["template"] == "series"
    assert len(lab.read(ui.chosen())["metrics"]) == 3
    ui.preview()
    window.update()
    assert window.grab_current()
    window.grab_current().destroy()
    window.destroy()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        with patch.object(desktop.messagebox, "showerror", side_effect=AssertionError):
            check(Path(folder))
    print("desktop OK")
