"""V0.7 local welcome, writing and exchange acceptance. No network or DSH required."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import tkinter as tk
from tkinter import ttk

import desktop
import journey as j
import projects as lab

CASES = {
    "我一点想法都没有，连要做什么题目都不知道":"explore",
    "我不想跟着师兄的题目做，可自己又完全没方向":"explore",
    "课程报告下周就要交，可我还不知道写什么，老师说题目随便选":"write",
    "我有个大概的想法，但不确定值不值得做下去":"idea",
    "我不想现在就动笔，先帮我找几篇近两年的文献看看别人怎么做的":"read",
    "方向是定了，但文献一点没读，先把这块的综述帮我理一遍":"read",
    "文献看得差不多了，我想先把实验跑起来，数据还没出来":"experiment",
    "实验数据出来了，帮我看看该怎么分析、怎么画图":"experiment",
    "我已经有一版初稿了，帮我改改，主要是逻辑和表达":"write",
    "文献读完了，实验也做完了，现在得把这些写成论文正文":"write",
    "实验做完了，下周组会要汇报成果，帮我想想怎么讲":"outcome",
    "明天答辩，帮我把PPT和讲稿捋一遍，怕被老师问住":"outcome",
    "我想写毕业论文，没有实验数据":"write",
    "先不做实验，帮我读论文":"read",
    "不想写论文，只想做个项目":"experiment",
    "已有论文，帮我准备答辩":"outcome",
    "没想法":"explore",
    "我已经有了一些成果":"outcome",
    "我没有方向":"explore",
}


def widgets(parent, kind):
    for child in parent.winfo_children():
        if isinstance(child, kind):
            yield child
        yield from widgets(child, kind)


def click(win, name):
    button = next(b for b in widgets(win, tk.Button) if b.cget("text") == name)
    button.invoke()
    win.update()


def check(root):
    from inspiration import rank
    import welcome
    import planner
    from datetime import date, timedelta
    start=date(2026,12,28)
    for raw,offset in [("明晚",1),("只有两周时间",14),("两周后",14),("下周五前",11),("下周",13),
                       ("2027-01-01",4),("周三",2),("今晚",0),("12月26日",-2)]:
        assert planner.deadline(j.intake(raw)["due"],start)==start+timedelta(days=offset), raw
    assert planner.deadline("2月30日",start) is None
    legacy=dict(stage="write",kind="课程报告",brief={"due":"明天","material":"论文初稿"})
    steps,dates,done=planner.plan(legacy,start)
    assert not any(dates) and "草稿" in steps[0][0]
    legacy["schedule"]=planner.create({"due":"两周后"},start)
    for code in j.STAGES:
        legacy["stage"]=code
        steps,dates,done=planner.plan(legacy,start+timedelta(days=4))
        assert len(steps)==4 and dates==sorted(dates)
        assert dates[0]==start and dates[-1]<start+timedelta(days=14)
        marks,_=planner.milestones(legacy,start)
        assert marks[-1][1]==start+timedelta(days=14)
        assert dates[-1]==marks[0 if code in planner.EARLY else -2][1]

    for sentence, stage, due in json.loads(Path(__file__).with_name("intake_cases.json").read_text("utf8")):
        assert (j.suggest(sentence),j.intake(sentence)["due"]) == (stage,due), sentence
    for stage,(example,_) in welcome.PROMPTS.items():
        assert j.suggest(example)==stage, example
    assert j.intake("我有实验数据")["material"]=="实验数据"
    assert j.intake("我没有实验数据")["material"]==""
    assert j.intake("我想研究大学生学习效率")["major"]==""

    for word, field in [("算法","计算机"), ("排版","设计"), ("记忆","心理")]:
        assert rank({},word)[0][1].field == field
    assert rank({"major":"ee"})[0][1].field == "电子信息"
    assert rank({"major":"ee"},"记忆")[0][1].field == "心理"
    assert not rank({}, "", "文学", "电脑", 1)
    assert all(t.hours <= 1 and t.equipment == "纸笔" for _,t,_ in rank({},device="纸笔",hours=1))
    for text, expected in CASES.items():
        assert j.suggest(text) == expected, (text, j.suggest(text))
    raw = dict(profile=dict(major="ee", school="东南大学", interest="音乐", grade="大一",
                            hours="4-6", private="private"), dir="comm", notes=["private"])
    assert "private" not in str(j.profile(raw))
    assert j.profile(dict(schema=j.SCHEMA, type="profile", payload={"grade":"大一"})) == {"grade":"大一"}
    try:
        j.profile(dict(schema="future",type="profile",payload=dict(major="cs")))
    except ValueError:
        pass
    else:
        raise AssertionError("invalid version")
    win = tk.Tk()
    win.withdraw()
    ui = desktop.Desktop(win, root)
    win.update()
    assert ui.home.frame.winfo_manager() and not ui.paths
    source = root/"先见-我的记录.json"
    lab.write(source,raw)
    with patch("welcome.filedialog.askopenfilename",return_value=str(source)):
        ui.home.import_profile()
        click(win.grab_current(), "使用所选字段")
    assert ui.home.profile == dict(major="ee", grade="大一", hours="4-6",direction="comm")
    ui.home.materials=["a.txt","b.txt"]
    ui.home.summary()
    click(ui.home.frame,"核对关联")
    page=win.grab_current()
    next(widgets(page,tk.Listbox)).selection_set("end")
    click(page,"确认移除所选关联")
    assert ui.home.materials==["a.txt"] and ui.home.profile["grade"]=="大一"
    ui.home.input.insert("1.0","字"*2001)
    ui.home.suggest()
    assert win.grab_current() is None and len(ui.home.text())==2001
    ui.home.input.delete("1.0","end")
    ui.home.example("先想想")
    ui.home.suggest()
    click(win.grab_current(),"‹  返回")
    assert ui.home.text()=="先想想" and not ui.paths
    win.deiconify()
    win.geometry("830x650")
    win.update()
    for key,(sentence,_) in welcome.PROMPTS.items():
        ui.home.input.delete("1.0","end")
        ui.home.example(sentence)
        win.update()
        assert j.STAGES[key][0] in ui.home.next["text"]
    ui.home.input.delete("1.0","end")
    click(ui.home.frame,"写课程论文    ＋")
    win.update()
    assert "三千字" in ui.home.facts["text"]

    ui.home.suggest()
    dialog=win.grab_current()
    win.update()
    major,due,length,material,title_input=[e for e in widgets(dialog,ttk.Entry) if type(e) is ttk.Entry]
    assert (major.get(),due.get(),length.get())==("电子信息","两周后","三千字")
    due.delete(0,"end")
    due.insert(0,"周五")
    title_input.insert(0,"课堂作业")
    next(widgets(dialog,tk.Text)).insert("end","，我有笔记")
    win.update()
    assert due.get()=="周五" and material.get()=="笔记"
    click(win.grab_current(),"确认并打开工作区")
    panel=win.grab_current()
    project=ui.project
    assert panel.winfo_toplevel()==win and not any(isinstance(x,tk.Toplevel) for x in win.winfo_children())
    assert lab.read(project/"project.json")["title"]=="课堂作业"
    assert j.route(project)["brief"]["due"]=="周五"
    assert j.route(project)["kind"]=="课程报告"
    assert j.route(project)["stage"]=="write"
    first=next(widgets(panel,tk.Checkbutton))
    first.invoke()
    assert j.route(project)["schedule"]["progress"]["课程报告"]==[True,False,False,False]
    click(panel,"调整期限")
    popup=win.grab_current()
    due=next(widgets(popup,ttk.Entry))
    due.delete(0,"end")
    due.insert(0,"2027-02-30")
    click(popup,"保存期限")
    assert popup.winfo_exists()
    due.delete(0,"end")
    due.insert(0,"2027-03-01")
    click(popup,"保存期限")
    assert j.route(project)["schedule"]["end"]=="2027-03-01"
    editor=next(widgets(panel,tk.Text))
    editor.insert("end","第一份文本")
    stage,kind=list(widgets(panel,ttk.Combobox))
    def choose(combo,i):
        combo.current(i)
        combo.event_generate("<<ComboboxSelected>>")
        win.update()
    choose(kind,1)
    assert not first.getboolean(first.getvar(first["variable"]))
    assert "附录" in editor.get("1.0","end")
    editor.insert("end","第二份文本")
    for i in range(6):
        choose(stage,i)
    choose(stage,4)
    assert "第二份文本" in editor.get("1.0","end")
    choose(kind,0)
    assert first.getboolean(first.getvar(first["variable"]))
    assert "第一份文本" in editor.get("1.0","end")
    with patch("welcome.filedialog.asksaveasfilename",return_value=str(root/"稿件.md")):
        click(panel,"导出 Markdown")
    assert "第一份文本" in (root/"稿件.md").read_text(encoding="utf8")
    click(panel,"导出给先见")
    export=win.grab_current()
    list(widgets(export,tk.Text))[1].insert("end","公开摘要")
    with patch("welcome.messagebox.askyesno",return_value=True), patch(
            "welcome.filedialog.asksaveasfilename",return_value=str(root/"out.json")):
        click(export,"预览 JSON")
    packet=lab.read(root/"out.json")
    assert set(packet["payload"])=={"title","summary","stage"}
    assert "第一份文本" not in str(packet) and "private" not in str(packet)
    export.destroy()
    click(panel,"保存并返回项目")
    assert j.page(j.route(project))["text"].endswith("第一份文本")
    ui.home_page()
    win.update()
    assert any("下一步" in w["text"] for w in widgets(ui.home.recent,tk.Label))
    click(ui.home.recent,"继续上次项目")
    assert "第一份文本" in next(widgets(win.grab_current(),tk.Text)).get("1.0","end")
    click(win.grab_current(),"保存并返回项目")
    ui.home_page()
    ui.home.suggest()
    picker=win.grab_current()
    win.update()
    listing=next(widgets(picker,tk.Listbox))
    assert listing.size() >= 12 and listing.winfo_ismapped()
    options=next(b.master for b in widgets(picker,tk.Button) if b["text"]=="重新推荐")
    interest=next(w for w in widgets(options,ttk.Entry) if type(w) is ttk.Entry)
    interest.insert(0,"记忆")
    click(picker,"重新推荐")
    assert "记忆" in listing.get(0)
    click(picker,"确认并打开工作区")
    assert "正确回忆" in j.page(j.route(ui.project))["text"]
    assert j.route(ui.project)["stage"]=="explore"
    assert len(ui.paths)==2
    win.destroy()


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        check(Path(folder))
    print("journey OK",len(CASES))
