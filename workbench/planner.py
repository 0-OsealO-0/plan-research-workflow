"""Local, date-based milestones. No background timers or remote calls.

The percentages and caps below are explicitly heuristic planning defaults for
students, not measured productivity or scientific claims. They describe how
much of the available calendar span to spend in the current phase before
protecting later evidence, writing and submission time.
"""
from datetime import date, timedelta
import re

import journey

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

# Kept for Beta 0.1.1 callers: these stages feed the draft rather than already
# representing a draft or completed result.
EARLY = frozenset(("explore", "idea", "read", "experiment"))

# Built-in alternatives replace generic steps only when the current progress
# can skip work in those steps. Existing user overrides are still applied last.
DATA_STEPS = [
    ("核对已有数据", "选择 CSV，确认每行的含义、观测列和单位"),
    ("选择比较方法", "确认数据顺序有意义，再设置移动平均窗口和可选参考列"),
    ("比较实验结果", "切换比较基准，记录指标差值和有效样本数"),
    ("把证据带入报告", "将指标加入实验记录，写下结论并关联原句"),
]
DRAFT_STEPS = [
    ("审阅已有草稿", "对照要求列出需要补写或修订的段落"),
    ("检查结构与证据", "每节的核心观点都有可追溯的支撑"),
    ("修订全文", "逐条处理缺项，标明未解决的问题"),
    ("通读并交稿", "核对篇幅、引用和格式，保留提交凭证"),
]
LITERATURE_CHECK_STEPS = [
    ("核对文献中的证据", "确认哪些结论有可追溯的数据或原始研究支持"),
    ("区分证据类型", "把原始研究、综述结论和个人推测分开记录"),
    ("整理对照表", "按研究问题、方法、样本和结论并排比较"),
    ("记录待核实之处", "标出引用、数据口径或结论不一致的地方"),
]

# early: (stage finishing target as % of available calendar span, day cap).
# experiment_data is used only for the experiment stage with existing data.
# draft_pct / review_pct / revision_pct / outcome_pct are completion anchors
# measured from the same start as the available span. No stage percentage is
# added to another: each row describes a different starting point.
KIND_POLICIES = {
    "课程报告": {
        "early": {"explore": (18, 5), "idea": (18, 5), "read": (25, 10),
                  "experiment": (35, 14), "experiment_data": (25, 10)},
        "evidence_pct": 52, "draft_pct": 78, "review_pct": 22,
        "revision_pct": 68, "outcome_pct": 78, "check_days": 2,
        "note": "假设这是短周期、以完成课程要求为目标的任务：先收窄问题，把时间放在可得证据、初稿与检查上，不按学位论文的篇幅铺开。",
    },
    "毕业论文": {
        "early": {"explore": (15, 21), "idea": (20, 21), "read": (35, 45),
                  "experiment": (45, 90), "experiment_data": (32, 40)},
        "evidence_pct": 50, "draft_pct": 80, "review_pct": 22,
        "revision_pct": 72, "outcome_pct": 78, "check_days": 3,
        "note": "假设毕业论文需要较完整的研究过程：给选题、阅读和实验更长的早期窗口，同时用天数上限防止长期项目把前期拉得过长。",
    },
    "实验报告": {
        "early": {"explore": (15, 3), "idea": (15, 3), "read": (20, 7),
                  "experiment": (50, 21), "experiment_data": (30, 10)},
        "evidence_pct": 48, "draft_pct": 76, "review_pct": 20,
        "revision_pct": 70, "outcome_pct": 75, "check_days": 2,
        "note": "假设实验报告以数据为核心：无数据时把主要时间给实验与记录；已有数据时明显缩短实验阶段，转为核对、分析和写报告。",
    },
    "开题报告": {
        "early": {"explore": (15, 10), "idea": (20, 10), "read": (40, 28),
                  "experiment": (35, 21), "experiment_data": (25, 10)},
        "evidence_pct": 52, "draft_pct": 82, "review_pct": 24,
        "revision_pct": 72, "outcome_pct": 80, "check_days": 2,
        "note": "假设开题报告的重点是问题、文献依据、技术路线与可行性，不要求完成整套研究；实验阶段只作小规模预试或可行性核验。",
    },
    "文献综述": {
        "early": {"explore": (15, 7), "idea": (15, 7), "read": (50, 45),
                  "experiment": (15, 5), "experiment_data": (15, 5)},
        "evidence_pct": 48, "draft_pct": 78, "review_pct": 24,
        "revision_pct": 74, "outcome_pct": 78, "check_days": 2,
        "note": "假设文献综述以检索、证据比较和综合为主，不要求新做实验；把主要时间给阅读整理与论证，只留少量时间核验文献中的证据。",
    },
    "学术论文": {
        "early": {"explore": (15, 14), "idea": (20, 14), "read": (35, 35),
                  "experiment": (45, 75), "experiment_data": (32, 21)},
        "evidence_pct": 52, "draft_pct": 80, "review_pct": 22,
        "revision_pct": 72, "outcome_pct": 78, "check_days": 3,
        "note": "假设学术论文需要较完整的研究和较严格的交付检查：各阶段保留研究窗口，长周期同样限制早阶段拖延，并多留一点最终核查时间。",
    },
}
TIGHT_DAYS = {"课程报告": 3, "毕业论文": 7, "实验报告": 3,
              "开题报告": 5, "文献综述": 5, "学术论文": 7}
