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
_NO_IDEA = (r"没(?:有|啥|什么)?(?:任何|一点(?:点)?)?(?:科研|研究|写作)?(?:想法|思路|头绪)"
            r"|(?:任何|一点(?:点)?)?(?:科研|研究|写作)?(?:想法|思路|头绪)(?:(?:都|也|全){1,2})?没[有]?")
_MATERIAL_NOUN = r"(?:(?:实验|问卷|调查|分析|测试|统计)结果|数据|初稿|草稿|文献|问卷|笔记|结果|代码|(?i:csv))"
_MATERIAL_FILL = r"[^，。；,！？?\n的]{0,14}?"
# Only affirmative possession or completed work counts as existing material.
# A bare mention (including a future goal or a question) must not trigger the
# data/draft tracks or make a tight-deadline warning contradict the student.
_HAS_MATERIAL = re.compile(r"(?:已经|已)?有(?:了)?" + _MATERIAL_FILL + "(" + _MATERIAL_NOUN + r")")
_DONE_PREFIX = r"(?:已经|已)?(?:写完|写好|写成|完成|写了一(?:版|篇|份|个)|写了|采集完|收集完|整理完|采集到|收集到|采集了|收集了|记录了|导出|记录|采集|收集|取得|拿到)"
_DONE_MATERIAL = re.compile(
    _DONE_PREFIX
    + r"[^，。；,！？?\n的]{0,10}?(" + _MATERIAL_NOUN + r")")
_MATERIAL_DONE = re.compile(
    r"(初稿|草稿)[^，。；,！？?\n]{0,6}?(?:已经(?:写完|写好|完成)|已(?:写完|写好|完成)|写完了|写好了|完成了|已经有了?|已有)")
_NEGATIVE_OR_FUTURE = re.compile(
    r"(?:没|未|无|不|别|等|待|要是|如果|若|希望|想要?|需要|必须|得|要|打算|计划|准备|争取|尽量|将会?|能|可能|才|先)")
_NOT_OWNED_PAYLOAD = re.compile(r"(?:没有|没|未|无|给|提供|借|找|需要|要求|希望|想要?|要有|要等|要靠|要写|要改|等|靠)")


def _clause_before(text, position):
    return re.split(r"[，。；,！？?\n]", text[:position])[-1][-10:]


def existing_material(text):
    """Return an explicit possession/completion phrase, never a future plan.

    This is deliberately conservative. Ambiguous wording is left for the
    student to clarify instead of being presented as an existing result.
    """
    found=[]
    for pattern in (_HAS_MATERIAL, _DONE_MATERIAL, _MATERIAL_DONE):
        for match in pattern.finditer(text):
            phrase=match.group(1)
            before=_clause_before(text,match.start())
            if _NEGATIVE_OR_FUTURE.search(before):
                continue
            if pattern is _HAS_MATERIAL:
                if before.endswith(("只","所")):
                    continue
                payload=text[match.start():match.end()]
                payload=re.sub(r"^(?:已经|已)?有(?:了)?","",payload)
                tail=text[match.end():match.end()+8]
                if ("的" in payload or _NOT_OWNED_PAYLOAD.search(payload)
                        or payload[:1] in "关效意趣用益害名利望助"):
                    continue
                if re.match(r"^了?(?:再|就|才|之后|以后|后)",tail):
                    continue
                if re.match(r"^(?:吗|呢|嘛|[?？])",tail) or re.match(
                        r"^了?(?:的?要求|的?截止|的?模板|的?格式|人|同学|请)",tail):
                    continue
                phrase=payload
            elif pattern is _DONE_MATERIAL:
                # “写完初稿” can describe a requirement. Require a perfective
                # marker (already / 了 / just now) before treating it as done.
                raw=match.group(0)[:match.end()-match.start()-len(phrase)]
                tail=text[match.end():match.end()+2]
                if not ("已经" in raw or raw.startswith("已") or "了" in raw
                        or tail.startswith("了") or before.endswith(("刚","刚刚","刚才"))):
                    continue
                if re.match(r"^了?(?:吗|呢|嘛|[?？])",tail):
                    continue
                phrase=re.sub(r"^"+_DONE_PREFIX,"",raw)+phrase
            elif re.match(r"^(?:吗|呢|嘛|[?？])",text[match.end():match.end()+4]):
                continue
            found.append((match.start(),phrase))
    ordered=[phrase for _,phrase in sorted(found,key=lambda item:item[0])]
    return "、".join(dict.fromkeys(ordered))


# One material vocabulary serves stage suggestion, scheduling, previews and the
# first actionable instruction. These phrases only describe what the student
# reported; they never become writing content, data, or evidence by themselves.
_DRAFT_PARTIAL = re.compile(
    r"(?:已经?|我)?写了?(?:一些|一点|部分|几段|一段|一半|一部分)(?:的)?(?:内容|正文|文字|初稿|草稿)?"
    r"|(?:初稿|草稿)[^，。；,！？?\n]{0,8}(?:只|才)?写了?(?:一些|一点|部分|几段|一段|一半|一部分)"
    r"|(?:写|完成)(?:了)?(?:一半|一部分)"
    r"|(?:部分|一半|一段|一些|一点|几段|零散|不完整)(?:的)?(?:初稿|草稿)")
