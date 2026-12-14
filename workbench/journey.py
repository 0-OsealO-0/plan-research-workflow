"""Offline intent suggestions and a versioned, minimal Xianjian contract."""
import re
from urllib.parse import urlsplit

import projects as lab

STAGES = {
    "explore": ("我还没想法", "从生活里的好奇心开始", [
        "选一个经常遇到的现象，写下让你好奇的细节",
        "只改变一个条件，想想前后会有什么区别",
        "用「改变什么，会影响什么」写出第一个问题"]),
    "idea": ("我有个想法", "判断它是否值得做", [
        "一句话说明研究对象、条件和可观察的结果",
        "想一个可能推翻猜想的反例",
        "列出手头的时间、设备与可用数据"]),
    "read": ("我在读文献", "整理材料，找到研究缺口", [
        "列出核心关键词和同义词，记录检索日期",
        "每篇文献记下出处、问题、方法、结果和局限",
        "找一处结论不一致的地方，核对研究条件"]),
    "experiment": ("我在做实验", "从已有项目或数据继续", [
        "写清观测对象、单位与对照条件",
        "用「自定义实验」导入数据，检查缺失值和列对齐",
        "对比参数组，记录结果及不符合预期的地方"]),
    "write": ("我要写论文或报告", "课程报告、初稿、毕业论文", [
        "核对题目、评分要求、截止日期与允许的 AI 使用范围",
        "确定中心问题，把已有文字和证据放进对应章节",
        "逐项核实引用、图表、实验数值与格式"]),
    "outcome": ("我已经有成果", "整理贡献，准备答辩或投稿", [
        "用一句话说明解决的问题与个人贡献",
        "选择一张能说明结果的图，标出原始数据和限制",
        "准备答辩问题，整理可公开的成果摘要"]),
}
KINDS = {
    "课程报告": ["任务要求与选题","核心观点","证据与实例","个人分析和反思","参考资料"],
    "毕业论文": ["摘要与关键词","绪论","文献综述","研究方法","结果与讨论","结论与局限","参考文献","附录"],
    "实验报告": ["实验目的","原理与设备","步骤和变量","原始数据与图表","误差分析","结论"],
    "开题报告": ["研究背景","研究现状","研究问题","技术路线","可行性","进度与参考文献"],
    "文献综述": ["范围与检索方法","观点分类","证据比较","分歧与空白","参考文献"],
    "学术论文": ["摘要","研究问题","相关工作","方法","实验与结果","讨论与局限","参考文献"],
}
TOPICS = [
    ("摄影", "同一场景下，光线变暗时手机照片的细节会怎样变化？"),
    ("音乐", "加大降噪强度，吉他声里的高频细节还能保留多少？"),
    ("学习", "同样的复习时间，先回忆再看笔记会改变我第二天的答题表现吗？"),
    ("软件", "把一个网站的首次操作从五步减到三步，会缩短完成时间吗？"),
]
FIELDS = {"major":"专业", "grade":"年级", "hours":"每周可用小时", "interest":"兴趣",
          "direction":"探索方向", "school":"学校"}
SCHEMA = "xianjian-yanji/1"


def intake(text):
    """Keep relative dates verbatim for the student to confirm."""
    def first(pattern):
        match = re.search(pattern, text)
        return match[1] if match else ""
    return dict(
        major=first(r"(?:我是|我学的是|专业是|^|[，, ])([\u4e00-\u9fff]{2,12}?)(?=专业|大[一二三四])"),
        due=first(r"((?:20\d\d-\d{2}-\d{2}|(?:20\d\d年)?\d{1,2}月\d{1,2}[日号]?|(?:下下|下|这|本)(?:周|星期)[一二三四五六日天]?|(?:周|星期)[一二三四五六日天]|过[一二两三四五六七八九十\d]+周|[今明][天早晚]|后天|[一二两三四五六七八九十\d]+(?:个星期|周|天)(?:后|内|时间))(?:上午|下午|晚上)?(?:\d{1,2}点)?前?)"),
        length=first(r"([约近]?[零一二两三四五六七八九十百千万\d,，]{1,12}字(?:左右|以上|以内)?)").lstrip("，,"),
        material=first(r"(?:已经有|手上有|手头有|已有|有了|我有)([^，。；,\n]{0,15}?(?:数据|初稿|草稿|文献|问卷|笔记|结果|代码))"),
    )


