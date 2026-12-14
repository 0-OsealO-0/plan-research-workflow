"""Offline learning map and dated, project-local research journal."""
from datetime import date, timedelta
import tkinter as tk
from tkinter.scrolledtext import ScrolledText

import inspiration
import projects as lab

# Keyed by the first tag and field, not by the recommendation order.
CONCEPTS = {
    "音乐": ("均方根误差", "把每个点与干净波形的差平方，求平均后开平方。", "平滑后起伏变小，误差一定更小吗？", "不一定。输出全为零也很平滑，却可能丢掉有用信号。"),
    "滤波": ("滑动平均", "把相邻几个数取平均。邻居越多，单个尖峰对平均值的影响越小。", "0、0、9、0、0 的中心取三点和五点均值分别是多少？", "三点为 3，五点为 1.8。若尖峰有意义，平滑也会造成损失。"),
    "无线": ("接收功率", "dBm 表示功率水平。读数受位置、方向和周围环境影响。", "−50 和 −70 dBm 哪个更强？", "−50 dBm 更强。它不直接代表网速，不能用下载速度代替。"),
    "算法": ("比较次数", "排序时每次比较两个元素的大小都记一次，交换另计。", "比较次数少就一定更快吗？", "不一定，交换、访存和实现也会影响耗时。"),
    "编程": ("缓存命中", "把之前的结果存起来，再遇到同一输入时尝试复用。", "缓存一定让程序更快吗？", "不一定。输入不重复时，额外的查询和存储也有成本。"),
    "AI": ("格式与正确性", "输出结构符合要求和填写的事实正确是两件事。", "JSON 能解析，日期写错了，怎么计分？", "若字段符合格式则格式合格，日期正确性不合格。两项分开统计。"),
    "文本": ("句长与节奏", "用每句字数和标点密度描述文字的结构，先统一如何划分句子。", "平均句长一样，节奏也一样吗？", "两句各十字与一句五字一句十五字均值相同，分布却不同。"),
    "写作": ("叙述视角", "第一人称从“我”的位置叙述。叙述人称和心理描写的多少可以分别观察。", "出现“我”就算心理描写吗？", "“我走进教室”描述动作；“我担心迟到”直接表达心理。"),
    "定价": ("保本销量", "当售价高于单位变动成本，每件差额可用于抵扣固定成本。", "固定成本 60 元，每件卖 5 元、成本 3 元，至少卖几件保本？", "60 ÷ (5 − 3) = 30 件。结果若有小数，需要向上取整。"),
    "数据": ("优惠门槛", "满减跨过门槛才生效，按比例打折则随金额变化。", "满 100 减 15 和九折，哪种在 150 元时更省？", "都省 15 元。换到 99 元或 100 元再比较。"),
    "记忆": ("提取线索", "类别可能像抽屉上的标签，帮助回忆其中的词。效果需要自己检验。", "为什么不把同一张词表连续背两次？", "第二次已经熟悉词表，难以判断进步来自分类还是练习。"),
    "学习": ("主动回忆", "合上笔记尝试复述，再核对遗漏。重读则直接再次阅读原文。", "为什么要交换两组材料的复习方法？", "不同内容本身可能有难易之分。另换材料并轮换方法可减少偏差。"),
    "视觉": ("负空间", "图形笔画之间的留白会影响缩小时细节能否分开。", "只拉宽图标再比较，会多改变什么？", "长宽比也变了。应等比例缩放，保持观察距离一致。"),
    "排版": ("首屏容量", "固定显示区域内，不滚动能完整看到的文字数可以衡量信息容量。", "一屏放得下更多字就更好读吗？", "不能据此判断，阅读速度和理解程度需要另外测量。"),
    "摄影": ("灰度波动", "同一位置多次拍摄的像素亮度可能有变化。暗部也可能因过暗而被截断。", "五次都读到零，能说明没有噪声吗？", "不能。暗部细节可能已丢失，先检查曝光和取样位置。"),
}

GENERAL = ("可检验的问题", "把好奇心写成一个能用材料或观察回答的问题。",
           "怎样知道问题太大？", "如果说不出观察对象、范围和判断依据，先缩小到一个例子。")


def plan(question):
    t = next((x for x in inspiration.TOPICS if x.question == question), None)
    intro = CONCEPTS.get(t.tags.split()[0], GENERAL) if t else GENERAL
    action = t.action if t else "选一份与问题有关的材料或一个例子，记录来源、日期与关键内容。"
    metric = t.metric if t else "记录支持和不支持原观点的证据，标明出处。"
    return [
        (*intro, "用自己的话回答自测题，写下你对结果的猜测。", "一句解释和一个待检验的猜测"),
        ("公平比较", "先说清两种情况有什么不同、什么应保持不变。", "若同时改变两个条件，差异归因给谁？",
         "通常无法单独归因。列出混杂因素，或一次只改变一个条件。",
         "为这个问题写下比较对象、变化条件和需要保持一致的条件。", "一份简短的比较方案"),
        ("首次尝试", "先小规模试做，保留原始记录，失败也有价值。", "拿不到原计划的数据怎么办？",
         "记下实际限制，调整方案。不要补造数据。", action, "原始记录或材料出处，注明实际条件"),
        ("衡量结果", "先按统一口径整理记录，再对比差异。", "一个数字能代表全部情况吗？",
         "还应记录范围、单位、样本数量和例外。", metric, "一张对比表或两条有出处的观察"),
        ("解释与复盘", "将看见的现象、可能的解释和不能下的结论分开。", "一次结果符合猜测就能证明规律吗？",
         "只能描述本次条件下的观察。改变材料或条件再试。", "对照第一天的猜测，用证据解释结果，再提出一个反例。",
         "三句话：发现、局限、下一个问题"),
    ]


