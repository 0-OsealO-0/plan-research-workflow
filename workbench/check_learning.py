"""Offline curriculum, rollover, and Tk navigation checks."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk

import desktop
import inspiration
import learning
import projects as lab
from check_journey import widgets, click


def check(root):
    day = date(2026,12,31)
    later = date(2027,1,1)
    topics = inspiration.TOPICS
    assert len({learning.plan(t.question)[0][0] for t in topics}) == 15
    for t in topics:
        nodes = learning.plan(t.question)
        assert nodes[2][4] == t.action and nodes[3][4] == t.metric
    assert learning.plan("我的课题")[0][0] == "可检验的问题"
    q = topics[0].question
    project = lab.save(root,dict(lab.DEFAULT,question=q))
    state = learning.open_plan(project,q,day)
    learning.save(project,state,0,"初稿",False,day)
    learning.save(project,state,0,"晚间记录",True,day)
    state = learning.open_plan(project,q,later)
    assert learning.current(state)==1 and state["tasks"][1]["due"]==str(later)
    learning.save(project,state,0,"补充",True,later)
    assert state["journal"][str(day)]["0"]["note"]=="晚间记录"
    assert state["journal"][str(later)]["0"]["note"]=="补充"
    win=tk.Tk()
    win.withdraw()
    ui=desktop.Desktop(win,root)
    ui.load(project)
    ui.roadmap()
    parent=win.grab_current()
    click(parent,"知识地图 / 每日任务")
    panel=win.grab_current()
    click(panel,"查看参考答案")
    notes=next(widgets(panel,tk.Text))
    notes.insert("end","只改一个条件")
    next(widgets(panel,tk.Checkbutton)).invoke()
    click(panel,"保存并继续未完成任务")
    click(panel,"保存并返回")
    assert win.grab_current()==parent
    state=learning.open_plan(project,q)
    assert learning.current(state)==2 and state["tasks"][1]["note"]=="只改一个条件"
    win.destroy()


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        check(Path(folder))
    print("learning OK · 15 topics, rollover, resume, UI")
