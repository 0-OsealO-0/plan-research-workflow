"""Offline predict, compare, explain activities."""
import csv
import math
import tkinter as tk
from tkinter import ttk
from datetime import datetime

import projects as lab
import series


LESSONS = {
    "耳机降噪 · 平滑与失真": (
        "想象在风中录吉他。抹去起伏也可能抹去音符。这里用合成波形模拟，蓝色是处理结果，绿色是干净参考。",
        "平均窗宽（采样点）", [1, 3, 5, 7, 9, 11],
        "窗越长，波形就越接近原声吗？",
        "RMSE 越小越接近参考；标准差越小只代表起伏更小。两段曲线均按同一坐标、同一段 150 个点绘制。",
        "你会保留哪个窗口？用两项指标解释理由。换一段声音还会一样吗？"),
    "校园义卖 · 保本销量": (
        "社团摆摊花了 60 元，每件商品另花 3 元。假设售出后才发生单件成本，忽略其他支出。",
        "售价（元）", [4, 5, 6, 7, 8, 10],
        "售价从 4 元提高到 5 元，需要卖出的件数会怎样变化？",
        "每件贡献毛利 = 售价 − 3。保本件数 = 60 ÷ 每件贡献毛利，向上取整。柱越长，需要卖的件数越多。",
        "哪组保本件数更少？这足以说明利润更高吗？还需要什么信息？"),
    "给数字排队 · 算法比较": (
        "两种算法都把同一列数字从小到大排列。冒泡法在一轮没有交换时提前停止，选择法每轮寻找最小值。",
        "输入顺序", ["近乎有序", "完全有序", "完全逆序", "交错排列"],
        "改变初始排列后，哪种算法的比较次数会变？",
        "只统计元素之间的大小比较和实际交换。横条比较两种算法的比较次数，不代表运行时间。",
        "换一组输入，哪项计数发生了变化？为什么不能只凭计数判断程序耗时？")
}
SIGNAL, PRICE, SORT = LESSONS


def counts(seq):
    a, b = list(seq), list(seq)
    c = s = u = v = 0
    for stop in range(len(a)-1, 0, -1):
        changed = False
        for i in range(stop):
            c += 1
            if a[i] > a[i+1]:
                a[i], a[i+1] = a[i+1], a[i]
                s += 1
                changed = True
        if not changed:
            break
    for i in range(len(b)-1):
        m = i
        for j in range(i+1, len(b)):
            u += 1
            if b[j] < b[m]:
                m = j
        if m != i:
            b[i], b[m] = b[m], b[i]
            v += 1
    return c, s, u, v


def calculate(key, param):
    if param not in LESSONS[key][2]:
        raise ValueError("未知参数")
    if key == SIGNAL:
        with (lab.HERE / "signal.csv").open(encoding="utf-8-sig") as stream:
            data = list(csv.DictReader(stream))
        values = [float(x["observed"]) for x in data]
        ref = [float(x["clean"]) for x in data]
        groups = [{"window":w} for w in LESSONS[key][2]]
        rows, indices, curves = series.moving(values, ref, groups, "V")
        row = rows[LESSONS[key][2].index(param)]
        return (f"{param} 点　RMSE {row['RMSE']['value']:.5f} V　标准差 {row['输出标准差']['value']:.5f} V",
                [curves[str(param)], [ref[i] for i in indices]])
    if key == PRICE:
        n = math.ceil(60/(param-3))
        return f"售价 {param} 元　每件贡献 {param-3} 元　保本 {n} 件", [("保本件数", n, 60)]
    seq = ["124356", "123456", "654321", "615243"][LESSONS[key][2].index(param)]
    c,s,u,v = counts(seq)
    return (f"{seq}　冒泡 {c} 比较 / {s} 交换　选择 {u} 比较 / {v} 交换",
            [("冒泡", c, 15), ("选择", u, 15)])


def suggested(question):
    if "保本" in question or "定价" in question:
        return PRICE
    if "排序" in question:
        return SORT
    return SIGNAL