def current(state):
    return next((i for i,x in enumerate(state["tasks"]) if not x["done"]), 4)


def open_plan(project, question, today=None):
    path = project / "learning.json"
    if path.exists():
        return lab.read(path)
    start = today or date.today()
    return dict(question=question, tasks=[dict(due=str(start+timedelta(days=i)), node=node,
                done=False, note="") for i,node in enumerate(plan(question))], journal={})


def save(project, state, i, note, done, today=None):
    item = state["tasks"][i]
    if item["note"] != note or item["done"] != done:
        item.update(note=note, done=done)
        day = str(today or date.today())
        state["journal"].setdefault(day, {})[str(i)] = dict(note=note, done=done)
    lab.write(project/"learning.json", state)


def show(ui, parent, project):
    from welcome import btn, label, modal, BG, BLUE
    question = lab.read(project/"project.json")["question"]
    state = open_plan(project, question)
    win = modal(ui, "知识地图与每日任务", "850x650")
    win.minsize(700, 540)
    label(win, "知识地图   /   五日研究练习", 15, True)
    tk.Label(win, bg=BG, text=state["question"][:110], wraplength=665, justify="left",
             anchor="w").pack(fill="x")
    if question != state["question"]:
        label(win, "项目问题已变更，此处保留初始问题的练习。", fg="#995323")
    nav = tk.Frame(win, bg=BG)
    nav.pack(fill="x", pady=10)
    footer = tk.Frame(win, bg=BG)
    footer.pack(side="bottom", fill="x", pady=6)
    buttons = []
    selected = current(state)
    done = tk.BooleanVar()
    info = label(win, "", fg=BLUE)
    body = tk.Frame(win, bg="white", padx=14, pady=8)
    body.pack(fill="x", pady=6)
    def line(color):
        w = tk.Label(body, bg="white", fg=color, anchor="w", justify="left", wraplength=640)
        w.pack(fill="x", pady=3)
        return w
    concept, test, answer, task, output = [line(c) for c in ("#192941",BLUE,"#087769","#192941","#425779")]
    reveal = btn(body, "查看参考答案", lambda:answer.configure(text=state["tasks"][selected]["node"][3]))
    reveal.pack(anchor="w")
    row = tk.Frame(win, bg=BG)
    row.pack(fill="x")
    tk.Checkbutton(row, text="本步已完成", variable=done, bg=BG).pack(side="right")
    label(row, "我的回答与观察   ·   切换或关闭时自动保存", 10, True)
    notes = ScrolledText(win, height=5, wrap="word", relief="flat", padx=10, pady=8)
    notes.pack(fill="both", expand=True)
    def persist():
        save(project, state, selected, notes.get("1.0","end-1c"), done.get())
    def display(i):
        nonlocal selected
        selected = i
        item = state["tasks"][i]
        count = sum(x["done"] for x in state["tasks"])
        for n,b in enumerate(buttons):
            x = state["tasks"][n]
            b.configure(text=("✓ " if x["done"] else f"{n+1}  ")+x["node"][0],
                        bg=BLUE if n==i else "#087769" if x["done"] else "#415776")
        info.configure(text=f"第 {i+1} 天   /   建议日期 {item['due']}    ·    完成 {count}/5    ·    可提前或顺延")
        title, definition, quiz, _, action, deliver = item["node"]
        concept.configure(text=title+"　"+definition)
        test.configure(text="先想一想　"+quiz)
        answer.configure(text="")
        task.configure(text="动手做　"+action)
        output.configure(text="留下什么　"+deliver)
        done.set(item["done"])
        notes.delete("1.0","end")
        notes.insert("1.0",item["note"])
    def jump(i=None):
        persist()
        display(current(state) if i is None else i)
    def close():
        persist()
        win.destroy()
        parent.grab_set()
    def history():
        persist()
        panel=modal(ui,"每日记录","690x480")
        text=ScrolledText(panel,wrap="word")
        text.pack(fill="both",expand=True)
        for day, entries in sorted(state["journal"].items(), reverse=True):
            for n,x in sorted(entries.items()):
                text.insert("end", f"{day}　{state['tasks'][int(n)]['node'][0]}　"
                            + ("已完成" if x["done"] else "进行中")+"\n"+x["note"]+"\n\n")
        if not state["journal"]:
            text.insert("end","写下第一条观察后，这里会按日期保存当天每一步的最新记录。")
        text.configure(state="disabled")
        panel.protocol("WM_DELETE_WINDOW",lambda:(panel.destroy(),win.grab_set()))
    for i in range(5):
        b=btn(nav,"",lambda i=i:jump(i))
        b.configure(padx=3)
        b.pack(side="left",expand=True,fill="x",padx=2)
        buttons.append(b)
    def guided_lab():
        import guided
        persist()
        def append(content):
            notes.insert("end",content)
            notes.see("end")
            persist()
        guided.show(ui,win,state["question"],append)
    win.start_guided = guided_lab
    btn(footer,"引导实验",guided_lab,"#087769").pack(side="left",padx=4)
    btn(footer,"每日记录",history,"#415776").pack(side="left")
    btn(footer,"保存并返回",close,"#415776").pack(side="right")
    btn(footer,"保存并继续未完成任务",jump).pack(side="right",padx=8)
    win.protocol("WM_DELETE_WINDOW",close)
    persist_initial = project / "learning.json"
    if not persist_initial.exists():
        lab.write(persist_initial, state)
    display(selected)
    return win
