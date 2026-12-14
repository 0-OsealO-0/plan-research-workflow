"""研迹 desktop project manager."""
import json
import queue
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

import archive_project
from tkinter.scrolledtext import ScrolledText

import projects as lab
import welcome
from navigation import Page

NAV = "#eeefec"
BLUE = "#203c56"
INK = "#182d43"
BG = "#fafaf8"


def button(parent, label, action, color=BLUE):
    return tk.Button(parent, text=label, command=action, relief="flat", cursor="hand2",
                     bg=color, fg="white", activebackground="#365a77", activeforeground="white",
                     padx=14, pady=6, font=("Microsoft YaHei UI", 10))


def textview(parent, text):
    panel = Page(parent,"审查记录")
    view = ScrolledText(panel, wrap="word", padx=20, pady=18, font=("Microsoft YaHei UI", 11))
    view.pack(fill="both", expand=True)
    view.insert("1.0", text)
    view.configure(state="disabled")
    return panel


class Desktop:
    def __init__(self, win, root=lab.ROOT):
        self.win, self.root = win, root
        self.busy = False
        self.project = None
        self.events = queue.Queue()
        self.root.mkdir(parents=True, exist_ok=True)
        self.icon=tk.PhotoImage(file=str(Path(__file__).with_name("yanji.png")))
        win.iconphoto(True,self.icon)
        win.title("研迹  /  科研工作台  ·  1.0 RC2")
        # Keep fixed-pixel desktop layouts usable under high Windows scaling.
        scale = float(win.tk.call("tk", "scaling"))
        win.tk.call("tk", "scaling", min(scale, 1.36))
        width = max(830, min(1120, win.winfo_screenwidth()-40))
        height = max(650, min(790, win.winfo_screenheight()-100))
        win.geometry(f"{width}x{height}")
        win.minsize(830, 650)
        win.configure(bg=BG)
        win.option_add("*Font", "{Microsoft YaHei UI} 10")
        win.protocol("WM_DELETE_WINDOW", self.close)
        nav = tk.Frame(win, bg=NAV, width=202)
        nav.pack(side="left", fill="y")
        nav.pack_propagate(False)
        brand=tk.Canvas(nav,width=202,height=94,bg=NAV,highlightthickness=0)
        brand.pack()
        brand.create_image(43,46,image=self.icon)
        brand.create_text(80,35,text="研 迹",anchor="w",fill="#182d43",font=("Microsoft YaHei UI",16,"bold"))
        brand.create_text(81,60,text="Y A N J I",anchor="w",fill="#635f59",font=("Segoe UI",9))
        brand.create_line(18,90,184,90,fill="#d9d8d3")
        def nav_link(title,action):
            b=button(nav,title,action,NAV)
            b.configure(anchor="w",activebackground="#dbe2e6",activeforeground=INK,fg=INK)
            b.pack(fill="x",padx=14,pady=1)
            return b
        self.home_link=nav_link("研究首页",self.home_page)
        nav_link("科研导师与方案库",self.mentor)
        nav_link("引导实验",self.guided)
        nav_link("一键体验五组实验",self.tour)
        nav_link("使用指南与连接",self.guide)
        def utility(parent,title,fn):
            return tk.Button(parent,text=title,command=fn,relief="flat",cursor="hand2",
                             bg="#e3e5e1",fg=INK,pady=4,activebackground="#d5dcd9")
        storage = tk.Frame(nav, bg=NAV)
        storage.pack(side="bottom", padx=16, pady=(0, 16), fill="x")
        utility(storage, "备份", self.backup).pack(side="left", expand=True, fill="x")
        utility(storage, "恢复", self.restore).pack(side="right", expand=True, fill="x", padx=(6, 0))
        tk.Label(nav, text="本地项目", bg=NAV, fg="#666d73").pack(anchor="w", padx=20, pady=(18,0))
        self.list = tk.Listbox(nav, bg=NAV, fg=INK, selectbackground="#d6e0e8",selectforeground=INK,
                               highlightthickness=0, relief="flat", exportselection=False)
        utility(nav, "打开项目目录", self.folder).pack(side="bottom", fill="x", padx=18, pady=8)
        self.list.pack(fill="both", expand=True, padx=18, pady=8)
        self.list.bind("<<ListboxSelect>>", self.select)
        self.main = main = tk.Frame(win, bg=BG)
        main.pack(fill="both", expand=True, padx=25, pady=18)
        self.status = tk.StringVar()
        tk.Label(main, textvariable=self.status, bg=BG, fg=BLUE, anchor="w").pack(side="bottom", fill="x")
        head = tk.Frame(main, bg=BG)
        head.pack(fill="x")
        tk.Label(head, text="研究项目", bg=BG, fg=INK,
                 font=("Microsoft YaHei UI", 17, "bold")).pack(side="left")
        button(head, "研究路线 / 写作", self.roadmap, "#284a65").pack(side="right", padx=6)
        button(head, "保存项目", self.save).pack(side="right")
        button(head, "填入示例", self.example, "#455c70").pack(side="right", padx=10)
        self.fields = {}
        self.step = tk.StringVar(value="01    定义课题     /     02    设计方案     /     03    运行与复核")
        tk.Label(main, textvariable=self.step, anchor="w", bg="#edf1f3", fg="#203c56",
                 padx=12, pady=7).pack(fill="x", pady=(10, 0))
        for key, label in zip(lab.DEFAULT, ["项目标题", "研究问题", "可检验的假设"]):
            tk.Label(main, text=label, bg=BG, fg=INK).pack(anchor="w", pady=(7, 2))
            editor = tk.Text(main, height=1 if key == "title" else 2, wrap="word",
                             relief="flat", padx=10, pady=6, fg=INK, undo=True)
            editor.pack(fill="x")
            self.fields[key] = editor
        bar = tk.Frame(main, bg=BG)
        bar.pack(fill="x", pady=(15, 7))
        tk.Label(bar, text="实验历史", bg=BG, fg=INK,
                 font=("Microsoft YaHei UI", 13, "bold")).pack(side="left")
        button(bar, "＋ 自定义实验", self.custom).pack(side="right")
        button(bar, "降噪示例", self.run, "#455c70").pack(side="right", padx=8)
        tk.Label(main, text="导入 CSV / Excel，批量对比参数。双击已完成的记录查看实验图表。",
                 fg="#536482", bg=BG, anchor="w").pack(fill="x")
        actions = tk.Frame(main, bg=BG)
        actions.pack(side="bottom", fill="x", pady=10)
        for title, fn in [("查看工作台", self.open_run), ("实验记录", self.details),
                          ("DSH 审查", self.preview), ("查看审查历史", self.responses)]:
            button(actions, title, fn, BLUE if fn == self.preview else "#334768").pack(side="left", padx=(0, 7))
        style = ttk.Style(win)
        style.configure("Lab.Treeview", rowheight=32, background="white", foreground=INK,
                        fieldbackground="white", borderwidth=0)
        style.map("Lab.Treeview", background=[("selected", "#dbe6ff")],
                  foreground=[("selected", "#1b3c9a")])
        style.configure("Lab.Treeview.Heading", font=("Microsoft YaHei UI", 10, "bold"))
        self.table = ttk.Treeview(main, columns=("time", "state", "count", "review"),
                                  show="headings", style="Lab.Treeview", selectmode="browse", height=5)
        for key, title, width in zip(self.table["columns"], ["运行时间", "状态", "对比内容", "审查次数"],
                                     [190, 95, 95, 95]):
            self.table.heading(key, text=title)
            self.table.column(key, width=width, anchor="center")
        scrollbar = ttk.Scrollbar(main, command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y", pady=5)
        self.table.pack(fill="both", expand=True, pady=5)
        self.table.bind("<Double-1>", lambda _: self.open_run())
        self.home = welcome.Home(self)
        self.refresh()
        self.load(None)
        self.home.show()
        self.poll_id=self.win.after(150, self.poll)
        win.bind("<Destroy>",lambda e:win.after_cancel(self.poll_id) if e.widget is win else None,add="+")

    def fields_now(self):
        return {k: w.get("1.0", "end-1c") for k, w in self.fields.items()}

    def fill(self, values):
        for k, w in self.fields.items():
            w.delete("1.0", "end")
            w.insert("1.0", values.get(k, ""))

    def discard(self):
        return self.fields_now() == self.original or messagebox.askyesno("未保存", "放弃尚未保存的修改？")

    def close(self):
        page=getattr(self.win,"current_page",None)
        if page is not None:
            page.back()
            return
        if self.busy:
            self.status.set("后台任务运行中，请等待结束后退出。")
        elif self.discard():
            self.win.destroy()

    def guided(self):
        import learning
        import guided
        if self.busy:
            return
        from_home=bool(self.home.frame.winfo_manager())
        if self.project is None:
            project = lab.save(self.root,dict(title="引导实验 · 练习册",
                question="改变一个条件，观察结果有什么不同？",hypothesis="每次实验前单独记录预测"))
            self.refresh()
            self.load(project)
        elif not self.save():
            return
        project=self.project
        question=lab.read(project/"project.json")["question"]
        state=learning.open_plan(project,question)
        index=learning.current(state)
        def append(content):
            item=state["tasks"][index]
            learning.save(project,state,index,item["note"]+content,item["done"])
        if from_home:
            self.home.show()
        guided.show(self,self.win,state["question"],append)

    def tour(self):
        if self.busy or not self.discard():
            return
        import series
        project = lab.save(self.root, dict(title="滑动平均与波形失真 · 体验",
                           question="窗口越长，波形越接近参考信号吗？",
                           hypothesis="在这段合成信号上，5 点窗的重建误差最低。"))
        self.refresh()
        self.load(project)
        data = lab.HERE / "signal.csv"
        self.submit("体验实验", lambda: series.run(project, data, series.digest(data.read_bytes()),
                    "observed", "clean", "V", "1,3,5,7,11", tour=True))

    def tour_summary(self,path):
        record=lab.read(path)
        rows=[(g["window"],m["RMSE"]["value"]) for g,m in zip(record["groups"],record["metrics"])]
        page=Page(self.win,"五组实验    /    结果")
        title=min(rows,key=lambda x:x[1])[0]
        welcome.label(page,f"这次实验里，{title} 点窗的误差最小",17,True)
        welcome.label(page,"比较同一段合成信号。条形越短，处理后的波形越接近参考信号。",fg=welcome.SUB)
        chart=tk.Canvas(page,bg="white",height=286,highlightthickness=0)
        chart.pack(fill="x",pady=18)
        def draw(event):
            chart.delete("all")
            peak=max(v for _,v in rows) or 1
            for i,(window,value) in enumerate(rows):
                y=35+i*53
                color=BLUE if window==title else "#a6b6c7"
                chart.create_text(28,y,text=f"{window} 点",anchor="w",fill=INK)
                end=105+value/peak*(event.width-256)
                chart.create_rectangle(105,y-9,end,y+9,fill=color,outline="")
                chart.create_text(end+14,y,text=f"{value:.5f} V",anchor="w",fill=INK)
        chart.bind("<Configure>",draw)
        welcome.label(page,"均方根误差（RMSE）只描述这组数据。换一段信号，最合适的窗宽也可能变化。",fg=welcome.SUB)
        button(page,"在浏览器打开完整图表 ↗",lambda:webbrowser.open(
            (path.parent/"study/workbench.html").resolve().as_uri())).pack(anchor="w",pady=14)

    def progress(self):
        if self.busy:
            return
        n = sum(lab.record(p)["state"] == "完成" for p in self.items)
        plans = len(list((self.project / "plans").glob("*/plan.json"))) if self.project else 0
        reviews = sum(len(list(p.parent.glob("reviews/*/response.json"))) for p in self.items)
        hint = ("一键体验，或先填写研究问题" if not self.project else
                "制定方案或导入数据" if not n else "对比结果与假设" if not reviews else "核对审查建议")
        self.step.set(f"方案 {plans}　 /　 已完成实验 {n}　 /　 审查 {reviews}　　 下一步　{hint}")

    def guide(self):
        import dsh_local
        panel = textview(self.win, "首次试用  /  约 15 分钟\n\n"
                 "1   选「一键体验」，用合成数据比较五种窗宽。无需注册或联网。\n\n"
                 "2   选择「在浏览器打开完整图表」，在右侧切换 RMSE 和输出标准差。分别记下最小值和对应窗宽。"
                 "两项排序相同吗？你会依据哪个指标评价波形重建？\n\n"
                 "3   在「证据路径」检查数据来源，进入「参数与导出」下载 PNG 并打开。\n\n"
                 "4   关闭报告，在实验历史里双击刚才的记录，核对原参数。\n\n"
                 "备份与恢复  /  备份含原始表格、实验脚本和模型问答，请妥善保管。"
                 "恢复只创建副本，不会覆盖已有项目。\n\n"
                 "可选 AI  /  " + dsh_local.status() +
                 "。如需导师，请安装 Windows 版 DeepSeek Harness 和 Node.js，在 DSH 中确认模型可用。"
                 "发送前请核对预览。")

        panel.caption.configure(text="试用指南与连接检查")

    def backup(self):
        if self.busy or not self.project:
            self.status.set("请先保存项目并等待后台任务完成。")
            return
        if self.fields_now() != self.original and not self.save():
            return
        project = self.project
        dest = filedialog.asksaveasfilename(title="备份包含原始数据及问答，请使用新文件名",
                                             defaultextension=".zip", initialfile="ResearchLab-"+lab.stamp()+".zip")
        if dest:
            self.submit("备份", lambda: archive_project.backup(project, Path(dest)))

    def restore(self):
        if self.busy or not self.discard():
            return
        path = filedialog.askopenfilename(filetypes=[("研迹备份", "*.zip")])
        if path and messagebox.askyesno("创建独立副本", "仅恢复自己信任的备份。报告可能包含可执行内容。继续？", default="no"):
            self.submit("恢复", lambda: archive_project.restore(self.root, Path(path)))

    def example(self):
        if self.home.frame.winfo_manager():
            self.load(None)
        if not any(self.fields_now().values()) or messagebox.askyesno("填入示例", "替换编辑框中的文字？保存后才会更新项目。"):
            self.fill(lab.DEFAULT)

    def roadmap(self):
        if self.save():
            return welcome.workspace(self)

    def home_page(self):
        if self.discard():
            self.load(None)
            self.refresh()
            self.home.show()

    def new(self):
        if self.discard():
            self.load(None)

    def select(self, _):
        sel = self.list.curselection()
        if sel and self.paths[sel[0]] != self.project:
            if self.discard():
                path = self.paths[sel[0]]
                self.home.resume(path) if self.home.frame.winfo_manager() else self.load(path)
            else:
                self.highlight()

    def highlight(self):
        self.list.selection_clear(0, "end")
        if self.project in self.paths:
            i = self.paths.index(self.project)
            self.list.selection_set(i)
            self.list.see(i)

    def refresh(self):
        self.list.delete(0, "end")
        self.paths = []
        def recent(file):
            try:
                route = file.parent / "journey.json"
                return max(file.stat().st_mtime, route.stat().st_mtime if route.exists() else 0)
            except OSError:
                return 0
        for file in sorted(self.root.glob("*/project.json"), key=recent, reverse=True):
            try:
                meta = lab.read(file)
                if not all(isinstance(meta[k], str) for k in lab.DEFAULT):
                    continue
                prefix = "副本 · " if (file.parent / ".restored").exists() else ""
                self.list.insert("end", prefix + meta["title"])
                self.paths.append(file.parent)
            except (OSError, ValueError, KeyError, TypeError):
                continue
        self.highlight()

    def load(self, path):
        self.home_link.configure(bg=NAV)
        self.home.frame.pack_forget()
        self.main.pack(fill="both", expand=True, padx=25, pady=18)
        self.project = path
        self.highlight()
        self.fill(lab.read(path / "project.json") if path else {})
        self.original = self.fields_now()
        self.history()
        if not self.busy:
            self.status.set("已加载本地项目" if path else "填写研究问题，或点「填入示例」快速体验。")

    def save(self):
        try:
            self.project = lab.save(self.root, self.fields_now(), self.project)
        except (ValueError, OSError) as exc:
            messagebox.showerror("保存失败", str(exc))
            return False
        if any(x != x.strip() for x in self.fields_now().values()):
            self.fill(lab.read(self.project / "project.json"))
        self.original = self.fields_now()
        self.refresh()
        self.progress()
        self.status.set("项目已保存，历史实验保持原有版本。")
        return True

    def history(self):
        self.table.delete(*self.table.get_children())
        self.items = lab.runs(self.project) if self.project else []
        for i, path in enumerate(self.items):
            r = lab.record(path)
            n = len(list(path.parent.glob("reviews/*/response.json")))
            date, time = (path.parent.name+"-").split("-")[:2]
            self.table.insert("", "end", iid=str(i), values=(
                f"{date[:4]}-{date[4:6]}-{date[6:]}  {time[:2]}:{time[2:4]}:{time[4:6]}",
                r["state"], self.summary(r), n))
        if self.items:
            self.table.selection_set("0")
        self.progress()

    @staticmethod
    def summary(r):
        if r.get("template") == "series":
            return f'{len(r.get("groups", []))} 组参数'
        return "降噪示例"

    def mentor(self):
        if self.home.frame.winfo_manager():
            self.home.suggest()
            return
        if self.save():
            import mentor_dialog
            return mentor_dialog.show(self, button)

    def custom(self):
        if self.home.frame.winfo_manager():
            self.home.start("experiment")
            return
        if not self.busy and self.save():
            import series_dialog
            series_dialog.show(self, button)

    def chosen(self):
        sel = self.table.selection()
        if sel:
            return self.items[int(sel[0])]
        self.status.set("请先运行实验，或选择一条记录。")

    def folder(self):
        webbrowser.open((self.project or self.root).resolve().as_uri())

    def open_run(self):
        path = self.chosen()
        if path and lab.record(path)["state"] == "完成":
            webbrowser.open((path.parent / "study/workbench.html").resolve().as_uri())
        elif path:
            self.details()

    def details(self):
        path = self.chosen()
        if path:
            textview(self.win, json.dumps(lab.record(path), ensure_ascii=False, indent=2))

    def submit(self, name, fn):
        if self.busy:
            self.status.set("已有任务在运行，请稍候。")
            return
        self.busy = True
        self.step.set("●    " + name + "进行中    /    完成后自动更新记录")
        self.status.set(name + "中…")
        def worker():
            try:
                self.events.put((name, fn(), None))
            except Exception as exc:
                self.events.put((name, None, str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def run(self):
        if not self.busy and self.save():
            project = self.project
            self.submit("降噪实验", lambda: lab.run_demo(project))

    def poll(self):
        if not self.events.empty():
            name, result, error = self.events.get()
            self.busy = False
            prior = self.table.selection()
            selected = self.items[int(prior[0])] if prior else None
            self.history()
            focus = result if result in self.items else selected
            if focus in self.items:
                item = str(self.items.index(focus))
                self.table.selection_set(item)
                self.table.see(item)
            self.progress()
            self.status.set(name + ("失败" if error else "完成"))
            if error:
                messagebox.showerror(name, error)
            elif name == "备份":
                messagebox.showinfo("已校验备份", str(result))
            elif name == "恢复":
                self.refresh()
                if self.fields_now() == self.original:
                    self.load(result)
                self.status.set("已恢复为独立副本，原项目保留。")
            elif name == "导师问答":
                import discussion
                discussion.show(self, button, *result)
            elif name == "体验实验":
                if getattr(self.win,"current_page",None) is None and self.project==result.parent.parent.parent:
                    self.tour_summary(result)
                else:
                    self.status.set("体验完成。请在项目的实验历史中查看结果。")
            elif name == "科研导师":
                import mentor_dialog
                mentor_dialog.show(self, button, result)
            elif name == "DSH 审查":
                self.show_reviews([result])
        self.poll_id=self.win.after(150, self.poll)

    def preview(self):
        path = self.chosen()
        if not path or self.busy:
            return
        if lab.record(path)["state"] != "完成":
            self.details()
            return
        spec = lab.brief(path)
        panel = textview(self.win, "将提交运行时的问题、假设、参数与汇总结果。请检查是否含敏感数据。"
                        "DSH 可能使用远程模型。以下为任务全文。\n\n" +
                        json.dumps(spec, ensure_ascii=False, indent=2))
        panel.caption.configure(text="发送前预览")
        panel.grab_set()
        def send():
            panel.destroy()
            self.submit("DSH 审查", lambda: lab.review(path, spec))
        button(panel, "确认发送至 DSH", send).pack(side="bottom", pady=8, before=panel.winfo_children()[1])

    def responses(self):
        path = self.chosen()
        if path:
            self.show_reviews(sorted(path.parent.glob("reviews/*/response.json"), reverse=True))

    def show_reviews(self, paths):
        lines = ["DSH 建议未经核实，请对照实验数据复核。"]
        for file in paths:
            r = lab.read(file)
            m = r["metrics"]
            lines.extend(["本地复算 · " + lab.crosscheck(file.parents[2] / "run.json"),
                          f"{file.parent.name} · {m['seconds']} 秒 · 输入 {m['input_chars']} / 输出 {m['output_chars']} 字符",
                          r["answer"]])
        textview(self.win, "\n\n".join(lines) if paths else "该实验暂无审查记录。")


if __name__ == "__main__":
    win = tk.Tk()
    Desktop(win)
    win.mainloop()
