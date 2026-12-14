"""Start with a student's intent. All page and bridge actions are local."""
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import journey as j
import inspiration
import projects as lab

BG, INK, SUB, BLUE = "#f2f5fa", "#152a46", "#516783", "#345ade"


def btn(parent, label, fn, color=BLUE):
    return tk.Button(parent, text=label, command=fn, font=("Microsoft YaHei UI", 10),
                     bg=color, fg="white", relief="flat", padx=12, pady=6, cursor="hand2")


def label(parent, value, size=10, bold=False, fg=INK):
    w = tk.Label(parent, text=value, bg=parent["bg"], fg=fg, anchor="w",
                 font=("Microsoft YaHei UI", size, "bold" if bold else "normal"))
    w.pack(fill="x")
    return w


def modal(ui, title, size="730x620"):
    w = tk.Toplevel(ui.win)
    w.title("研迹   /   "+title)
    w.geometry(size)
    w.configure(bg=BG, padx=20, pady=16)
    w.grab_set()
    return w


def save_as(parent, filename, content, ext):
    path = filedialog.asksaveasfilename(parent=parent, initialfile=filename+ext, defaultextension=ext)
    if path:
        try:
            with Path(path).open("x", encoding="utf8") as stream:
                stream.write(content)
        except FileExistsError:
            messagebox.showerror("文件已存在", "请选择新文件名，已有文件未改动。", parent=parent)
        except OSError as exc:
            messagebox.showerror("导出失败", str(exc), parent=parent)


