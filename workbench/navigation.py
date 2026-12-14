"""One native desktop window with reversible in-window pages."""
import tkinter as tk


class Page(tk.Frame):
    def __init__(self, root, title):
        super().__init__(root, bg="#f6f5f2", padx=16, pady=6)
        self.back = self.destroy
        self.previous = getattr(root, "current_page", None)
        if self.previous is not None:
            self.previous.place_forget()
        root.current_page = self
        bar = tk.Frame(self,bg="#f6f5f2")
        bar.pack(fill="x",pady=(0,5))
        tk.Button(bar,text="‹  返回",command=lambda:self.back(),bg="#f6f5f2",fg="#79422e",
                  cursor="hand2",relief="flat",activebackground="#eee5da",padx=7).pack(side="left")
        self.caption=tk.Label(bar,text=title,fg="#545761",bg="#f6f5f2")
        self.caption.pack(side="left",padx=8)
        tk.Label(bar,text="研迹    YANJI",fg="#77736e",bg="#f6f5f2",
                 font=("Microsoft YaHei UI",9,"bold")).pack(side="right")
        self.present()

    def present(self):
        self.place(x=0,y=0,relwidth=1,relheight=1)
        self.lift()
        self.grab_set()
        self.focus_set()

    def destroy(self):
        if self.master.current_page is self:
            while self.previous is not None and not self.previous.winfo_exists():
                self.previous=self.previous.previous
            self.master.current_page=self.previous
            if self.previous is not None:
                self.previous.present()
        super().destroy()
