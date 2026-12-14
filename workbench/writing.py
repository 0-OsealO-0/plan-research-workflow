"""Native writing tools sharing the stage editor's text and save routine."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog,messagebox
from tkinter.scrolledtext import ScrolledText

import manuscript_io as io
import projects as lab


def show(ui,parent,project,data,notes,save):
    from welcome import modal,label,btn,BG
    kind=data["kind"]
    win=modal(ui,"写作工作台","960x720")
    win.minsize(760,540)
    label(win,kind+"   /   写作工作台",16,True)
    row=tk.Frame(win,bg=BG)
    row.pack(fill="x",pady=6)
    status=label(win,"用 ## 标记章节，### 标记小节。移动章节时会带上正文和子章节。",fg="#355794")
    bottom=tk.Frame(win,bg=BG)
    bottom.pack(side="bottom",fill="x",pady=5)
    left=tk.Frame(win,bg=BG,width=230)
    left.pack(side="left",fill="y",padx=(0,12))
    left.pack_propagate(False)
    label(left,"课程要求  /  可粘贴或导入",10,True)
    brief=ScrolledText(left,height=6,wrap="word",relief="flat",undo=True)
    brief.pack(fill="x",pady=5)
    brief.insert("1.0",data.get("briefs",{}).get(kind,""))
    editor=ScrolledText(win,wrap="word",undo=True,relief="flat",padx=14,pady=10,spacing3=4)
    editor.pack(fill="both",expand=True)
    editor.insert("1.0",notes.get("1.0","end-1c"))
    editor.edit_reset()
    label(left,"章节导航",10,True)
    arrows=tk.Frame(left,bg=BG)
    arrows.pack(side="bottom",fill="x")
    outline=tk.Listbox(left,exportselection=False,relief="flat")
    outline.pack(fill="both",expand=True,pady=6)
    def text():
        return editor.get("1.0","end-1c")
    def persist():
        notes.delete("1.0","end")
        notes.insert("1.0",text())
        data.setdefault("briefs",{})[kind]=brief.get("1.0","end-1c")
        save()
        status.configure(text="已保存到当前文稿。")
    def close():
        persist()
        win.destroy()
        parent.grab_set()
    def refresh(event=None):
        outline.delete(0,"end")
        for h in io.HEADING.finditer(text()):
            outline.insert("end","  "*(len(h[1])-1)+h[2])
    def jump(event):
        if outline.curselection():
            h=list(io.HEADING.finditer(text()))[outline.curselection()[0]]
            pos=f"1.0+{h.start()}c"
            editor.mark_set("insert",pos)
            editor.see(pos)
    def replace(target,value):
        target.edit_separator()
        target.delete("1.0","end")
        target.insert("1.0",value)
        target.edit_separator()
        refresh()
    def move(direction):
        if not outline.curselection():
            status.configure(text="请先选中章节。")
            return
        index=outline.curselection()[0]
        old=text()
        new=io.move(old,index,direction)
        if old==new:
            status.configure(text="此方向没有可交换的同级章节。")
        else:
            replace(editor,new)
            persist()
    def preview(title,content,apply=None):
        pane=modal(ui,title,"760x560")
        def back():
            pane.destroy()
            win.grab_set()
        pane.protocol("WM_DELETE_WINDOW",back)
        if apply:
            def confirm():
                apply()
                back()
            btn(pane,"已核对，备份并替换",confirm).pack(side="bottom",pady=5)
        view=ScrolledText(pane,wrap="word",padx=12,pady=10)
        view.pack(fill="both",expand=True)
        view.insert("1.0",content)
        view.configure(state="disabled")
    def load(target):
        filename=filedialog.askopenfilename(parent=win,filetypes=[("文字稿","*.docx *.md *.txt")])
        if not filename:
            return
        try:
            value,warning=io.load(filename)
        except Exception as exc:
            messagebox.showerror("读取失败",str(exc),parent=win)
            return
        def apply():
            old=project/"draft-backups"/(lab.stamp()+".json")
            old.parent.mkdir(exist_ok=True)
            lab.write(old,dict(kind=kind,text=text(),brief=brief.get("1.0","end-1c")))
            replace(target,value)
            persist()
            status.configure(text="已替换。原稿与要求保存在项目的 draft-backups 目录。")
        preview("导入预览 · "+Path(filename).name,warning+"\n\n"+value,apply)
    def diagnose():
        try:
            persist()
            preview("稿件诊断",io.check(text(),brief.get("1.0","end-1c")))
        except ValueError as exc:
            messagebox.showerror("检查编号",str(exc),parent=win)
    def cite():
        panel=modal(ui,"登记并插入引用","630x340")
        label(panel,"粘贴已核实的完整书目信息，建议包含 DOI 或来源链接。")
        ref=ScrolledText(panel,wrap="word",height=6)
        ref.pack(fill="x",pady=12)
        def back():
            panel.destroy()
            win.grab_set()
        def insert():
            value=" ".join(ref.get("1.0","end").split())
            if not value:
                return
            content=text()
            bib=io.BIB.search(content)
            if bib and editor.compare("insert",">=",f"1.0+{bib.start()}c"):
                messagebox.showinfo("插入位置","请先把光标放在正文中。",parent=panel)
                return
            try:
                n=max(io.cite_ids(content),default=0)+1
            except ValueError as exc:
                messagebox.showerror("检查编号",str(exc),parent=panel)
                return
            editor.insert("insert",f"[{n}]")
            if not bib:
                editor.insert("end","\n\n## 参考文献")
            editor.insert("end",f"\n[{n}] {value}")
            refresh()
            persist()
            back()
        panel.protocol("WM_DELETE_WINDOW",back)
        btn(panel,"在正文光标处插入编号并追加条目",insert).pack()
    def export():
        persist()
        filename=filedialog.asksaveasfilename(parent=win,initialfile=kind+".docx",defaultextension=".docx",
                                              filetypes=[("Word","*.docx")])
        if not filename:
            return
        try:
            if Path(filename).suffix.lower()!=".docx":
                raise ValueError("请选择 .docx 文件名")
            io.export(filename,text())
            status.configure(text="导出成功 · "+Path(filename).name)
        except FileExistsError:
            messagebox.showerror("未覆盖已有文件","请使用新文件名。",parent=win)
        except Exception as exc:
            messagebox.showerror("导出失败",str(exc),parent=win)
    for title,cmd in [("导入稿件",lambda:load(editor)),("导入要求",lambda:load(brief)),
                      ("插入引用",cite),("诊断稿件",diagnose),("导出 Word",export)]:
        btn(row,title,cmd).pack(side="left",padx=3)
    for title,cmd in [("上移",lambda:move(-1)),("下移",lambda:move(1)),("刷新",refresh)]:
        btn(arrows,title,cmd,"#415776").pack(side="left",padx=1)
    btn(bottom,"保存并返回",close).pack(side="right")
    btn(bottom,"保存",persist,"#415776").pack(side="right",padx=6)
    win.protocol("WM_DELETE_WINDOW",close)
    editor.bind("<KeyRelease>",refresh)
    outline.bind("<<ListboxSelect>>",jump)
    refresh()
    return win