ASSUMPTIONS = [
    "日期按自然日倒排，起点沿用项目开始日，普通重开不移动起点；已过去的时间不额外延长计划，剩余建议仍按原跨度比例与阶段上限给出。",
    "这些日期是本地经验规则给出的建议，不是对个人效率、工作量或成功率的预测，也不是科学结论；可在创建后调整任务，但计划不会自动改动最终交付日。",
    "已有实验数据会跳过完整实验设计与采集，改为核对、分析和记录；已有初稿会跳过“完成初稿”，把时间放在审阅、补证、修订和提交。",
    "短期限会压缩阶段时间与交稿前缓冲；重新打开旧项目不会清空已有进度或自定义任务。",
]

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


def _policy(kind):
    return KIND_POLICIES.get(kind, KIND_POLICIES["课程报告"])


def has_data(data):
    """Whether the user explicitly reports existing experimental data/results."""
    return journey.data_status(data) == "yes"


def has_draft(data):
    """Whether the user explicitly reports an existing draft, not its absence."""
    return journey.draft_status(data) == "yes"


def draft_status(data):
    return journey.draft_status(data)


def data_status(data):
    return journey.data_status(data)


def material_status(data):
    return journey.material_status(data)


def _reviewing(data):
    """Whether planning should focus on an existing draft.

    Writing reviews any known draft. Earlier phases also switch to the review
    track when the project's task text explicitly reports one. A request-less
    Beta 0.1.1 preview/summary keeps its stage-first projection; warnings can
    still react to a draft recorded only in brief.material.
    """
    stage=data.get("stage")
    if stage=="outcome" or not has_draft(data):
        return False
    return stage=="write" or bool((data.get("request") or "").strip())


def _steps(data):
    stage, brief = data["stage"], data.get("brief", {}) or {}
    steps = [tuple(step) for step in STEPS[stage]]
    if _reviewing(data):
        steps = [tuple(step) for step in DRAFT_STEPS]
    elif stage == "write":
        if brief.get("major"):
            steps[0] = ("核对要求，确定选题", "从"+brief["major"][:12]+"选一个可回答的问题")
        if brief.get("length"):
            steps[3] = ("通读并交稿", "核对"+brief["length"][:12]+"要求、引用和格式，保留提交凭证")
    elif stage == "experiment":
        if data.get("kind") == "文献综述":
            steps = [tuple(step) for step in LITERATURE_CHECK_STEPS]
        elif has_data(data):
            steps = [tuple(step) for step in DATA_STEPS]
    return steps