def show(ui, parent, question, on_finish):
    from welcome import modal, label, btn, BG, BLUE
    win = modal(ui,"引导实验")
    top = tk.Frame(win, bg=BG)
    top.pack(fill="x")
    pick = ttk.Combobox(top, state="readonly", values=list(LESSONS), width=28)
    pick.pack(side="right")
    pick.set(suggested(question))
    label(top,"引导实验   /   先猜，再验证",14,True)
    body = tk.Frame(win,bg=BG)
    body.pack(fill="both", expand=True)
    def close():
        win.destroy()
        if parent is not ui.win:
            parent.grab_set()
    win.back = close

    def start(event=None):
        for w in body.winfo_children():
            w.destroy()
        key=pick.get()
        intro, variable, options, prompt, hint, reflection=LESSONS[key]
        def para(s):
            t=tk.Label(body,text=s,anchor="w",justify="left",wraplength=655,bg=BG,fg="#314762")
            t.pack(fill="x",pady=5)
            return t
        para(intro)
        label(body,"01　"+prompt,11,True,BLUE)
        guess=tk.Entry(body,relief="flat")
        guess.pack(fill="x",ipady=6,pady=6)
        status=para("写下预测或「还不确定」，再选择两组不同的参数。切换案例会清空未保存的输入。")
        bar=tk.Frame(body,bg=BG)
        bar.pack(fill="x")
        choice=ttk.Combobox(bar,values=options,state="readonly",width=13)
        choice.current(0)
        choice.pack(side="left",padx=6)
        labelbar=tk.Label(bar,text="02　"+variable,bg=BG)
        labelbar.pack(side="left",before=choice)
        records={}
        graph=tk.Canvas(body,height=132,bg="white",highlightthickness=0)
        graph.pack(fill="x",pady=6)
        graph.create_text(20,64,text="运行第一组后，这里会显示结果。",fill="#686772",anchor="w")
        result=para("")
        detail=para("")
        label(body,"03　"+reflection,10,True,BLUE)
        footer=tk.Frame(body,bg=BG)
        footer.pack(side="bottom",fill="x",pady=5)
        explanation=tk.Text(body,height=3,wrap="word",relief="flat",padx=8,pady=5)
        explanation.pack(fill="both",expand=True)

        def run():
            if not guess.get().strip():
                status.configure(text="请先写一句预测，答错也没关系。")
                return
            guess.configure(state="readonly")
            param=options[choice.current()]
            summary, values=calculate(key,param)
            records[param]=summary
            status.configure(text=f"已比较 {len(records)} 组。图中显示本组，下面列出首组与本组。保存时保留全部结果。")
            graph.delete("all")
            width=graph.winfo_width()-24
            if key==SIGNAL:
                for line,color in zip(values,("#315eb1","#06826a")):
                    graph.create_line(*[p for i,v in enumerate(line) for p in
                                      (12+i*width/(len(line)-1),66-v*29)],fill=color,width=2)
            else:
                for i,(name,n,limit) in enumerate(values):
                    y=36+55*i
                    graph.create_text(12,y,text=name,anchor="w")
                    right=98+(width-130)*n/limit
                    graph.create_rectangle(98,y-10,right,y+10,fill=("#315eb1","#06826a")[i],outline="")
                    graph.create_text(right+8,y,text=str(n),anchor="w")
            first=next(iter(records.values()))
            result.configure(text=first+("\n"+summary if first!=summary else ""))
            detail.configure(text=hint)
        def finish():
            text=explanation.get("1.0","end-1c").strip()
            if len(records)<2 or not text:
                status.configure(text="请跑完两组不同的参数，并写下自己的解释。")
                return
            content="\n".join(records.values())
            on_finish(f"\n\n## {key} · {datetime.now():%Y-%m-%d %H:%M}\n预测：{guess.get()}\n{content}\n我的解释：{text}\n")
            close()
        btn(bar,"运行本组",run).pack(side="left",padx=8)
        btn(footer,"保存到学习笔记",finish).pack(side="right")

    pick.bind("<<ComboboxSelected>>",start)
    start()
    return win
