"""Local, date-based milestones. No background timers or remote calls."""
from datetime import date, timedelta
import re

STEPS = {
    "explore": [
        ("翻看课程目录", "选一个让你好奇的现象"),
        ("写下一个疑问", "说明你想比较哪两种情况"),
        ("盘点手头资源", "列出可用材料和时间限制"),
        ("确定小课题", "用一句话写清对象、条件和观察结果")],
    "idea": [
        ("描述观察到的现象", "写清发生的情境，区分观察和猜测"),
        ("给想法配个对照", "说清和谁比、差别在哪"),
        ("确定验证方法", "写出可观测的指标和可用材料"),
        ("写下可检验的假设", "标出预期结果和一个反例")],
    "read": [
        ("用关键词检索文献", "记下检索式、日期和筛选理由"),
        ("阅读摘要搭框架", "写下研究问题和核心概念"),
        ("精读相关原始研究", "每篇记录出处、方法、数据和结论"),
        ("做一张文献对照表", "标出分歧和仍待核实的问题")],
    "experiment": [
        ("把假设拆成可测变量", "写出变量定义和测量方式"),
        ("设计最小可行实验", "列出对照、步骤、材料和所需时长"),
        ("先跑一次预实验", "记录过程、异常和方案调整"),
        ("按方案收集数据", "保留原始记录，标明单位与缺失值")],
    "write": [
        ("核对要求，确定选题", "写下中心问题和老师的交付要求"),
        ("列提纲，找证据", "每节写一个要点，标明来源或待查项"),
        ("完成初稿", "逐段核对论点、证据和引用出处"),
        ("通读并交稿", "核对篇幅、引用和格式，保留提交凭证")],
    "outcome": [
        ("整理展示材料", "写清贡献、关键证据和局限"),
        ("写口头稿", "计时讲完且符合规定时长"),
        ("预演并模拟提问", "记下难答的问题和对应证据"),
        ("按清单提交并备份", "核对文件版本并保留提交凭证")],
}


def deadline(raw, start):
    text = re.sub(r"(上午|下午|晚上)?(\d{1,2}点)?前?$", "", raw.strip())
    offsets = {"今天":0, "今晚":0, "明天":1, "明早":1, "明晚":1, "后天":2}
    if text in offsets:
        return start + timedelta(days=offsets[text])
    m = re.fullmatch(r"过?([一二两三四五六七八九十]|\d{1,3})(天|周|个星期)(后|内|时间)?", text)
    if m:
        n = m[1]
        count = int(n) if n.isdecimal() else "零一二三四五六七八九十".index(n.replace("两","二"))
        return start + timedelta(days=count * (1 if m[2]=="天" else 7))
    m = re.fullmatch(r"(下下|下|这|本)?(?:周|星期)([一二三四五六日天]?)", text)
    if m:
        day = "一二三四五六日".index((m[2] or "日").replace("天","日"))
        delta = day - start.weekday()
        weeks = {"下下":2, "下":1, "这":0, "本":0, None:int(delta<0)}
        return start + timedelta(days=delta + 7*weeks[m[1]])
    def digits(match):
        a,sep,b=match[0].partition("十")
        value=lambda c:"零一二三四五六七八九".index(c) if c else 0
        return str((value(a) or 1)*10+value(b) if sep else value(a))
    text=re.sub(r"[一二三四五六七八九]?十[一二三四五六七八九]?|[一二三四五六七八九]",digits,text)
    m = re.fullmatch(r"(?:(20\d\d)年)?(\d{1,2})月(\d{1,2})[日号]?", text)
    try:
        if m:
            month=int(m[2])
            year=int(m[1]) if m[1] else start.year+int(month<start.month)
            return date(year,month,int(m[3]))
        return date.fromisoformat(text)
    except ValueError:
        return None


def initialize(data, today):
    if "schedule" not in data:
        # Old projects have no reliable anchor for relative terms.
        data["schedule"] = {"start":today.isoformat(), "end":"", "progress":{}}
    return data["schedule"]


def create(brief, today):
    end = deadline(brief.get("due",""), today)
    return {"start":today.isoformat(), "end":end.isoformat() if end else "", "progress":{}}


