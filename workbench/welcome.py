"""Start with a student's intent. All page and bridge actions are local."""
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import journey as j
import inspiration
import planner
from datetime import date
import projects as lab

BG, INK, SUB, BLUE = "#fafaf8", "#182d43", "#586875", "#203c56"


def btn(parent, label, fn, color=BLUE):
    return tk.Button(parent, text=label, command=fn, font=("Microsoft YaHei UI", 10),
                     bg=color, fg="white", activebackground="#365a77", activeforeground="white", relief="flat", padx=12, pady=6, cursor="hand2")


def label(parent, value, size=10, bold=False, fg=INK):
    w = tk.Label(parent, text=value, bg=parent["bg"], fg=fg, anchor="w",
                 font=("Microsoft YaHei UI", size, "bold" if bold else "normal"))
    w.pack(fill="x")
    return w


def modal(ui, title):
    from navigation import Page
    return Page(ui.win,title)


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


PROMPTS = {'explore': ['我还没想好做什么方向', '你最近关注哪个领域或课程？'],
 'idea': ['我有个猜想，但不确定对不对', '这猜想是从哪篇论文或现象来的？'],
 'read': ['我想先把这几篇文献的重点理清', '你手上有哪几篇文献或综述？'],
 'experiment': ['我想验证这个猜想，先做个小实验', '手上有哪些数据或设备？'],
 'write': ['电子信息专业大一，两周后交三千字课程论文，还没选题', '老师要求多少字，什么时候交？'],
 'outcome': ['过两周要答辩，我想先练一遍', '答辩多长，评委最关心什么？']}
FIELDS = {"major":"专业", "due":"交付时间", "length":"篇幅", "material":"已有材料"}


