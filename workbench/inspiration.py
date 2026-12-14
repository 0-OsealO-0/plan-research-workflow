"""Local starter studies. Time estimates refer to a first attempt only."""
import tkinter as tk
from tkinter import ttk
from typing import NamedTuple


class Topic(NamedTuple):
    field: str
    question: str
    tags: str
    equipment: str
    hours: int
    action: str
    metric: str


TOPICS = [
    Topic("电子信息","降噪时，细节也会被抹掉吗？","音乐 信号 降噪 音频 耳机","电脑",1,
          "打开「一键体验」，对比 5 点和 11 点窗。先猜哪个更接近参考波形。","RMSE 和输出标准差，注意两者排序是否一致"),
    Topic("电子信息","平均三个点和五个点，哪个更能保留短峰？","滤波 信号 波形 手算","纸笔",1,
          "写下 0、0、9、0、0。分别取中间三点和全部五点的均值。","中心峰值相对原值 9 的保留比例"),
    Topic("电子信息","手机横放和竖放，Wi-Fi 信号有差别吗？","无线 通信 网络 手机 wifi","手机",2,
          "若设备能显示 dBm，固定位置和接入点，交替横放、竖放各测十次。","各组信号强度中位数和范围，不用网速代替"),
    Topic("计算机","两种排序在近乎有序时表现一样吗？","算法 排序 编程 手算","纸笔",1,
          "用 1、2、4、3、5、6 手算带提前停止的冒泡排序和选择排序。","元素比较次数与交换次数，分别记录"),
    Topic("计算机","重复计算时，缓存能省多少时间？","编程 性能 Python 缓存 软件","电脑",2,
          "对同一组重复输入，交替运行带缓存和不带缓存的函数各五轮，每轮清空缓存。","核对输出一致后比较每轮耗时中位数"),
    Topic("计算机","提示词中给出格式样例，模型更容易按要求输出吗？","AI 人工智能 大模型 提示词","电脑",3,
          "写五条虚构通知，用同一模型在新会话中分别按有无格式样例提取日期和场地。","格式合规率与字段正确率分别计数"),
    Topic("文学","长句和短句如何改变一段景物描写的节奏？","文本 句法 节奏 文学 小说","纸笔",1,
          "将自己写的一段百字景物改成两个版本，保留相同意象，逐句标出标点。","平均句长和每百字标点数，不直接推断读者感受"),
    Topic("文学","同一场景换成第一人称，心理描写会增加吗？","写作 创意 叙事 故事","纸笔",2,
          "用第一、第三人称各写一段同样的相遇情节，先约定心理描写的判定规则。","每百字中直接描述心理活动的字数"),
    Topic("经济","给校园义卖摊定价，差一元会影响多少保本销量？","定价 成本 模拟 经济","纸笔",1,
          "设固定成本 60 元、单件成本 3 元，分别按 5 元和 6 元售价计算。","固定成本除以单件贡献毛利，向上取整；不预测需求"),
    Topic("经济","满减与打折，哪种方案对小额订单更划算？","数据 折扣 表格 消费","电脑",2,
          "自造 20 笔 20 至 200 元的订单，分别算满 100 减 15 和全场九折。","按订单金额分组，比较实际节省金额"),
    Topic("心理","分类记忆能帮我回忆更多词吗？","记忆 自我观察 认知 学习","纸笔",2,
          "准备四组不同但难度相近的词表，按分类、原序、原序、分类等时记忆与回忆。","每份正确回忆比例，只描述自己本次表现"),
    Topic("心理","复习时，先回忆和直接重读有什么不同？","学习 笔记 复习","手机",2,
          "选两组难度相近的个人笔记，各复习十分钟，一组先回忆，一组直接重读。","隔天答对比例，另换内容交换方法再测"),
    Topic("设计","图标放大后，小尺寸下哪些细节最先消失？","视觉 图标 手绘 设计","纸笔",1,
          "把自己的图标画成 1 厘米和 3 厘米两版，对照列出仍能分开的线条与留白。","可分辨的独立间隙数量，记录绘制误差"),
    Topic("设计","同一页正文，字号变大时一屏能读到多少字？","排版 可读性 字号 网站","电脑",1,
          "在固定宽高的页面把同一篇文字设成 14 和 18 像素，固定行距与边距。","首屏完整可见字数，不能据此判断阅读速度"),
    Topic("设计","夜景照片的暗部是否比亮部更不稳定？","摄影 影像 照片 夜景 手机","手机",2,
          "固定机位与曝光拍同一静物五次，若有取色工具，记录亮暗两处固定位置的灰度。","每个位置五次读数的范围，避免移动和闪烁光源"),
]