def plan(data, today):
    schedule = initialize(data, today)
    stage = data["stage"]
    key = data["kind"] if stage=="write" else stage
    done = schedule.setdefault("progress", {}).setdefault(key,[False]*4)
    start=min(date.fromisoformat(schedule["start"]),today)
    marks,_=milestones(data,today)
    dates=[None]*4
    draft_exists=_reviewing(data)
    if marks:
        if len(marks)==1:
            dates=[today]*4
        elif draft_exists:
            # Keep the start anchor compatible with Beta 0.1.1; the UI labels
            # a first step due today as "现在开始", not as a completion date.
            dates=[start,marks[0][1],marks[1][1],marks[2][1]]
        elif stage in ("explore","idea","read","experiment"):
            finish=marks[0][1]
            dates=[start+timedelta(days=(finish-start).days*p//100) for p in (0,35,70,100)]
        else:
            # No-draft writing and outcome both lead with preparation anchors,
            # then complete at the rehearsal/draft milestone and submit target.
            check_day=marks[-2][1]
            dates=[start,start+timedelta(days=(check_day-start).days*30//100),
                   marks[0 if stage=="outcome" else 1][1],check_day]
    steps = _steps(data)
    custom=schedule.get("custom",{}).get(key,{})
    for i in range(len(steps)):
        if str(i) in custom:
            steps[i]=tuple(custom[str(i)])
    return steps, dates, done


def first_action(data, today=None, steps=None, done=None):
    """The single first action shared by preview, creation and reopening.

    `target` describes the real destination, not just a label: word opens the
    one preview/confirm importer, csv reveals and focuses the local CSV input,
    and text places the caret in the current research notebook. A reviewer can
    therefore test the same structured instruction the student sees.
    """
    if today is None:
        today = date.today()
    if steps is None or done is None:
        steps, _, done = plan(data, today)
    stage = data["stage"]
    kind = data.get("kind", "课程报告")
    def action(target, label, tip):
        return {"target": target, "label": label, "tip": tip}
    # This is exactly the planner's existing-draft track. Selecting another
    # active stage does not silently turn an existing draft back into a blank
    # one; outcome is the exception because it plans presentation, not writing.
    if _reviewing(data):
        return action("word", "导入已有初稿",
            "你提到已有初稿。先导入 Word 预览，确认后才会写入当前正文。也可以先在正文里继续修改已有内容。")
    draft = draft_status(data) if stage == "write" else "unknown"
    if stage == "write":
        if draft == "partial":
            return action("text", "接着写正文",
                "你已写了部分内容，但还没有完整初稿。已写的内容会保留，先接着补一句你最想回答的问题。")
        if draft == "absent":
            return action("text", "写第一句",
                "先从零写第一句，说清你想回答的问题。暂时不用准备 Word 文件。")
        return action("text", "写第一句",
            "还没说明是否有初稿。可以先从第一句写起；如果已有完整初稿，再导入 Word 预览。")
    if stage == "experiment":
        if kind == "文献综述":
            return action("text", "核对文献中的证据",
                "文献综述不要求重新做实验或导入 CSV。先打开研究笔记，记下一条来源、方法与结论。")
        state = data_status(data)
        if state == "yes":
            return action("csv", "导入已有数据",
                "你提到已有数据。先核对观测列和单位；移动平均适合按时间或顺序排列的数值序列，确认后才开始本地分析。")
        if state == "absent":
            return action("text", "记录实验设想",
                "你提到还没有实验数据，先不用导入 CSV。打开研究笔记，写下想改变的条件、要观察的结果和怎么测量。")
        return action("text", "记录实验设想",
            "先打开研究笔记写下实验设想。如果其实已有数据，保存后切回实验阶段也可以导入 CSV。")
    if stage == "outcome":
        return action("text", "整理成果",
            "先打开研究笔记，写下你已经完成的工作、掌握的证据和还不确定的部分，再准备展示。")
    return action("text", "记下第一条观察" if stage == "explore" else "开始记录",
        "打开研究笔记，写下一个你真正遇到的现象或想法；先把已有材料和最想弄清的一件事记下来。")


def _stage_title(stage, kind, data_exists):
    if stage=="explore":
        return "确定小课题"
    if stage=="idea":
        return "确定可检验的假设"
    if stage=="read":
        return "整理文献依据"
    if stage=="experiment":
        if kind=="文献综述":
            return "完成证据核验"
        if data_exists:
            return "完成数据分析与记录"
        if kind=="开题报告":
            return "完成可行性预试"
        return "完成实验与记录"
    if stage=="write":
        return "完成草稿审阅" if data_exists else "完成初稿"
    return "完成预演"


# A project deadline spans later phases too. Values are suggested completion
# dates, not prerequisites for starting the next task. These function
# signatures stay compatible with Beta 0.1.1 callers; richer context is optional.
def timeline(stage,start,end,today,kind="课程报告",data=None):
    if stage not in STEPS:
        raise ValueError("请选择研究阶段")
    if data is None:
        data = {"stage":stage,"kind":kind,"brief":{},"schedule":{}}
    kind = data.get("kind", kind)
    policy = _policy(kind)
    data_exists = has_data(data)
    draft_exists = _reviewing(data)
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
    # Never let an anchor cross the final deadline or the submission check.
    # On very short deadlines the gap is compressed to one day before hand-in.
    buffer=min(policy["check_days"], max(1, days-2))
    check_target=end-timedelta(days=buffer)
    def prep(percent=100, cap=None):
        target=at(percent)
        if cap is not None:
            target=min(target,start+timedelta(days=cap))
        return min(max(start,target),check_target)
    marks=[]
    if draft_exists:
        review=prep(policy["review_pct"])
        revision=min(max(review,prep(policy["revision_pct"])),check_target)
        marks.append(("完成草稿审阅",review))
        marks.append(("补充证据并修订",revision))
    elif stage in ("explore","idea","read","experiment"):
        key=stage+"_data" if stage=="experiment" and data_exists else stage
        pct,cap=policy["early"][key]
        finish=prep(pct,cap)
        marks.append((_stage_title(stage,kind,data_exists),finish))
        if stage in ("explore","idea"):
            evidence=max(finish,prep(policy["evidence_pct"]))
            marks.append(("收集材料与证据",min(evidence,check_target)))
        # Even when the student is still exploring, show the downstream draft
        # checkpoint so the preview explains the whole path to hand-in.
        draft=max(marks[-1][1],prep(policy["draft_pct"]))
        marks.append(("完成初稿",min(draft,check_target)))
    elif stage=="write":
        marks.append(("明确要求与提纲",prep(30)))
        marks.append(("完成初稿",prep(policy["draft_pct"])))
    else:  # outcome
        marks.append(("完成预演",prep(policy["outcome_pct"])))
    marks += [("核对并提交",check_target),("最终截止",end)]
    if left<4:
        message="时间紧，部分步骤需同日完成。请优先缩小范围，并核对老师的最低交付要求。"
    else:
        message=f"按自然日倒排；交稿前建议留出最多 {buffer} 天做最终核查与缓冲。日期是经验估计，可随进度调整。"
    return marks,message


def milestones(data,today):
    schedule=initialize(data,today)
    start=date.fromisoformat(schedule["start"])
    end=date.fromisoformat(schedule["end"]) if schedule["end"] else None
    return timeline(data["stage"],start,end,today,data=data)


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


def policy_explain(data,today):
    """Plain-language account of the heuristic used, not a scientific claim."""
    stage=data["stage"]
    kind=data.get("kind","课程报告")
    policy=_policy(kind)
    state=""
    if _reviewing(data):
        state=(f"{kind} · 已有初稿：跳过“完成初稿”，约在前 {policy['review_pct']}% "
               f"完成草稿审阅，前 {policy['revision_pct']}% 完成补证与修订，重点放在审阅、证据、修改和交付上。")
    elif stage in ("explore","idea","read","experiment"):
        key=stage+"_data" if stage=="experiment" and has_data(data) else stage
        pct,cap=policy["early"][key]
        state=(f"{kind} · 当前是“{journey.STAGES[stage][0]}”：本阶段建议在可用时间跨度的 "
               f"{pct}% 内收束，且最多投入 {cap} 天，取较早者；之后继续为证据、初稿和提交留时间。")
        if stage=="experiment":
            if kind=="文献综述":
                state+=" 文献综述通常不要求新做完整实验，本阶段只安排证据核验；如果阶段选错了，可以在创建后改到文献阅读或写作。"
            elif has_data(data):
                state+=" 已识别到已有实验数据：跳过完整实验设计与采集，把时间用于核对、分析和记录已有证据。"
            elif kind=="开题报告":
                state+=" 开题报告重点是把问题、路线和可行性说清；实验阶段只安排小规模预试，不追求完整结果。"
        elif has_data(data) and kind!="文献综述":
            state+=" 已识别到已有实验数据：后续会跳过完整实验设计与采集，只需整理分析并带入文稿。"
    elif stage=="write":
        state=(f"{kind} · 尚无初稿：约在前 {policy['draft_pct']}% 的时间完成初稿；"
               "在此之前先核对要求、搭提纲并找证据。")
    else:
        state=(f"{kind} · 已有阶段成果：约在前 {policy['outcome_pct']}% 的时间完成展示材料与预演，"
               "不把时间重新花在从零做研究和写初稿上。")
    return " ".join([state, policy["note"],
                     "以上是本地经验规则，不是对科研工作量或成功率的科学结论。",
                     f"交稿前最多预留 {policy['check_days']} 天做最终核查与缓冲；距截止不足时会压缩。" ])


def _w(level,title,text,actions):
    return {"level":level,"title":title,"text":text,"actions":list(actions)}


def _zero_warning(kind,stage,data_ok,draft):
    if stage=="outcome":
        return _w("urgent","今天截止，已进入成果整理",
                  "你已有阶段成果，不用从零重做研究。先确认老师的提交格式和截止时刻，把已有证据讲清楚，才是今天的优先事项。",
                  ["只整理最有说服力的证据、展示材料或讲稿，按最低要求先完成可交付版本。",
                   "核对文件格式与版本，导出后打开检查并备份；不要到最后才处理提交入口。",
                   "如果确实无法按时备齐，马上和老师说明现状，询问补交或调整范围；保留沟通和提交凭证。"])
    if draft and stage in ("explore","idea"):
        return _w("urgent","今天截止，已有初稿但阶段仍选在选题阶段",
                  "你已经提到有初稿，不必从选题或实验重走一遍。今天先确认这份初稿离交付要求还差什么。",
                  ["对照老师要求列出必须修改的几处硬伤，例如缺失章节、数字或引用不一致。",
                   "修改后导出并备份；若初稿尚未完成，先交能交的部分，并向老师说明未完成之处。",
                   "在项目里把阶段切到“我要写论文或报告”或“我已经有成果”，之后的建议才会匹配你手头的材料。"])
    if draft and stage in ("read","experiment"):
        return _w("urgent","今天截止，已有初稿但仍在补充材料",
                  "你已经提到有初稿，今天不必重走完整实验或从零阅读。先核对这份稿子离老师的要求还差什么，只补影响交付的关键证据。",
                  ["对照老师要求审阅已有草稿，列出缺章节、数字不一致或引用缺依据等硬伤。",
                   "只补最能支撑主要结论的证据；无法补齐的部分如实标注局限，不要编造数据或引用。",
                   "改完导出并实际打开检查，留出提交时间；如稿子仍不完整，主动和老师说明现状并询问补交范围。"])
    if stage=="write" and draft:
        return _w("urgent","今天截止，但已有初稿",
                  "不用重写全文。今天的任务是从已有初稿里挑出影响交付的硬伤，核对、修订并按时提交。",
                  ["先对照老师要求检查结构、关键证据、引用与格式，只改最影响交付的问题。",
                   "补充或修正一处关键证据后通读全文，导出文档并实际打开核对。",
                   "留出提交时间并保留凭证；无法完成的部分如实说明，必要时与老师沟通补交范围。"])
    if kind=="文献综述":
        return _w("urgent","今天截止，文献综述还没有初稿",
                  "今天不必新做实验，也不要试图读完整领域。先向老师确认最低交付要求，用一个明确问题把可核实的来源写成能提交的最小版本。",
                  ["只留 3–5 篇最相关、能核对原文的文献，列出研究问题、方法与主要结论。",
                   "按共同点、分歧与局限写简短综合，每条结论标明出处；没有依据的话直接删去。",
                   "核对最低篇数和格式，导出并留出提交时间；若确实无法完成，及时向老师说明并询问补交或延期。"])
    if stage=="write":
        return _w("urgent","今天截止，尚未形成初稿",
                  "今天从零写完整文稿非常困难。先确认老师的最低交付要求和截止时刻，再只做最小可交付版本，不要编造研究结果。",
                  ["先写清研究问题、已做的工作、目前能得到的证据与局限，诚实标出未完成部分。",
                   "如果还没有可用数据或分析，先向老师说明，询问最低要求、延期或补交可能。",
                   "优先交出能打开、能读懂的版本并保留提交凭证；提交后记录下一步需要补的内容。"])
    if stage=="experiment" and data_ok:
        return _w("urgent","今天截止，已有实验数据",
                  "不必重做实验或重新采集。今天的重点是核对数据、写下方法与结果，并把局限说清楚。",
                  ["先保存原始数据和记录，核对数字、单位与样本量；只做能支持结论的最小分析。",
                   "按老师要求先写清方法、结果、误差或局限，图表与正文数字逐项核对。",
                   "导出并备份报告，按时提交；无法完成的分析要如实标注，不补造数据。"])
    if stage=="experiment":
        if kind=="开题报告":
            return _w("urgent","今天截止，已进入可行性梳理",
                      "开题报告不必用今天完成整套实验。先集中说明问题、文献依据、技术路线和可行性，把尚待验证的地方写诚实。",
                      ["只保留一个清楚的研究问题，写出研究步骤、所需材料和可能风险。",
                       "如已有数据可作可行性的初步依据，没有则明确写“待预试”，不要虚构结果。",
                       "按学院或老师模板核对结构、格式并提交；若来不及，主动确认可补交的部分。"])
        return _w("urgent","今天截止，尚无可用实验数据",
                  "今天从零完成实验和报告非常困难。先向老师说明现状，确认是否允许使用课程、公开或已有的数据，或调整范围与截止时间。",
                  ["先盘点手头可用的记录、仪器截图或课程数据；不确定能否使用的，先问老师，不要自行假定合规。",
                   "不要编造数据或把想象当作结果；可先写清研究问题、方法与计划，并标明未完成部分。",
                   "主动询问延期、补交或改交可行的最低要求，并保留沟通记录。"])
    if stage=="read":
        return _w("urgent","今天截止，材料仍在阅读整理阶段",
                  "今天无法把所有文献都读透。先缩小到最关键的来源，把已有阅读变成可提交的证据对照或简要综合。",
                  ["只选老师要求或与问题最相关的几篇来源，记录出处、方法与结论。",
                   "把读到的内容整理成问题、证据和局限，不追求覆盖全部文献，也不虚构引用。",
                   "确认最低交付要求，导出并提交；如差距仍大，尽快和老师沟通补交或延期。"])
    return _w("urgent","今天截止，研究仍在起步阶段",
              "从零开始且只剩今天，时间非常紧。不要硬铺开一个完整研究；先确认老师允许的最低交付要求，再做最小可行的一步。",
              ["先向老师确认今天必须交什么、能否缩小题目或申请延期；把确认结果记下来。",
                   "若必须今天交，只选一个能说清的小问题，写清背景、一个可验证的猜想和下一步方法。",
                   "诚实标注尚未收集数据或验证结论；优先保证能按时打开、提交并保留凭证。"])


def _tight_warning(kind, stage, data_ok, draft, left):
    when="明天截止" if left==1 else f"只剩 {left} 天"
    level="urgent" if left==1 else "tight"
    def result(title,text,actions,level_=None):
        return _w(level_ or level,title,text,actions)
    if draft and stage in ("explore","idea"):
        return result(when+"，已有初稿但阶段仍选在选题阶段",
            "你已提到有初稿，不必重走选题或实验。当前阶段选得偏早，可能拿到不合适的任务；建议核对并切换到写作或成果整理。",
            ["对照老师要求，判断初稿还缺哪些章节、证据或格式。",
             "在项目里把阶段切到“我要写论文或报告”或“我已经有成果”，把可用的日子留给审阅、补充证据和修订。",
             "为最终导出和提交留出缓冲；如果初稿尚不完整，先补最影响交付的内容。"], "tight")
    if draft and stage in ("read","experiment"):
        return result(when+"，已有初稿与手头材料",
            "你已提到有初稿，不必从零开始。把剩余时间优先放在审阅草稿、只补影响交付的关键证据、修改和导出上。",
            ["对照老师要求审阅结构、论点、数据和引用，列出最影响交付的几处硬伤。",
             "只补最能支撑结论的证据，核对数字、图表与引用；无法补齐的部分如实写清局限，不编造内容。",
             "尽快修订并导出检查、预留提交时间；确有余缺及时和老师沟通范围或延期。"], "caution")
    if stage=="outcome":
        return result(when+"，已进入成果整理",
            "你已经进入成果整理阶段，不需要重做完整研究。把时间放在关键证据、展示逻辑和提交清单上即可。",
            ["把最重要的结果压缩成一条主线，核对数字、单位、引用和局限。",
             "至少完整预演一次，准备可能被追问的证据，按老师清单准备材料。",
             "提前导出并实际打开检查，预留提交和备份时间；若成果尚不齐，及时与老师确认范围。"], "caution")
    if stage=="write" and draft:
        return result(when+"，但已有初稿",
            "不用从零开始。把时间放在审阅已有草稿、补充关键证据、修改和交付上，而不是重做完整研究或全文推倒重写。",
            ["先对照老师要求审阅结构、论点和引用，列出最影响交付的几处修改。",
             "只补最能支撑结论的证据，修订后通读，核对数字、图表、引用和格式。",
             "至少提前一天导出并打开检查，预留提交缓冲；确有余缺再和老师沟通，不编造内容。"], "caution")
    if kind=="毕业论文" and left<=3 and stage in ("explore","idea"):
        if stage=="explore":
            title=when+"，毕业论文还没选题"
            lead="从选题起步，要在这么短的时间内完成一份毕业论文非常困难，但不代表你不能立即采取行动。"
        else:
            title=when+"，毕业论文仍在构思阶段"
            lead="有一个初步想法，并不等于已经能写成一篇毕业论文；在这么短的时间内完成通常非常困难，但不代表你不能立即采取行动。"
        return result(title,
            lead+"先与老师确认最低交付要求，再判断是缩小选题、调整截止日，还是改选更合适的文稿类型。",
            ["把兴趣缩到一个几天内能说清的小问题，先问老师它是否适合作为毕业论文，以及必须达到哪些要求。",
             "尽早说明时间限制，询问能否延期、先交开题或阶段性成果，或调整研究范围；不要把讨论拖到截止前一晚。",
             "在获得确认前，只做可交付的最小一步：写清问题、已有证据和可行方法，不编造数据、不把计划写成已完成结果。"])
    if kind=="实验报告" and left==1 and not data_ok and stage!="outcome":
        return result("明天截止，实验报告尚无可用数据",
            "实验报告需要数据支撑，明天就要交时，先确认现状而不是硬补实验。不要编造数据；优先问老师是否允许使用课程提供的公开数据、已有记录，或调整交付范围与时间。",
            ["立即盘点手头是否有可用的实验记录、仪器导出或课程数据；能否使用以老师确认和课程要求为准。",
             "主动说明尚无数据，询问能否延期、补交，或先交实验设计、方法与计划；把沟通结果记下来。",
             "如果老师同意用已有数据或先交部分内容，只做能核实的最小分析并如实标注局限；若时间仍不够，优先守住学术诚信。"], "urgent")
    if kind=="文献综述" and left<=2 and not draft:
        if stage=="experiment":
            text="文献综述通常不要求新做实验。你已经走到证据核验，现在最缺的是把材料收束成综述，而不是继续扩大检索或补实验。"
            actions=["停止扩大范围，只留 3–5 篇最相关、可读到原文的核心文献，做一张观点与证据对照表。",
                     "按“问题—方法—结论—分歧”写简短综合，逐条标明出处；不要为了显得全面而堆砌未读文献。",
                     "确认老师要求的最少篇数与格式，优先提交可读的短版本；若时间仍不够，立即沟通可减少的范围。"]
        else:
            text="文献综述需要阅读、比较和成文，时间很紧。先缩小到一个明确问题，不要追求把领域读全；优先完成有证据、有结构的最低可交付版本。"
            actions=["只保留 3–5 篇最相关且能核对原文的文献，做一张研究问题、方法与结论的对照表。",
                     "按观点或分歧写出简短综合，每一条结论都能回到具体出处；不要编造文献或结论。",
                     "向老师确认最低篇数和格式；如确实无法按时完成，主动询问延期或先交阶段性成果。"]
        return result(when+"完成文献综述",text,actions)
    if stage in ("explore","idea") and data_ok and kind!="文献综述":
        return result(when+f"，已有实验数据但{kind}还在起步阶段",
            "已有数据是现成的起点，不必重做实验或重新采集。先选一个现有数据能支持的小问题，把核对、分析、成稿和检查做出最小完整版本。",
            ["先确认老师的最低交付要求，把范围缩到一个能由手头数据回答的问题；如果范围仍太大，及时和老师讨论缩减或延期。",
             "保存原始数据与记录，核对单位、样本量和缺失值；只做支持主要结论的简明分析，不把相关当成因果。",
             "按问题、方法、结果、局限写出最短完整初稿，给导出与提交留缓冲；不能由数据支持的内容不要编造。"])
    if stage in ("explore","idea"):
        return result(when+"，研究还在起步阶段",
            f"要完成{kind}，从选题起步时间很紧。与其铺开完整研究，不如先选一个能得到一点证据的小问题，并和老师确认最低交付要求。",
            ["把范围缩到一个可回答的小问题：明确对象、一个可观察的结果和手头能用的材料。",
             "先向老师确认是否允许缩小题目、调整截止日或先交开题/阶段成果；把精力放在必须达到的要求上。",
             "若必须按期交，只完成问题、依据和可行方法等最小完整版本，诚实区分计划与已验证的结论。"])
    if stage=="read":
        return result(when+"，材料仍在阅读整理阶段",
            f"要完成{kind}，现在还在读文献，时间很紧。先收束到最相关的来源，尽快把阅读变成可用的证据，而不是继续扩大检索。",
            ["只留能直接回答研究问题的核心来源，记清出处、方法、结论和局限。",
             "做一张简短对照表，找出共同点、分歧和仍未解决的问题，作为提纲的骨架。",
             "尽快开始写最小版本并保留核查时间；若差距较大，向老师确认能否缩小范围或延期。"])
    if stage=="experiment":
        if kind=="开题报告":
            return result(when+"，已进入可行性梳理",
                "开题报告重点是问题、技术路线与可行性，不要求今天完成整套实验。把现有材料整理成一份可执行的方案，比继续补数据更优先。",
                ["用一个清楚的研究问题统领背景、现状与技术路线。",
                 "列出每一步所需材料、时间和可能的困难；已有数据可作可行性依据，没有则标明待预试。",
                 "按老师模板完成最小可交付版本并核对格式；若时间不够，确认能否延期或减少预试范围。"])
        if kind=="文献综述":
            return result(when+"，文献综述仍在证据核验阶段",
                "文献综述通常不要求新做完整实验。别再扩大检索或补实验，先把可以核实的证据写成有结构的综述。",
                ["只留 3–5 篇最相关、能读到原文的文献，做观点与方法对照表。",
                 "按研究问题、证据比较、分歧与空白写出短综述，逐条标明出处。",
                 "确认最低篇数和格式；时间仍不够时，主动和老师沟通缩小范围或申请延期。"])
        if data_ok:
            return result(when+"，已有实验数据",
                "不用重新设计或采集实验。把有限时间放在核对数据、做最必要的分析，以及把方法、结果、误差和局限写清。",
                ["先保存原始数据和记录，核对单位、样本量与缺失值；选择能回答问题的简单分析。",
                 "把分析结果与图表对上正文数字，明确写清不能从数据推出的结论。",
                 "按老师最低要求完成报告并导出检查；确有余缺时及时沟通范围或延期，不补造数据。"])
        return result(when+"，尚无可用实验数据",
            f"要完成{kind}，现在还没有可用的实验数据，时间很紧。先确认能否使用已有/公开/课堂允许的数据，或能否缩小范围、延期；不要编造数据。",
            ["先盘点手头可用的原始记录或课程提供的数据，并问老师哪些来源允许用于本次交付。",
             "如果无法在期限内得到真实数据，询问能否先交实验设计、方法与可行性分析，或申请补交。",
             "在获得允许的数据前，只做文献依据、测量方案和预期分析等不依赖结果的部分，明确标注尚未验证。"])
    # stage == write, no draft
    if data_ok and kind!="文献综述":
        return result(when+"，已有数据但尚无初稿",
            "不用重新做实验，但从已有数据到成稿仍有分析、写作和检查三件事。先搭出能提交的最小完整版本，再补充细节。",
            ["先按老师要求列提纲，把研究问题、已有数据、方法和可支持的结论放到对应位置。",
             "只做能支持主要结论的最小分析与图表，数字和单位逐项核对，写清局限。",
             "尽快完成初稿并预留检查、导出时间；若确实写不完，向老师确认能否先交阶段稿或延期。"])
    return result(when+"，尚未形成初稿",
        f"要完成{kind}，现在还没有初稿，时间很紧。不要试图一次写完美全文，先搭出能提交的最小完整版本，优先保证问题、证据和结构。",
        ["先列最短提纲：研究问题、已有材料或证据、方法、结果或预期、局限。",
         "把能核实的证据先写进对应段落，再补过渡和格式；不要用无法核实的引用或结果填篇幅。",
         "对照老师要求留出检查、导出时间；如果剩余工作量明显超出期限，立即沟通延期、缩小范围或先交阶段稿。"])


def warnings(data,today):
    """Friendly, stage/material-aware short-deadline advice. Never blocks."""
    initialize(data,today)
    schedule=data["schedule"]
    if not schedule.get("end"):
        return []
    end=date.fromisoformat(schedule["end"])
    left=(end-today).days
    kind=data.get("kind","课程报告")
    stage=data["stage"]
    if kind not in KIND_POLICIES:
        kind="课程报告"
    if left<0:
        return [_w("expired","交付日已过",
                   "计划里的交付日已经过去，可能是年份或日期需要调整。先确认实际截止时间，再决定下一步。",
                   ["把最终交付日改成老师确认后的新日期，日期会按剩余时间重新排。",
                    "如果已经提交，核对并保留提交凭证，再记录项目后续进度；需要新任务时由你决定是否新建。"])]
    if left==0:
        return [_zero_warning(kind,stage,has_data(data),has_draft(data))]
    limit=TIGHT_DAYS.get(kind,3)
    if left>limit:
        return []
    draft=has_draft(data)
    # With four or more days, an existing draft or results is enough time to
    # avoid an alarm; the concise reminder still appears within three days.
    if left>=4 and (draft or stage=="outcome"):
        return []
    return [_tight_warning(kind,stage,has_data(data),draft,left)]


def preview(stage,kind,end,start,today,request="",material=""):
    """Read-only schedule projection used before (and after) creating a project."""
    if stage not in STEPS:
        raise ValueError("请选择研究阶段")
    if kind not in KIND_POLICIES:
        kind="课程报告"
    data={"stage":stage,"kind":kind,"request":request,
          "brief":{"material":material},
          "schedule":{"start":start.isoformat(),"end":end.isoformat() if end else "","progress":{}}}
    marks,message=milestones(data,today)
    steps,dates,_=plan(data,today)
    return {"marks":[[label,day.isoformat()] for label,day in marks],
            "message":message,"steps":[list(step) for step in steps],
            "dates":[day.isoformat() if day else None for day in dates],
            "today":today.isoformat(),
            "policy":policy_explain(data,today),"assumptions":list(ASSUMPTIONS),
            "warnings":warnings(data,today),
            "firstAction":first_action(data,today,steps=steps),
            "materials":material_status(data)}
