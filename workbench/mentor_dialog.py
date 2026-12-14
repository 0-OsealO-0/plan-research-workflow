"""Project mentor: preview, generate, review, and hand off numeric parameters."""
import json
import tkinter as tk
from navigation import Page
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText

import mentor
import projects as lab
import series_dialog


def show(ui, button, selected=None):
    project = selected.parents[2] if selected else ui.project
    fields = lab.read(project / "project.json")
    win = Page(ui.win,"研迹   /   科研导师")
    win.configure(bg="#f6f5f2")
    header = tk.Frame(win, bg="#23252c", padx=20, pady=14)
    header.pack(fill="x")
    tk.Label(header, text="科研导师   /   " + fields["title"], fg="white", bg="#23252c",
             font=("Microsoft YaHei UI", 14, "bold")).pack(anchor="w")
    tk.Label(header, text="学习路线    →    实验设计    →    人工复核    →    参数实验",
             fg="#ede1d3", bg="#23252c").pack(anchor="w")
    controls = tk.Frame(win, bg="#f6f5f2")
    controls.pack(fill="x", padx=18, pady=12)
    level = ttk.Combobox(controls, state="readonly", values=mentor.LEVELS, width=23)
    level.current(0)
    level.pack(side="left")
    history = sorted((project / "plans").glob("*/plan.json"), reverse=True)
    choices = ttk.Combobox(controls, state="readonly", width=29,
                           values=["本地起步指南"] + [p.parent.name for p in history])
    choices.pack(side="left", padx=10)
    bottom = tk.Frame(win, bg="#f6f5f2")
    bottom.pack(side="bottom", fill="x", padx=18, pady=13)
    note = tk.StringVar()
    tk.Label(bottom, textvariable=note, bg="#f6f5f2", fg="#395372", wraplength=360,
             justify="left").pack(side="left")
    body = ScrolledText(win, relief="flat", wrap="word", padx=22, pady=15, spacing3=6,
                        fg="#182942", font=("Microsoft YaHei UI", 11))
    body.pack(fill="both", expand=True, padx=18)
    body.tag_configure("heading", foreground="#325ae0", font=("Microsoft YaHei UI", 12, "bold"))
    active = {}

    def apply():
        path = active["path"]
        if ui.busy or ui.project != project or ui.fields_now() != fields:
            messagebox.showwarning("无法导入", "请先返回对应项目、保存并等待当前任务结束。", parent=win)
            return
        windows = active["windows"]
        if not messagebox.askyesno("复核参数", f"确认数据为等间隔采样，且以下窗宽适合当前假设？\n{windows}\n"
                                  "仅填入表单，请另行选择数据并确认运行。", parent=win, default="no"):
            return
        win.destroy()
        series_dialog.show(ui, button, windows=windows, plan=path.parent.name)

    def ask():
        import discussion
        plan = mentor.validate(lab.read(active["path"])) if active else None
        selected_level = level.get()
        win.destroy()
        discussion.show(ui, button, project, fields, selected_level, plan)

    button(bottom, "向导师提问", ask, "#89482f").pack(side="right", padx=5)
    use = button(bottom, "审阅并填入窗宽", apply)
    use.pack(side="right")

    def render(event=None):
        use.configure(state="disabled")
        active.clear()
        i = choices.current()
        body.configure(state="normal")
        body.delete("1.0", "end")
        if i == 0:
            intro = ["先定义自变量与因变量，用一句话解释怎样的结果会推翻假设。",
                     "先写出主指标和误差来源，区分独立重复与同一序列中的相邻样本。",
                     "先规定效应量、对照、混杂因素与敏感性分析，再确定停止规则。"]
            sections = [("研究问题", fields["question"]), ("待检验假设", fields["hypothesis"]),
                        ("开始之前", intro[level.current()]),
                        ("最小实验", "选一个基线和一个处理组。保持输入和测量方法一致，记录单位、样本来源与随机种子。"),
                        ("复核", "先写下判断标准，再看结果。分开记录观察到的差异、可能的原因与尚不能得出的结论。")]
            note.set("本地指南无需联网。选择基础后可预览发送给 DSH 的任务。")
        else:
            path = history[i-1]
            context = lab.read(path.parent / "context.json")
            plan = mentor.validate(lab.read(path))
            parts = mentor.describe(plan).split("\n\n")
            sections = [("生成时的问题 · " + context["level"], context["fields"]["question"]),
                        ("生成时的假设", context["fields"]["hypothesis"])]
            sections.extend((p.partition("\n")[0], p.partition("\n")[2]) for p in parts)
            if context["fields"] != fields:
                note.set("项目内容已改变。请重新生成或切回对应版本。")
            else:
                note.set("DSH 建议未经验证。修改采样率会改变研究条件，请复核对照和单位。")
                if plan["windows"]:
                    active.update(path=path, windows=plan["windows"])
                    use.configure(state="normal")
        for heading, text in sections:
            body.insert("end", heading + "\n", "heading")
            body.insert("end", text + "\n\n")
        body.configure(state="disabled")
        body.yview_moveto(0)

    def preview():
        selected_level = level.get()
        if ui.busy:
            messagebox.showinfo("请稍候", "当前任务完成后可继续。", parent=win)
            return
        text = json.dumps(mentor.task(fields, selected_level), ensure_ascii=False, indent=2)
        if messagebox.askyesno("生成学习与实验方案", "DSH 可能使用远程服务。是否提交下列内容？\n\n" + text,
                               parent=win, default="no"):
            win.destroy()
            ui.submit("科研导师", lambda: mentor.create(project, fields, selected_level))

    button(controls, "预览 DSH 任务", preview).pack(side="right")
    choices.current(history.index(selected)+1 if selected else (1 if history else 0))
    choices.bind("<<ComboboxSelected>>", render)
    level.bind("<<ComboboxSelected>>", lambda _: (choices.current(0), render()))
    render()
    win.grab_set()
    return win