_DRAFT_COMPLETE = re.compile(
    r"(?:完整|整篇|全部)(?:的)?(?:初稿|草稿)|(?:已有|有了|写好|写完|写成|完成)(?:了)?(?:一版|一篇|一份)?(?:完整)?(?:初稿|草稿)"
    r"|(?:初稿|草稿)(?:已经|已)?(?:写完|写好|完成)|(?:写了|写完|写好)一(?:版|篇|份)(?:初稿|草稿)")
_DRAFT_ABSENT = re.compile(
    r"(?:还没(?:有)?|没有|尚无|未有?|未写|未完成|未形成)[^，。；！？?\n]{0,10}(?:初稿|草稿)"
    r"|(?:初稿|草稿)[^，。；！？?\n]{0,8}(?:还没|尚没|尚未|没有|未)")
_DATA_ABSENT = re.compile(
    r"(?:还没(?:有)?|没有|尚无|未有?|未采集|未收集|未取得)[^，。；！？?\n]{0,10}(?:实验|原始|有效|可用)?(?:数据|结果)"
    r"|(?:实验|原始|有效|可用)?(?:数据|结果)[^，。；！？?\n]{0,8}(?:还没|尚没|尚未|没有|未)(?:出来|到|拿到|收齐|采集|收集)")
_DATA_EVENTS = (
    r"(?:实验|原始|有效|可用|课程)?数据(?:已经|已)?(?:出来|拿到|到手|收齐|收集好|采集好|整理好)(?:了)?",
    r"(?:实验|研究|分析)?结果(?:已经|已)?出来(?:了)?",
    r"(?:已经|已)(?:采集|收集|导出|记录|取得|拿到)(?:了|到)?(?:一些|一份|一批|部分|实验|原始|有效|可用|课程|现成)?(?:数据|结果)",
    r"csv",
)
_NO_DATA_RESULTS = ("检索结果", "搜索结果", "筛选结果", "阅读结果")


def _only_partial_draft(source):
    positive = _DRAFT_ABSENT.sub(" ", source)
    return bool(_DRAFT_PARTIAL.search(positive) and not _DRAFT_COMPLETE.search(positive))


def _material_source(data):
    return (data.get("request") or "") + "\n" + ((data.get("brief") or {}).get("material") or "")


def _reports_data(data):
    brief = data.get("brief", {}) or {}
    material = brief.get("material", "") or ""
    if any(word in material.lower() for word in ("数据", "csv", "结果")):
        if not any(word in material for word in _NO_DATA_RESULTS):
            return True
    request = data.get("request", "") or ""
    reported = existing_material(request)
    if any(word in reported.lower() for word in ("数据", "csv", "结果")):
        if not any(word in reported for word in _NO_DATA_RESULTS):
            return True
    text = _material_source(data).lower()
    for pattern in _DATA_EVENTS:
        for match in re.finditer(pattern, text, re.I):
            before = _clause_before(text, match.start())
            if _NEGATIVE_OR_FUTURE.search(before):
                continue
            if pattern == r"csv":
                # A file format or tool is not, by itself, existing data.
                if not re.search(r"(?:已有|有了|我有|现在有|目前有|手上有|手头有|手里有|已导出|已经导出|已下载|已经下载|已采集|已经采集)$", before):
                    continue
            tail = text[match.end():match.end()+8]
            if re.match(r"^了?(?:再|就|才|之后|以后|后|吗|呢|嘛|[?？])", tail):
                continue
            if match.group(0).startswith("结果") and before.endswith(("检索","搜索","筛选","阅读")):
                continue
            if re.match(r"^检索|^搜索|^筛选|^阅读", text[match.start():]):
                continue
            return True
    return False


def _reports_draft(data):
    brief = data.get("brief", {}) or {}
    material = brief.get("material", "") or ""
    if ("初稿" in material or "草稿" in material) and not _only_partial_draft(material):
        return True
    reported = existing_material(data.get("request", "") or "")
    if "初稿" in reported or "草稿" in reported:
        return not _only_partial_draft(data.get("request", "") or "")
    source = _material_source(data)
    # “这份 Word 初稿” refers to something the student already holds. A
    # question, future plan or explicit absence never qualifies.
    deictic = re.search(r"(?:这|那)(?:份|篇|版)\s*(?:Word\s*)?(?:初稿|草稿|文稿|稿子)", source, re.I)
    return bool(deictic and not _DRAFT_ABSENT.search(source))


def draft_status(data):
    """Return yes / partial / absent / unknown without guessing possession."""
    if _reports_draft(data):
        return "yes"
    source = _material_source(data)
    if _only_partial_draft(source):
        return "partial"
    if _DRAFT_ABSENT.search(source):
        return "absent"
    return "unknown"


def data_status(data):
    """Return yes / absent / unknown; a bare mention is not existing data."""
    if _reports_data(data):
        return "yes"
    return "absent" if _DATA_ABSENT.search(_material_source(data)) else "unknown"