def rank(profile, interest="", field="全部学科", device="全部设备", hours=4):
    major = {"ee":"电子信息","cs":"计算机"}.get(profile.get("major"),profile.get("major"))
    direction = {"comm":"电子信息"}.get(profile.get("direction"),profile.get("direction"))
    text = (interest or profile.get("interest","")).lower()
    ranked = []
    for t in TOPICS:
        if field not in ("全部学科", t.field) or device not in ("全部设备", t.equipment) or t.hours > hours:
            continue
        reasons = []
        score = 0
        matches = [x for x in [t.field,*t.tags.split()] if x.lower() in text]
        if matches:
            reasons.append("兴趣 · "+matches[0])
            score += 10 + min(3,len(matches))
        if t.field == major:
            reasons.append("专业相近")
            score += 3
        if t.field == direction:
            reasons.append("方向相近")
            score += 2
        ranked.append((score,t,"　".join(reasons) or "自由探索"))
    return sorted(ranked,key=lambda x:(-x[0],x[1].hours,x[1].field!="经济"))


def seed(topic):
    return {"text":f"## 我想弄明白的问题\n{topic.question}\n\n## 第一次尝试\n{topic.action}\n\n"
            f"## 记录什么\n{topic.metric}\n\n## 我原先的猜测\n\n## 实际观察与下一步\n",
            "done":[False]*3}


def picker(parent, profile, text, selected):
    from welcome import label, btn, BG, BLUE
    head=tk.Frame(parent,bg=BG)
    head.pack(fill="x",pady=4)
    label(head,"科研灵感广场",12,True,BLUE)
    options=tk.Frame(parent,bg=BG)
    options.pack(fill="x")
    tk.Label(options,text="兴趣词",bg=BG).pack(side="left")
    interest=ttk.Entry(options,width=15)
    interest.insert(0,profile.get("interest",""))
    interest.pack(side="left")
    def combo(items,index=0):
        c=ttk.Combobox(options,values=items,state="readonly",width=11)
        c.current(index)
        c.pack(side="left",padx=3)
        return c
    field=combo(["全部学科",*dict.fromkeys(t.field for t in TOPICS)])
    device=combo(["全部设备","纸笔","手机","电脑"])
    budget=combo(["≤ 1 小时","≤ 2 小时","≤ 3 小时","≤ 4 小时"],
                 {"2-3":1,"1":0,"2":1,"3":2}.get(profile.get("hours"),3))
    count=label(parent,"",9,fg=BLUE)
    box=tk.Frame(parent,bg=BG)
    box.pack(fill="both",expand=True)
    listing=tk.Listbox(box,height=5,relief="flat",exportselection=False,activestyle="none",
                       selectbackground=BLUE,selectforeground="white")
    bar=ttk.Scrollbar(box,command=listing.yview)
    listing.config(yscrollcommand=bar.set)
    bar.pack(side="right",fill="y")
    listing.pack(fill="both",expand=True)
    note=tk.Label(parent,bg="white",justify="left",anchor="w",wraplength=635,padx=9,pady=7)
    note.pack(fill="x",pady=6)
    rows=[]
    def choose(event=None):
        if not listing.curselection():
            return
        _,t,why=rows[listing.curselection()[0]]
        selected.set(t.question)
        note.config(text=f"{why}　 /　{t.equipment}　 /　首轮约 {t.hours} 小时\n第一步　{t.action}\n记录　{t.metric}")
    def refresh(event=None):
        rows[:]=rank(profile,interest.get().strip() or text.get("1.0","end").strip(),
                     field.get(),device.get(),budget.current()+1)
        listing.delete(0,"end")
        count.config(text=f"试试「摄影」「音乐」「记忆」　 ·　{len(rows)} 个候选　 ·　兴趣优先，估时仅供参考")
        for _,t,_ in rows:
            listing.insert("end",f"  {t.field}　 /　 {t.question}")
        if rows:
            listing.selection_set(0)
            choose()
        else:
            selected.set("")
            note.config(text="暂无符合条件的课题。试试放宽设备或时间限制。")
    btn(options,"重新推荐",refresh).pack(side="right")
    for c in (field,device,budget):
        c.bind("<<ComboboxSelected>>",refresh)
    interest.bind("<Return>",refresh)
    listing.bind("<<ListboxSelect>>",choose)
    refresh()