# A project deadline spans later phases too. Values are suggested completion
# dates, not prerequisites for starting the next task.
EARLY = {"explore":("确定小课题",15,5), "idea":("确定可检验的假设",20,7),
         "read":("整理文献依据",45,35), "experiment":("完成实验与记录",60,60)}


def timeline(stage,start,end,today):
    if not end:
        return [],"未设交付日，按步骤推进即可。"
    if end<today:
        return [],"交付日 "+end.isoformat()+" 已过，请核对年份或调整日期。"
    start=min(start,today)
    days=(end-start).days
    left=(end-today).days
    if not left:
        return [("今天交付",end)],"今天截止。优先核对最低要求，保留提交凭证。"
    def at(percent):
        return start+timedelta(days=days*percent//100)
    marks=[]
    if stage in EARLY:
        title,pct,cap=EARLY[stage]
        # Long projects should still start with a prompt first decision.
        early=start+timedelta(days=min(cap,days*pct//100))
        marks.append((title,early))
        if stage in ("explore","idea"):
            marks.append(("收集材料与证据",at(55)))
    elif stage=="write":
        marks.append(("明确要求与提纲",at(30)))
    marks += [("完成预演" if stage=="outcome" else "完成初稿",at(80)),
              ("核对并提交",end-timedelta(days=1)),("最终截止",end)]
    if left<4:
        message="时间紧，部分步骤需同日完成。请优先缩小范围。"
    else:
        message="按自然日倒排，建议提前一天提交。"
    return marks,message


def milestones(data,today):
    schedule=initialize(data,today)
    start=date.fromisoformat(schedule["start"])
    end=date.fromisoformat(schedule["end"]) if schedule["end"] else None
    return timeline(data["stage"],start,end,today)


def plan(data, today):
    schedule = initialize(data, today)
    stage = data["stage"]
    key = data["kind"] if stage=="write" else stage
    done = schedule["progress"].setdefault(key,[False]*4)
    start=min(date.fromisoformat(schedule["start"]),today)
    marks,_=milestones(data,today)
    dates=[None]*4
    if marks:
        if len(marks)==1:
            dates=[today]*4
        elif stage in EARLY:
            finish=marks[0][1]
            dates=[start+timedelta(days=(finish-start).days*p//100) for p in (0,35,70,100)]
        else:
            dates=[start,start+timedelta(days=(marks[-1][1]-start).days*30//100),
                   marks[-3][1],marks[-2][1]]
    steps = STEPS[stage].copy()
    if stage=="write":
        brief = data.get("brief",{})
        if any(word in brief.get("material","") for word in ("初稿","草稿")):
            steps[0] = ("审阅已有草稿", "对照要求列出需要补写或修订的段落")
            steps[1] = ("检查结构与证据", "每节的核心观点都有可追溯的支撑")
            steps[2] = ("修订全文", "逐条处理缺项，标明未解决的问题")
        elif brief.get("major"):
            steps[0] = ("核对要求，确定选题", "从"+brief["major"][:12]+"选一个可回答的问题")
        if brief.get("length"):
            steps[3] = ("通读并交稿", "核对"+brief["length"][:12]+"要求、引用和格式，保留提交凭证")
    custom=schedule.get("custom",{}).get(key,{})
    for i in range(len(steps)):
        if str(i) in custom:
            steps[i]=tuple(custom[str(i)])
    return steps, dates, done


def customize(data, today, index, values):
    """Override one milestone for this stage or manuscript only."""
    steps,_,done=plan(data,today)
    if type(index) is not int or not 0<=index<len(steps) or done[index]:
        raise ValueError("请选择未完成的任务")
    key=data["kind"] if data["stage"]=="write" else data["stage"]
    custom=data["schedule"].setdefault("custom",{}).setdefault(key,{})
    if values is None:
        custom.pop(str(index),None)
        return
    if (not isinstance(values,list) or len(values)!=2 or
            not all(isinstance(v,str) and 0<len(v.strip())<=limit
                    for v,limit in zip(values,(36,100)))):
        raise ValueError("请填写任务（最多 36 字）和完成标准（最多 100 字）")
    custom[str(index)]=[v.strip() for v in values]