class Home:
    def __init__(self, ui):
        self.ui = ui
        self.profile = {}
        self.materials = []
        f = self.frame = tk.Frame(ui.win, bg=BG, padx=26, pady=15)
        top = tk.Frame(f, bg=BG)
        top.pack(fill="x")
        def link(parent,title,command):
            return tk.Button(parent,text=title,command=command,fg=BLUE,bg=parent["bg"],
                             activebackground="#e1e8ec",relief="flat",cursor="hand2",padx=8,pady=3)
        link(top,"灵感广场  ↗",lambda:self.start("explore")).pack(side="right")
        link(top,"从先见导入",self.import_profile).pack(side="right")
        label(top,"研究首页    /    "+date.today().strftime("%Y . %m . %d"),10,True,SUB)
        self.hero=tk.Canvas(f,height=150,highlightthickness=0,bg="#f9e8d2")
        self.hero.pack(fill="x",pady=(7,12))
        art=tk.PhotoImage(file=str(Path(__file__).with_name("mountains.png")))
        self.views=[art.subsample(3),art.subsample(2),art]
        def scene(event):
            width,height=event.width,event.height
            view=next((v for v in self.views if v.width()>=width),self.views[-1])
            self.hero.delete("all")
            x=width//2
            if view.width()>1100:
                x=width-int(view.width()*0.78)
            self.hero.create_image(x,height//2+max(0,(view.height()-height)//14),image=view)
            self.hero.create_text(24,height//2-17,text="今天想研究什么？",anchor="w",
                                  font=("SimSun",19 if width<700 else 24,"bold"),fill=INK)
            self.hero.create_text(26,height//2+23,text="写下一句话，也可以从例子开始。",anchor="w",
                                  font=("Microsoft YaHei UI",10),fill="#384758")
        self.hero.bind("<Configure>",scene)
        def resize(event):
            self.hero.configure(height=max(114,min(202,event.height-530)))
        f.bind("<Configure>",resize)
        card=tk.Frame(f,bg="white",highlightthickness=1,highlightbackground="#dcd7cf",padx=12,pady=9)
        card.pack(fill="x")
        self.input=tk.Text(card,height=3,relief="flat",wrap="word",fg=INK,
                           insertbackground=BLUE,font=("Microsoft YaHei UI",12),undo=True)
        self.input.pack(fill="x")
        ghost=tk.Label(self.input,text="例如，下周要交课程报告，我还没选题……",
                       fg="#736f70",bg="white",font=("Microsoft YaHei UI",11))
        def prompt(event=None):
            ghost.place_forget()
            if not self.text() and self.input.focus_get() != self.input:
                ghost.place(x=9, y=8)
        ghost.bind("<Button-1>", lambda _: self.input.focus_set())
        self.input.bind("<FocusIn>", prompt)
        self.input.bind("<FocusOut>", prompt)
        self.prompt = prompt
        row=tk.Frame(card,bg="white")
        row.pack(fill="x")
        self.primary=btn(row,"确认起点  →",self.suggest)
        self.primary.pack(side="right")
        link(row,"＋ 关联材料",self.attach).pack(side="left")
        self.clear=link(row,"核对关联",self.review_links)
        self.info=label(row,"    仅保存路径",9,fg=SUB)
        self.input.bind("<Control-Return>",lambda e:(self.suggest(),"break")[1])
        preview=tk.Frame(f,bg="#edf1f3",padx=16,pady=9)
        preview.pack(fill="x",pady=(8,6))
        self.next=label(preview,"",12,True,BLUE)
        self.question=label(preview,"",10,fg=SUB)
        self.facts=label(preview,"",10,fg=SUB)
        self.input.bind("<<Modified>>",self.preview)
        self.preview()
        label(f,"试试这些例子    ·    点击填入，可继续修改",9,False,SUB)
        grid=tk.Frame(f,bg=BG)
        grid.pack(fill="x",pady=5)
        grid.columnconfigure((0,1,2),weight=1,uniform="columns")
        names=["寻找方向","验证猜想","读懂文献","设计实验","写课程论文","准备答辩"]
        for i,(example,_) in enumerate(PROMPTS.values()):
            tk.Button(grid,text=names[i]+"    ＋",anchor="center",bg="#eef1f2",fg=INK,
                      activebackground="#e1e8ec",cursor="hand2",relief="flat",pady=2,
                      command=lambda value=example:self.example(value)).grid(
                          row=i//3,column=i%3,sticky="ew",padx=3,pady=3)
        self.recent = tk.Frame(f, bg=BG)
        self.recent.pack(fill="x",pady=(5,0))

    def example(self, value):
        self.input.focus_set()
        if self.text() == getattr(self,"last_example",None):
            self.input.delete("1.0","end")
        self.last_example=value if not self.text() else None
        self.input.insert("end", ("，" if self.text() else "")+value)
        self.input.see("end")
        self.prompt()

    def preview(self, event=None):
        if event and not self.input.edit_modified():
            return
        self.input.edit_modified(False)
        self.prompt()
        raw = self.text()[:2000] or self.profile.get("interest","")
        key = j.suggest(raw)
        self.next.config(text="建议起点    /    "+j.STAGES[key][0] if raw else "还没选题？")
        self.primary.configure(text="确认起点  →" if raw else "浏览选题  →")
        brief=j.intake(raw)
        follow=PROMPTS[key][1]
        if key=="write" and brief["due"] and brief["length"]:
            follow="还没选题？确认起点后可以挑一个问题开始。" if "没选题" in raw else "确认起点后，在写作工作台整理要求和草稿。"
        if len(self.text())>2000:
            follow="任务描述限 2000 字，当前有 "+str(len(self.text()))+" 字。可以把长文作为材料关联。"
        self.question.config(text=follow if raw else "打开灵感广场，先从生活里挑一个能动手验证的问题。")
        facts = "    ".join(FIELDS[k]+"  "+v for k,v in brief.items() if v)
        self.facts.config(text=facts[:40] or j.STAGES[key][2][0])
        if not raw:
            self.facts.pack_forget()
        elif not self.facts.winfo_manager():
            self.facts.pack(fill="x")

    def show(self):
        self.ui.home_link.configure(bg="#d7e1e9")
        self.ui.main.pack_forget()
        self.frame.pack(fill="both",expand=True)
        self.prompt()
        for child in self.recent.winfo_children():
            child.destroy()
        if self.ui.paths:
            p = self.ui.paths[0]
            title=lab.read(p/"project.json")["title"]
            title=title[:25]+"…" if len(title)>26 else title
            self.recent.configure(bg="#eff1ee",padx=12,pady=8)
            btn(self.recent,"继续上次项目",lambda:self.resume(p),BLUE).pack(side="right")
            label(self.recent,title,10,True)
            hint="最近打开的本地项目"
            try:
                if (p/"journey.json").exists():
                    route=j.route(p)
                    steps,_,done=planner.plan(route,date.today())
                    hint=next(("下一步    "+step[0] for step,flag in zip(steps,done) if not flag),"本阶段已完成")
            except (OSError,ValueError,TypeError,KeyError,AttributeError):
                hint="请检查项目记录"
            label(self.recent,hint,9,fg=SUB)
        else:
            self.recent.configure(bg=BG,padx=0,pady=0)

    def resume(self, project):
        self.ui.load(project)
        if (project / "journey.json").exists():
            workspace(self.ui)

    def text(self):
        return self.input.get("1.0","end-1c").strip()

    def summary(self):
        self.preview()
        if not self.profile and not self.materials:
            self.clear.pack_forget()
            self.info.configure(text="    仅保存路径")
            return
        self.clear.pack(side="left",before=self.info)
        self.info.configure(text=f"  画像 {len(self.profile)} 项  ·  路径 {len(self.materials)} 条")

    def attach(self):
        items = filedialog.askopenfilenames(parent=self.ui.win,title="关联本地路径，不上传、不读取文件正文")
        self.materials = list(dict.fromkeys(self.materials+list(items)))
        self.summary()

    def review_links(self):
        panel=modal(self.ui,"核对本次研究的关联")
        label(panel,"只保留这个项目需要的信息",16,True)
        label(panel,"选中要移除的项目，再点击确认。仅解除关联，不删除原文件。返回可取消。",fg=SUB)
        pending=[("profile",k,j.FIELDS[k]+"  ·  "+v) for k,v in self.profile.items()]
        pending.extend(("path",p,"本机路径  ·  "+p) for p in self.materials)
        def apply():
            for i in chosen.curselection():
                kind,key,_=pending[i]
                if kind=="profile":
                    del self.profile[key]
                else:
                    self.materials.remove(key)
            self.summary()
            panel.destroy()
        btn(panel,"确认移除所选关联",apply).pack(side="bottom",anchor="e",pady=10)
        horizontal=ttk.Scrollbar(panel,orient="horizontal")
        horizontal.pack(side="bottom",fill="x")
        vertical=ttk.Scrollbar(panel)
        vertical.pack(side="right",fill="y")
        chosen=tk.Listbox(panel,selectmode="multiple",exportselection=False,relief="flat",
                          xscrollcommand=horizontal.set,yscrollcommand=vertical.set)
        chosen.pack(fill="both",expand=True,pady=10)
        horizontal.configure(command=chosen.xview)
        vertical.configure(command=chosen.yview)
        for _,_,title in pending:
            chosen.insert("end",title)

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
        w = modal(self.ui,"预览先见画像")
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
        self.preview()
        if len(self.text())>2000:
            self.input.focus_set()
            return
        self.start(j.suggest(self.text() or self.profile.get("interest","")))

    def start(self, code):
        w=modal(self.ui,"确认起点")
        label(w,"确认研究任务",16,True)
        label(w,"选择入口后，可在下方补充兴趣或任务要求，也可以留空。确认后新建本地项目。", fg=SUB)
        stage=ttk.Combobox(w,values=[v[0] for v in j.STAGES.values()],state="readonly")
        stage.pack(fill="x",pady=6)
        stage.current(list(j.STAGES).index(code))
        entry=tk.Text(w,height=2,wrap="word",relief="flat",padx=10,pady=8)
        entry.pack(fill="x",pady=4)
        entry.insert("1.0",self.text())
        fields = tk.Frame(w,bg=BG)
        fields.pack(fill="x")
        inputs = {}
        for i,(k,name) in enumerate(FIELDS.items()):
            fields.columnconfigure(i,weight=1,uniform="intake")
            tk.Label(fields,text=name+"（可选）",bg=BG,fg=SUB).grid(row=0,column=i,sticky="w")
            inputs[k]=ttk.Entry(fields,width=12)
            inputs[k].grid(row=1,column=i,sticky="ew",padx=(0,6))
        previous = {}
        def refresh(event=None):
            if event and not entry.edit_modified():
                return
            entry.edit_modified(False)
            for k,v in j.intake(entry.get("1.0","end-1c")[:2000]).items():
                if inputs[k].get()==previous.get(k,""):
                    value=v or self.profile.get(k,"")
                    inputs[k].delete(0,"end")
                    inputs[k].insert(0,value)
                    previous[k]=value
        entry.bind("<<Modified>>",refresh)
        refresh()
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
        footer=tk.Frame(w,bg=BG)
        footer.pack(side="bottom",fill="x",pady=5,before=details)
        btn(footer,"确认并打开工作区",lambda:accept()).pack(side="right")
        tk.Label(footer,text="项目名称（选填）",bg=BG,fg=SUB).pack(side="left")
        title_input=ttk.Entry(footer,width=32)
        title_input.pack(side="left",padx=5)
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
            if title_input.get().strip():
                title=title_input.get().strip()
            elif key=="write" and raw:
                major=inputs["major"].get().strip()
                title=(major+" · " if major else "")+kind.get()+" · "+date.today().strftime("%m月%d日")
            project=lab.save(self.ui.root,dict(title=title,question=question,hypothesis="尚未提出假设，待研究后补充"))
            pages={}
            if key=="explore":
                chosen=next(t for t in inspiration.TOPICS if t.question==question)
                pages["explore"]=inspiration.seed(chosen)
            brief={k:e.get().strip() for k,e in inputs.items() if e.get().strip()}
            profile=dict(self.profile)
            profile.pop("major",None)
            if "major" in brief:
                profile["major"]=brief["major"]
            lab.write(project/"journey.json",dict(stage=key,kind=kind.get(),request=raw,profile=profile,brief=brief,
                                                 schedule=planner.create(brief,date.today()),
                                                 materials=self.materials,pages=pages))
            w.destroy()
            self.profile={}
            self.materials=[]
            self.input.delete("1.0","end")
            self.summary()
            self.ui.refresh()
            self.ui.load(project)
            workspace(self.ui)




def workspace(ui):
    project=ui.project
    data=j.route(project)
    win=modal(ui,"研究路线")
    heading=lab.read(project/"project.json")["title"]
    title=tk.Label(win,text=heading[:35]+"…" if len(heading)>36 else heading,
                   bg=BG,fg=INK,anchor="w",font=("SimSun",18,"bold"))
    title.pack(fill="x",pady=(0,4))
    summary="    ".join(name+" "+data["brief"][k] for k,name in FIELDS.items() if data.get("brief",{}).get(k))
    if summary:
        label(win,summary[:72],fg=SUB)
    selectors=tk.Frame(win,bg=BG)
    selectors.pack(fill="x",pady=6)
    stage=ttk.Combobox(selectors,state="readonly",values=[v[0] for v in j.STAGES.values()],width=22)
    stage.pack(side="left")
    stage.current(list(j.STAGES).index(data["stage"]))
    kind=ttk.Combobox(selectors,state="readonly",values=list(j.KINDS),width=16)
    kind.set(data["kind"])
    kind.pack(side="left",padx=8)
    schedule=planner.initialize(data,date.today())
    content=tk.Frame(win,bg=BG)
    strip=tk.Frame(content,bg="white",padx=12,pady=12,width=300)
    strip.pack(side="left",fill="y",padx=(0,12))
    strip.pack_propagate(False)
    label(strip,"今日计划",10,True,SUB)
    progress=tk.Canvas(strip,bg="#edf1f3",height=5,highlightthickness=0)
    progress.pack(fill="x",pady=8)
    day=label(strip,"",11,True,"#284a65")
    day.configure(justify="left",wraplength=270)
    checklist=tk.Canvas(strip,bg="white",highlightthickness=0)
    scroll=ttk.Scrollbar(strip,command=checklist.yview)
    checklist.configure(yscrollcommand=scroll.set)
    tasks=tk.Frame(checklist,bg="white")
    checklist.create_window(0,0,window=tasks,anchor="nw")
    def fit_tasks(event=None):
        height=tasks.winfo_reqheight()
        checklist.configure(scrollregion=(0,0,258,height))
        if height>checklist.winfo_height():
            if not scroll.winfo_manager():
                scroll.pack(side="right",fill="y",before=checklist)
        else:
            scroll.pack_forget()
            checklist.yview_moveto(0)
    checklist.pack(fill="both",expand=True)
    tasks.bind("<Configure>",fit_tasks)
    checklist.bind("<Configure>",fit_tasks)
    flags=[tk.BooleanVar() for _ in range(4)]
    checks=[]
    for flag in flags:
        box=tk.Checkbutton(tasks,bg="white",anchor="w",justify="left",wraplength=239,pady=5,variable=flag,command=lambda:mark())
        box.pack(fill="x")
        box.bind("<MouseWheel>",lambda e:checklist.yview_scroll(-1 if e.delta>0 else 1,"units") if scroll.winfo_manager() else None)
        checks.append(box)
    hint=label(win,"",9,fg=SUB)

    def render():
        today=date.today()
        steps,dates,done=planner.plan(data,today)
        active=next((i for i,v in enumerate(done) if not v),None)
        for i,((action_text,standard),target) in enumerate(zip(steps,dates)):
            flags[i].set(done[i])
            stamp=target.strftime("%m/%d") if target else f"第{i+1}步"
            if target and target<today and not done[i]:
                stamp+=" 已过期"
            checks[i].configure(text=f"{stamp}    {action_text}\n{standard}",
                                fg=SUB if done[i] else BLUE if i==active else INK)
        now="本阶段已完成" if active is None else "今天先做  ·  "+steps[active][0]
        end=schedule["end"] or "未设日期"
        day.configure(text=f"{now}\n{sum(done)} / 4    ·    目标 {end}")
        progress.delete("all")
        if any(done):
            progress.create_rectangle(0,0,276*sum(done)/4,5,fill=BLUE,outline="")

    def mark():
        planner.plan(data,date.today())[2][:]=[v.get() for v in flags]
        render()
        save()

    def adjust():
        panel=modal(ui,"调整项目期限")
        label(panel,"项目截止日",14,True)
        label(panel,"原始要求  ·  "+(data.get("brief",{}).get("due") or "未填写"))
        label(panel,"填写 YYYY-MM-DD，清空可取消。调整会更新所有阶段的日期。",fg=SUB)
        field=ttk.Entry(panel)
        field.pack(fill="x",pady=10)
        field.insert(0,schedule["end"])
        error=label(panel,"",fg="#973d29")
        def back():
            panel.destroy()
            win.grab_set()
        def apply():
            value=field.get().strip()
            if value:
                try:
                    if date.fromisoformat(value).isoformat()!=value:
                        raise ValueError
                except ValueError:
                    error.configure(text="请填写有效日期，例如 "+date.today().isoformat())
                    return
            schedule.update(start=date.today().isoformat(),end=value)
            render()
            save()
            back()
        panel.back = back
        btn(panel,"保存期限",apply).pack(side="right")
    def tool(parent,caption,fn):
        return tk.Button(parent,text=caption,command=fn,relief="flat",cursor="hand2",bg="#e7edf0",
                         activebackground="#d7e1e9",fg=INK,padx=10,pady=5)
    tool(selectors,"调整期限",adjust).pack(side="right",padx=5)
    bottom=tk.Frame(win,bg=BG)
    bottom.pack(side="bottom",fill="x",pady=(9,0))
    row=tk.Frame(win,bg=BG)
    row.pack(side="bottom",fill="x",pady=6)
    content.pack(fill="both",expand=True)
    paper=tk.Frame(content,bg="white",pady=10,padx=8)
    paper.pack(fill="both",expand=True)
    notes_title=label(paper,"项目笔记",11,True,BLUE)
    notes=ScrolledText(paper,wrap="word",undo=True,padx=14,pady=10,relief="flat",height=8)
    notes.pack(fill="both",expand=True,pady=6)
    def save():
        j.save_page(data,notes.get("1.0","end-1c"),j.page(data)["done"])
        lab.write(project/"journey.json",data)
        hint.configure(text="已保存到本机 · "+str(sum(f.get() for f in flags))+" / 4 项完成")
    def activate():
        key=data["stage"]
        kind.configure(state="readonly" if key=="write" else "disabled")
        notes_title.configure(text="文稿草稿" if key=="write" else "项目笔记")
        current=j.page(data)
        render()
        notes.delete("1.0","end")
        notes.insert("1.0",current["text"])
        notes.edit_reset()
        old=[v for v,checked in zip(j.STAGES[key][2],current["done"]) if checked]
        hint.configure(text="旧版已完成 · "+" / ".join(old)[:70] if old else "勾选即保存。日期按天估算，可调整期限；切换阶段时保留笔记。")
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
        panel=modal(ui,"项目材料与画像")
        def back():
            panel.destroy()
            win.grab_set()
        panel.back = back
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
        btn(panel,"移除选中路径",remove,"#455c70").pack(side="left",padx=8)
        def clear():
            data["profile"]={}
            save()
            back()
        btn(panel,"清除画像字段",clear,"#455c70").pack(side="right")
    def bridge():
        save()
        panel=modal(ui,"导出给先见")
        def back():
            panel.destroy()
            win.grab_set()
        panel.back = back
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
    tool(selectors,"材料与画像",materials).pack(side="right")
    def coach_panel():
        import coach
        save()
        coach.show(ui,win,data,save)
    tool(bottom,"随身导师",coach_panel).pack(side="left",padx=6)
    def study():
        import learning
        save()
        learning.show(ui,win,project)
    def secondary(title,fn):
        tk.Button(row,text=title,command=fn,fg=SUB,bg=BG,relief="flat",cursor="hand2",
                  activebackground="#e1e8ec").pack(side="left",padx=4)
    secondary("知识地图 / 每日任务",study)
    secondary("导出 Markdown",export)
    secondary("导出给先见",bridge)
    tool(bottom,"保存并返回项目",close).pack(side="left")
    action=btn(bottom,"请教导师",act)
    action.pack(side="right")
    tool(bottom,"保存记录",save).pack(side="right",padx=8)
    win.back = close
    activate()
    return win
