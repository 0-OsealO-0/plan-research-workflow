"""Offline acceptance for the guided lab."""
import tkinter as tk
from tkinter import ttk
import tempfile
from pathlib import Path

import desktop
import guided
import projects
from check_journey import widgets, click


def check(root):
    assert guided.counts([1,2,3,4,5,6]) == (5,0,15,0)
    assert guided.counts([6,5,4,3,2,1]) == (15,15,15,3)
    assert "保本 9 件" in guided.calculate(guided.PRICE,10)[0]
    assert "0.16910" in guided.calculate(guided.SIGNAL,5)[0]
    win=tk.Tk()
    ui=desktop.Desktop(win,root)
    for i,key in enumerate(guided.LESSONS):
        ui.guided()
        win.update()
        lab=win.grab_current()
        assert lab.previous is None and lab.winfo_toplevel()==win
        case=next(widgets(lab,ttk.Combobox))
        case.current(i)
        case.event_generate("<<ComboboxSelected>>")
        win.update()
        param=list(widgets(lab,ttk.Combobox))[1]
        entry=next(w for w in widgets(lab,tk.Entry) if not isinstance(w,ttk.Combobox))
        entry.insert(0,"我的预测")
        click(lab,"运行本组")
        next(widgets(lab,tk.Text)).insert("end","观察样例")
        click(lab,"保存到学习笔记")
        assert win.grab_current()==lab
        param.current(1)
        click(lab,"运行本组")
        click(lab,"保存到学习笔记")
        assert win.grab_current() is None
        if i==0:
            assert ui.home.frame.winfo_ismapped()
        state=projects.read(ui.project/"learning.json")
        assert key in state["tasks"][0]["note"]
        assert state["tasks"][0]["note"].count("观察样例")==i+1
        ui.load(ui.project)
    win.destroy()


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder))
    print("guided OK")