class Home:
    def __init__(self, ui):
        self.ui = ui
        self.profile = {}
        self.materials = []
        f = self.frame = tk.Frame(ui.win, bg=BG, padx=26, pady=15)
        top = tk.Frame(f, bg=BG)
        top.pack(fill="x")
        btn(top, "灵感广场", lambda:self.start("explore"), "#087769").pack(side="right",padx=7)
        btn(top, "从先见导入", self.import_profile, "#29456c").pack(side="right")
        label(top, "研迹   /   研究起点", 11, True, BLUE)
        label(f, "你现在想做什么？", 21, True)
        label(f, "说说你手上的任务，或直接选一个入口。没有题目也可以开始。", fg=SUB)
        self.input = tk.Text(f, height=2, padx=12, pady=9, relief="flat", wrap="word", font=("Microsoft YaHei UI",11))
        self.input.pack(fill="x", pady=(12, 5))
        ghost = tk.Label(self.input, text="例如：下周要交一份课程报告，我还没选题……",
                         fg="#667896", bg="white", font=("Microsoft YaHei UI", 10))
        def prompt(event=None):
            ghost.place_forget()
            if not self.text() and self.input.focus_get() != self.input:
                ghost.place(x=9, y=8)
        ghost.bind("<Button-1>", lambda _: self.input.focus_set())
        self.input.bind("<FocusIn>", prompt)
        self.input.bind("<FocusOut>", prompt)
        self.prompt = prompt
        row = tk.Frame(f, bg=BG)
        row.pack(fill="x")
        btn(row, "建议下一步  →", self.suggest).pack(side="right")
        btn(row, "关联材料", self.attach, "#415B78").pack(side="left")
        btn(row, "清除关联", self.reset_materials, "#526984").pack(side="left", padx=4)
        self.info = label(row, "   可粘贴链接 · 本机保存", 9, fg=SUB)
        grid = tk.Frame(f, bg=BG)
        grid.pack(fill="both", expand=True, pady=12)
        grid.columnconfigure((0,1),weight=1,uniform="columns")
        grid.rowconfigure((0,1,2),weight=1,uniform="rows")
        for i, (code,(title,hint,_)) in enumerate(j.STAGES.items()):
            card = tk.Frame(grid,bg="white",highlightthickness=1,highlightbackground="#dce4f2",
                            cursor="hand2",takefocus=True,padx=12,pady=5)
            card.grid(row=i//2,column=i%2,sticky="nsew",padx=5,pady=5)
            tint = [BLUE,"#007768","#8153ae","#106b96","#985021","#1a5d59"][i]
            group = tk.Frame(card,bg="white")
            group.pack(expand=True,fill="x")
            label(group,f"0{i+1}    {title}   →",12,True,tint)
            label(group,"       "+hint,10,fg=SUB)
            for el in (card,group,*group.winfo_children()):
                el.bind("<Button-1>",lambda _,code=code:self.start(code))
                el.bind("<Return>",lambda _,code=code:self.start(code))
                el.bind("<Enter>",lambda _,c=card,t=tint:c.configure(highlightbackground=t))
                el.bind("<Leave>",lambda _,c=card:c.configure(highlightbackground="#dce4f2"))
        self.recent = tk.Frame(f, bg=BG)
        self.recent.pack(fill="x",side="bottom",before=grid)

    def show(self):
        self.ui.main.pack_forget()
        self.frame.pack(fill="both",expand=True)
        self.prompt()
        for child in self.recent.winfo_children():
            child.destroy()
        if self.ui.paths:
            p = self.ui.paths[0]
            btn(self.recent,"继续上次项目",lambda:self.resume(p),"#087769").pack(side="right")
            label(self.recent,lab.read(p/"project.json")["title"][:30],fg=SUB)

    def resume(self, project):
        self.ui.load(project)
        if (project / "journey.json").exists():
            workspace(self.ui)

    def text(self):
        return self.input.get("1.0","end-1c").strip()

    def summary(self):
        self.info.configure(text=f"   已选 {len(self.profile)} 个画像字段 · {len(self.materials)} 份材料（仅路径）")

    def attach(self):
        items = filedialog.askopenfilenames(title="关联本地路径，不上传、不读取文件正文")
        self.materials = list(dict.fromkeys(self.materials+list(items)))
        self.summary()

    def reset_materials(self):
        self.profile = {}
        self.materials = []
        self.summary()

    def import_profile(self):
        path = filedialog.askopenfilename(filetypes=[("先见 JSON","*.json")])
        if not path:
            return
        try:
            if Path(path).stat().st_size>8*1024*1024:
                raise ValueError("文件超过 8 MiB，请使用精简画像")
            values = j.profile(json.loads(Path(path).read_text(encoding="utf-8-sig")))
        except (OSError,ValueError) as exc:
            messagebox.showerror("导入失败",str(exc))
            return
        w = modal(self.ui,"预览先见画像","650x480")
        label(w,"选择本次研究需要的字段",15,True)
        label(w,"只在创建项目时保存勾选部分，不导入答题记录、笔记或账户。",fg=SUB)
        options = {}
        for k,v in values.items():
            options[k] = tk.BooleanVar(value=k not in ("school","interest"))
            tk.Checkbutton(w,text=j.FIELDS[k]+"　"+v,variable=options[k],bg=BG,
                           anchor="w",wraplength=565,justify="left").pack(fill="x",pady=3)
        def use():
            self.profile={k:v for k,v in values.items() if options[k].get()}
            self.summary()
            w.destroy()
        btn(w,"使用所选字段",use).pack(side="bottom",pady=8)

    def suggest(self):
        self.start(j.suggest(self.text() or self.profile.get("interest","")))

    def start(self, code):
        w=modal(self.ui,"确认起点",f"770x{max(610,min(720,self.ui.win.winfo_screenheight()-95))}")
        label(w,"从这里开始，之后也能换方向",16,True)
        label(w,"选择入口后，可在下方补充兴趣或任务要求，也可以留空。确认后新建本地项目。", fg=SUB)
        stage=ttk.Combobox(w,values=[v[0] for v in j.STAGES.values()],state="readonly")
        stage.pack(fill="x",pady=6)
        stage.current(list(j.STAGES).index(code))
        entry=tk.Text(w,height=2,wrap="word",relief="flat",padx=10,pady=8)
        entry.pack(fill="x",pady=4)
        entry.insert("1.0",self.text())
        if self.profile:
            label(w,"先见 · "+"   ".join(j.FIELDS[k]+" "+v for k,v in self.profile.items())[:54],fg=SUB)
        details=tk.Frame(w,bg=BG)
        details.pack(fill="both",expand=True)
        kind=tk.StringVar(value=j.kind(self.text()))
        topic=tk.StringVar()
        def update(_=None):
            for child in details.winfo_children():
                child.destroy()
            key=list(j.STAGES)[stage.current()]
            if key=="explore":
                inspiration.picker(details,self.profile,entry,topic)
                return
            if key=="write":
                label(details,"选择要交付的文稿",11,True)
                ttk.Combobox(details,textvariable=kind,values=list(j.KINDS),state="readonly").pack(fill="x",pady=4)
                label(details,"还没选题？点一个例子，把它加到任务里。",fg=SUB)
                for _,q in j.TOPICS[:3]:
                    tk.Button(details,text=q,anchor="w",fg=BLUE,bg="white",relief="flat",
                              command=lambda q=q:entry.insert("end","\n"+q)).pack(fill="x",pady=2)
            label(details,"第一步",11,True,BLUE)
            label(details,j.STAGES[key][2][0],fg=SUB)
            if key=="experiment":
                label(details,"没有数据？左侧一键体验用电脑合成干净波形并加噪，比较降噪前后的差异。",fg=SUB)
        stage.bind("<<ComboboxSelected>>", update)
        update()
        def accept():
            key=list(j.STAGES)[stage.current()]
            raw=entry.get("1.0","end-1c").strip()
            if len(raw)>2000:
                messagebox.showerror("描述过长","请保留 2000 字以内，长文可关联材料。",parent=w)
                return
            if key=="explore" and not topic.get():
                messagebox.showinfo("请选择课题","请放宽筛选后再选择。",parent=w)
                return
            question=topic.get() if key=="explore" else raw or j.STAGES[key][2][0]
            title=kind.get() if key=="write" else question.splitlines()[0][:40]
            if key=="write" and raw:
                title+=" · "+raw.splitlines()[0][:24]
            project=lab.save(self.ui.root,dict(title=title,question=question,hypothesis="尚未提出假设，待研究后补充"))
            pages={}
            if key=="explore":
                chosen=next(t for t in inspiration.TOPICS if t.question==question)
                pages["explore"]=inspiration.seed(chosen)
            lab.write(project/"journey.json",dict(stage=key,kind=kind.get(),request=raw,profile=self.profile,
                                                 materials=self.materials,pages=pages))
            w.destroy()
            self.profile={}
            self.materials=[]
            self.input.delete("1.0","end")
            self.summary()
            self.ui.refresh()
            self.ui.load(project)
            workspace(self.ui)
        btn(w,"确认并打开工作区",accept).pack(side="bottom",anchor="e")



def workspace(ui):
    project=ui.project
    data=j.route(project)
    win=modal(ui,"研究路线",f"900x{max(550,min(740,ui.win.winfo_screenheight()-110))}")
    win.minsize(690,520)
    label(win,lab.read(project/"project.json")["title"],15,True)
    selectors=tk.Frame(win,bg=BG)
    selectors.pack(fill="x",pady=6)
    stage=ttk.Combobox(selectors,state="readonly",values=[v[0] for v in j.STAGES.values()],width=22)
    stage.pack(side="left")
    stage.current(list(j.STAGES).index(data["stage"]))
    kind=ttk.Combobox(selectors,state="readonly",values=list(j.KINDS),width=16)
    kind.set(data["kind"])
    kind.pack(side="left",padx=8)
    flags=[tk.BooleanVar() for _ in range(3)]
    checks=[]
    for flag in flags:
        box=tk.Checkbutton(win,bg=BG,anchor="w",variable=flag)
        box.pack(fill="x")
        checks.append(box)
    hint=label(win,"",fg=BLUE)
    bottom=tk.Frame(win,bg=BG)
    bottom.pack(side="bottom",fill="x",pady=(9,0))
    row=tk.Frame(win,bg=BG)
    row.pack(side="bottom",fill="x",pady=6)
    notes=ScrolledText(win,wrap="word",undo=True,padx=14,pady=10,relief="flat",height=8)
    notes.pack(fill="both",expand=True,pady=6)
    def save():
        j.save_page(data,notes.get("1.0","end-1c"),[f.get() for f in flags])
        lab.write(project/"journey.json",data)
        hint.configure(text="已保存到本机 · "+str(sum(f.get() for f in flags))+" / 3 项完成")
    def activate():
        key=data["stage"]
        kind.configure(state="readonly" if key=="write" else "disabled")
        current=j.page(data)
        for flag,box,title,v in zip(flags,checks,j.STAGES[key][2],current["done"]):
            flag.set(v)
            box.configure(text=title)
        notes.delete("1.0","end")
        notes.insert("1.0",current["text"])
        notes.edit_reset()
        hint.configure(text="按需填写，可直接粘贴已有内容。切换阶段或关闭窗口时保存。")
        action.configure(text="导入实验数据" if key=="experiment" else "写作工作台" if key=="write" else "请教导师")
    def switch(_):
        save()
        data.update(stage=list(j.STAGES)[stage.current()],kind=kind.get())
        activate()
        save()
    def close():
        save()
        win.destroy()
    def act():
        if data["stage"]=="write":
            import writing
            save()
            writing.show(ui,win,project,data,notes,save)
            return
        close()
        ui.custom() if data["stage"]=="experiment" else ui.mentor()
    def export():
        save()
        name=data["kind"] if data["stage"]=="write" else "研究记录"
        save_as(win,name,"# "+lab.read(project/"project.json")["title"]+"\n\n"+j.page(data)["text"],".md")
    def materials():
        save()
        panel=modal(ui,"项目材料与画像","720x515")
        def back():
            panel.destroy()
            win.grab_set()
        panel.protocol("WM_DELETE_WINDOW",back)
        label(panel,"先见画像 · 本地保存",12,True)
        label(panel,"　".join(j.FIELDS[k]+" "+v for k,v in data.get("profile",{}).items() if k in j.FIELDS) or "未导入")
        label(panel,"原始任务",12,True)
        task=ScrolledText(panel,height=4,wrap="word",relief="flat")
        task.pack(fill="x")
        task.insert("1.0",data.get("request",""))
        task.configure(state="disabled")
        label(panel,"材料路径 · 不解析文件内容，移动文件后需重新关联",12,True)
        items=tk.Listbox(panel,height=6)
        items.pack(fill="x")
        for item in data["materials"]:
            items.insert("end",item)
        def sync():
            data["materials"]=list(items.get(0,"end"))
            save()
        def add():
            for path in filedialog.askopenfilenames(parent=panel):
                items.insert("end",path)
            sync()
        def remove():
            if items.curselection():
                items.delete(items.curselection()[0])
                sync()
        btn(panel,"添加路径",add).pack(side="left")
        btn(panel,"移除选中路径",remove,"#415776").pack(side="left",padx=8)
        def clear():
            data["profile"]={}
            save()
            back()
        btn(panel,"清除画像字段",clear,"#415776").pack(side="right")
    def bridge():
        save()
        panel=modal(ui,"导出给先见","690x560")
        def back():
            panel.destroy()
            win.grab_set()
        panel.protocol("WM_DELETE_WINDOW",back)
        label(panel,"只导出下面填写的内容和当前阶段，不发送至网络。",11,True)
        label(panel,"先见接收端尚未上线，文件用于保存与后续对接。",fg=SUB)
        result=tk.BooleanVar(value=data["stage"]=="outcome")
        tk.Checkbutton(panel,text="导出成果记录（取消则为项目摘要）",variable=result,bg=BG).pack(anchor="w")
        fields=[]
        for title in ["公开标题","摘要","个人贡献（可选）","公开 HTTPS 链接（可选）"]:
            label(panel,title)
            widget=tk.Text(panel,height=2,wrap="word",relief="flat")
            widget.pack(fill="x",pady=2)
            fields.append(widget)
        fields[0].insert("1.0",lab.read(project/"project.json")["title"])
        def preview():
            try:
                packet=j.packet(data["stage"],*[f.get("1.0","end-1c") for f in fields],result=result.get())
            except ValueError as exc:
                messagebox.showerror("检查导出字段",str(exc),parent=panel)
                return
            content=json.dumps(packet,ensure_ascii=False,indent=2)
            if messagebox.askyesno("核对全部导出字段",content,parent=panel,default="no"):
                save_as(panel,"研迹-"+packet["type"],content,".json")
        btn(panel,"预览 JSON",preview).pack(anchor="e",pady=12)
    stage.bind("<<ComboboxSelected>>",switch)
    kind.bind("<<ComboboxSelected>>",switch)
    btn(selectors,"材料与画像",materials,"#415776").pack(side="right")
    def study():
        import learning
        save()
        learning.show(ui,win,project)
    btn(row,"知识地图 / 每日任务",study,"#087769").pack(side="right")
    btn(row,"导出 Markdown",export,"#415776").pack(side="left")
    btn(row,"导出给先见",bridge,"#415776").pack(side="left",padx=8)
    btn(bottom,"保存并返回项目",close,"#415776").pack(side="left")
    action=btn(bottom,"请教导师",act)
    action.pack(side="right")
    btn(bottom,"保存记录",save,"#415776").pack(side="right",padx=8)
    win.protocol("WM_DELETE_WINDOW",close)
    activate()
    return win
