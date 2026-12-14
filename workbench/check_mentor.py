"""Offline UI regression for plan validation and import."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from unittest.mock import patch

import desktop
import mentor
import projects as lab
import series


def controls(parent):
    for w in parent.winfo_children():
        yield w
        yield from controls(w)


def check(root):
    sample = dict(concept="采样", control="固定输入", metric="RMSE", limit="仅限仿真",
                  steps=["设计","测量","复核"], windows=[1,3,5])
    for invalid in [[2,3], [1,1], [True,3], [1,3001], [1,"5"], "eval()"]:
        try:
            mentor.validate(dict(sample, windows=invalid))
        except ValueError:
            continue
        raise AssertionError(invalid)
    project = lab.save(root, lab.DEFAULT)
    folder = project / "plans" / lab.stamp()
    folder.mkdir(parents=True)
    lab.write(folder / "context.json", dict(fields=lab.DEFAULT, level=mentor.LEVELS[0]))
    lab.write(folder / "plan.json", sample)
    win = tk.Tk()
    win.withdraw()
    ui = desktop.Desktop(win, root)
    ui.load(project)
    window = ui.mentor()
    win.update()
    def apply_button(w):
        return next(b for b in controls(w) if isinstance(b, tk.Button) and "填入窗宽" in b.cget("text"))
    with patch.object(desktop.messagebox, "askyesno", return_value=True):
        apply_button(window).invoke()
    win.update()
    panel = win.grab_current()
    assert any(w.get("1.0", "end-1c") == "1, 3, 5" for w in controls(panel) if isinstance(w, tk.Text))
    assert not lab.runs(project)
    panel.destroy()
    ui.fields["question"].insert("end", "修改")
    window = ui.mentor()
    win.update()
    assert apply_button(window).cget("state") == "disabled"
    win.destroy()
    lab.save(root, lab.DEFAULT, project)
    path = Path(__file__).with_name("signal.csv")
    run = series.run(project, path, series.digest(path.read_bytes()), "observed",
                     "clean", "V", "1,3,5", plan=folder.name)
    assert lab.read(run)["mentor_plan"] == folder.name
    assert "固定输入" in (run.parent / "study/workbench.html").read_text(encoding="utf8")


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        check(Path(temp))
    print("mentor OK")