def suggest(text):
    text = re.sub(r"(?:先别|先不|暂不)[^，。；,！?？]{0,14}", "", text)
    text = re.sub(r"(?:投稿|答辩|实验|综述|论文|[Pp][Pp][Tt])\s*先(?:停|放|不)[^，。；,！?？]*", "", text)
    text = re.sub(r"(?:暂时不|不要|不想|不需要|不用|不打算)[^，。；,！?？]{0,14}", "", text)
    for part in reversed(re.split(r"[，。；,！?？]|但是|现在|先帮我", text)):
        if re.search("想方向|方向还没定|课题方向列|没想好做什么|没想好选什么", part):
            return "explore"
        if re.search("猜想|提炼.*假设|我想研究|我想探究", part):
            return "idea"
        if re.search("相关工作.*读|几篇.*读|方法差异|查找文献", part):
            return "read"
        if re.search("答辩|成果展示|投稿|汇报|讲稿|路演|ppt", part, re.I):
            return "outcome"
        if re.search("写|改|润色|撰写|初稿|论文正文", part) and re.search("综述|论文|报告|稿|正文|引言|方法部分", part):
            return "write"
        if re.search("分析|画图|绘图|跑实验|实验跑|实验补|做实验|做个小实验|处理数据|仿真|[.]?csv|xlsx", part, re.I):
            return "experiment"
        if re.search("查文献|读论文|读文献|找几篇|综述|学习一下|看懂|理解", part):
            return "read"
    if re.search("课程报告|毕业论文|实验报告|开题报告|初稿|作业|论文|报告|写作", text):
        return "write"
    if re.search("已有成果|有(?:了)?(?:一些|一点)?成果|项目完成|项目做完|已完成项目", text):
        return "outcome"
    if re.search("没有方向|没方向|没[有啥]?(?:任何|一点)?想法|没[有啥]?思路|不知道|没接触|零基础|无方向", text):
        return "explore"
    if re.search("文献|阅读", text):
        return "read"
    if re.search("数据|实验|项目|代码", text):
        return "experiment"
    return "idea" if text.strip() else "explore"


def kind(text):
    if "课程论文" in text:
        return "课程报告"
    return next((k for k in KINDS if k in text), "学术论文" if "论文" in text else "课程报告")


def profile(raw):
    if not isinstance(raw, dict):
        raise ValueError("需要 JSON 对象")
    if "schema" in raw:
        if raw["schema"] != SCHEMA or raw.get("type") != "profile":
            raise ValueError("不支持的画像协议或版本")
        src = raw.get("payload")
    else:
        src = raw.get("profile")
        if isinstance(src, dict):
            src = dict(src, direction=raw.get("dir"))
    if not isinstance(src, dict):
        raise ValueError("未找到先见画像")
    out = {}
    for k in FIELDS:
        v = src.get(k)
        if v is None or v == "":
            continue
        if not isinstance(v, str) or len(v)>500:
            raise ValueError(f"{FIELDS[k]} 需要 500 字以内的文本")
        if v.strip():
            out[k] = v.strip()
    if not out:
        raise ValueError("没有可用的画像字段")
    return out


def packet(stage, title, summary, contribution, link, result=False):
    if stage not in STAGES or not title.strip() or not summary.strip():
        raise ValueError("请填写标题和摘要")
    payload = dict(title=title.strip(), summary=summary.strip(), stage=stage)
    if contribution.strip():
        payload["contribution"] = contribution.strip()
    if link.strip():
        parsed = urlsplit(link.strip())
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
            raise ValueError("只接受不含登录信息的 HTTPS 公开链接")
        payload["url"] = link.strip()
    return dict(schema=SCHEMA, type="achievement" if result else "project", payload=payload)


def route(project):
    path = project / "journey.json"
    if path.exists():
        data = lab.read(path)
        if isinstance(data, dict) and data.get("stage") in STAGES:
            return data
    return dict(stage="experiment" if lab.runs(project) else "idea", kind="课程报告", pages={}, materials=[])


def outline(data):
    stage = data["stage"]
    if stage == "write":
        return (data.get("request","") + "\n\n" if data.get("request") else "") + "\n\n".join("## "+name+"\n" for name in KINDS[data["kind"]])
    return "\n\n".join("## "+s+"\n" for s in STAGES[stage][2])


def save_page(data, text, done):
    key = data["kind"] if data["stage"]=="write" else data["stage"]
    data.setdefault("pages", {})[key] = dict(text=text, done=done)


def page(data):
    key = data["kind"] if data["stage"]=="write" else data["stage"]
    return data.get("pages",{}).get(key, dict(text=outline(data), done=[False]*3))