def material_status(data):
    return {"draft": draft_status(data), "data": data_status(data)}


def _strip_absent_materials(text):
    """Remove negated possession phrases before intent, never from storage."""
    patterns = (_DRAFT_ABSENT, _DATA_ABSENT, _DRAFT_PARTIAL)
    cleaned = text
    for pattern in patterns:
        cleaned = pattern.sub(lambda match: "，" if "，" not in match.group(0) else "", cleaned)
    # A partial paragraph is still a writing intent even without “初稿”.
    if _DRAFT_PARTIAL.search(text):
        cleaned += " 已写正文"
    return cleaned


def intake(text):
    """Keep relative dates verbatim for the student to confirm."""
    def first(pattern):
        match = re.search(pattern, text)
        return match[1] if match else ""
    return dict(
        major=first(r"(?:我是|我学的是|专业是|^|[，, ])([\u4e00-\u9fff]{2,12}?)(?=专业|大[一二三四])"),
        due=first(r"((?:20\d\d-\d{2}-\d{2}|(?:20\d\d年)?(?:\d{1,2}|[一二三四五六七八九十]{1,2})月(?:\d{1,2}|[一二三四五六七八九十]{1,3})[日号]?|(?:下下|下|这|本)(?:周|星期)[一二三四五六日天]?|(?:周|星期)[一二三四五六日天]|过[一二两三四五六七八九十\d]+周|[今明][天早晚]|后天|[一二两三四五六七八九十\d]+(?:个星期|周|天)(?:后|内|时间))(?:上午|下午|晚上)?(?:\d{1,2}点)?前?)"),
        length=first(r"([约近]?[零一二两三四五六七八九十百千万\d,，]{1,12}字(?:左右|以上|以内)?)").lstrip("，,"),
        material=existing_material(text),
    )


def suggest(text):
    text = re.sub(r"(?:先别|先不|暂不)[^，。；,！?？]{0,14}", "", text)
    text = re.sub(r"(?:投稿|答辩|实验|综述|论文|[Pp][Pp][Tt])\s*先(?:停|放|不)[^，。；,！?？]*", "", text)
    text = re.sub(r"(?:暂时不|不要|不想|不需要|不用|不打算)[^，。；,！?？]{0,14}", "", text)
    intent_text = _strip_absent_materials(text)
    for part in reversed(re.split(r"[，。；,！?？]|但是|现在|先帮我", intent_text)):
        no_idea = re.search("想方向|方向还没定|课题方向列|没想好做什么|没想好选什么|无方向|"+_NO_IDEA, part)
        # “课程论文还没选题”在既有新手示例和 CASES 中仍是写作起点；
        # 毕业论文/毕设没有选题，或没有明确文稿类型且还没想法，才先探索。
        no_topic = re.search("没(?:有)?选题|未选题|尚未选题|还没(?:有)?选题|没定(?:题|题目)|题目还没选|没选好题", part)
        thesis = re.search("毕业论文|学位论文|毕设", text)
        if no_idea or (no_topic and (thesis or not re.search("课程论文|课程报告|实验报告|开题报告|文献综述|学术论文|论文|报告", text))):
            return "explore"
        if re.search("猜想|提炼.*假设|我想研究|我想探究", part):
            return "idea"
        if re.search("相关工作.*读|几篇.*读|方法差异|查找文献", part):
            return "read"
        if re.search("答辩|成果展示|投稿|汇报|讲稿|路演|ppt", part, re.I):
            return "outcome"
        if re.search("写|改|润色|撰写|初稿|论文正文", part) and re.search("综述|论文|报告|稿|正文|内容|引言|方法部分", part):
            return "write"
        if re.search("分析|画图|绘图|跑实验|实验跑|实验补|做实验|做个小实验|处理数据|仿真|[.]?csv|xlsx", part, re.I):
            return "experiment"
        if re.search("查文献|读论文|读文献|找几篇|综述|学习一下|看懂|理解", part):
            return "read"
    if re.search("课程报告|毕业论文|实验报告|开题报告|初稿|作业|论文|报告|写作|正文", intent_text):
        return "write"
    if re.search("已有成果|有(?:了)?(?:一些|一点)?成果|项目完成|项目做完|已完成项目", intent_text):
        return "outcome"
    if re.search("没有方向|没方向|不知道|没接触|零基础|无方向|"+_NO_IDEA, intent_text):
        return "explore"
    if re.search("文献|阅读", intent_text):
        return "read"
    if re.search("数据|实验|项目|代码", intent_text):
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
        return "\n\n".join("## "+name+"\n" for name in KINDS[data["kind"]])
    return "\n\n".join("## "+s+"\n" for s in STAGES[stage][2])


def save_page(data, text, done):
    key = data["kind"] if data["stage"]=="write" else data["stage"]
    data.setdefault("pages", {})[key] = dict(text=text, done=done)


def page(data):
    key = data["kind"] if data["stage"]=="write" else data["stage"]
    return data.get("pages",{}).get(key, dict(text=outline(data), done=[False]*3))
