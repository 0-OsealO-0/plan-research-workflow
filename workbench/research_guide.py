"""Offline research starters for Yanji Studio (Beta 0.1.2).

Guidance is deliberately small and local: students write their own observations,
questions and plans; examples never leave this module as records.  The existing
research notebook stays the single source of truth.  A saved step appends a
dated block to that notebook and never rewrites its old contents.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import date

import journey as j
import planner

VERSION = 1
LIMIT = 6000
TRACKED = ("explore", "idea")

GOALS = {
    "课程报告": "完成一份有明确观点、证据和格式的课程报告",
    "毕业论文": "完成一份从问题、证据到论证都站得住的毕业论文",
    "实验报告": "完成一份能让他人照着复核的实验报告",
    "开题报告": "完成一份问题清楚、路线可行的开题报告",
    "文献综述": "完成一份有检索范围、比较和判断的文献综述",
    "学术论文": "完成一篇问题、方法、证据和讨论相互支撑的学术论文",
}

VARY = dict(
    id="vary", label="想改变什么", tab="我想改变的条件", title="想一想：你想比较什么的不同？",
    why="先抓住你想主动改变的那一个条件。研究者常把它叫「自变量」；现在不用记术语，写清你想比较什么就好。",
    prompt="你打算改变或比较什么？它准备分成哪几种情况？",
    frame="我想比较________不同的时候，________会不会不一样。",
    example="我想比较座位位置不同的时候，手机打开同一网页的等待时间会不会不一样。比如靠前、中间、靠后各看看。",
    done="只写一个你想主动改变的条件，并说出它的两种情况或几个位置。",
    gain="一个能动手比较的切入点，之后读者也会知道你的比较从何而来。", note="我想改变的条件")
SAME = dict(
    id="same", label="保持不变", tab="要保持相同的条件", title="哪些条件要尽量保持一样？",
    why="如果同时换了好几样东西，就很难知道是哪一样带来了变化。把其他条件尽量固定，比较才更公平。这些条件也常被叫作「控制变量」。",
    prompt="除了上一步想比较的条件，还有什么可能影响结果、这次要尽量保持不变？",
    frame="除了________不同，其他条件尽量保持一样，比如________和________。",
    example="都用我的同一部手机、连同一个网络，在相近的时段打开同一个网页；每次等一会儿再测，不一边下载一边测。",
    done="至少写出一项要保持相同的条件；能多说一项，或说明为什么它可能影响结果，就更好。",
    gain="一份公平比较的检查清单，之后做观察或实验时可以照着核对。", note="要保持相同的条件")
MEASURE = dict(
    id="measure", label="怎么记录", tab="我要观察和测量的指标", title="你准备看什么变化，怎么记下来？",
    why="「指标」就是帮你判断有没有变化的依据，研究者也常说「因变量」。选一个看得见、记得到的变化，并想好用纸笔、计时器还是表格来记录。",
    prompt="你会观察或测量什么？打算用什么记录，单位或判断标准是什么？",
    frame="我会观察________，用________来记录，单位或标准是________。",
    example="我会看打开学习网页的等待时间，用手机秒表记下来，单位用秒；或者记录同一段视频缓冲了几次。",
    done="说出一个能观察或测量的变化，并尽量写清记录工具、单位或判断标准。",
    gain="一份可以重复的测量办法；别人也能按同样的方式再看一次。", note="我要观察和测量的指标")
GUESS = dict(
    id="guess", label="初步猜想", tab="我的初步研究假设", title="先猜一猜：你预计会发生什么？",
    why="猜想是你动手前对答案的暂时判断，不是必须证明的结论。它可以帮助你决定观察什么；如果证据不支持，也可以修改。研究者把可检验的猜想叫「研究假设」。",
    prompt="按你现在的理解，写下预计会看到什么；再想想，看到什么会让你怀疑自己的猜想？",
    frame="我猜：在________保持不变时，改变________，________可能会________。如果________，我的猜想可能不成立。",
    example="我猜：在手机、网络和网页相同的情况下，座位越靠后，等待时间可能越长。如果靠前和靠后差不多，或者前后时快时慢，我就要检查是不是还有别的原因。",
    done="写出你预计会发生什么。如果能补上一句「看到什么可能不支持它」，就已经是一份可以接受证据检验的初步假设。",
    gain="一份属于你的初步研究假设；它会随着收集到的证据被保留、修正或推翻。", note="我的初步研究假设")
OBSERVE = dict(
    id="observe", label="留意生活", tab="记录生活中的观察", title="先记下一件让你好奇的小事",
    why="好的研究常常从具体的困惑开始。不用急着解释原因，先把当时的情境和你在意的现象写下来，之后才知道要问什么。",
    prompt="最近你注意到什么？写下在哪里、什么时候，发生了什么，或你当时有什么感受。",
    frame="我注意到：在________（时间或地点），________（发生了什么）。这让我好奇：________。",
    example="晚自习时，我坐在教室最后一排，用手机连教室 Wi-Fi 打开学习页面要等很久。这让我好奇：换个座位会不会快一些？",
    done="写出一件具体、能回头核对或回忆的生活观察，而不是只写「我想研究 Wi-Fi」。",
    gain="第一条由你亲自记录的生活观察，保存在当前阶段的研究笔记里。", note="生活中的观察")
QUESTION = dict(
    id="question", label="提出问题", tab="可以验证的问题", title="把好奇变成可以查一查的问题",
    why="一个着手起来不费劲的问题，通常说清了想看谁或什么、在什么情况下，以及关心哪方面的变化。先不用追求完美，你之后还能回来改。",
    prompt="用你自己的话写：在什么对象或场景里，你想弄清楚什么关系？",
    frame="我想弄清楚：在________中，________会不会影响________？",
    example="在教室里，座位离 Wi-Fi 设备的远近，会不会影响手机打开网页的等待时间？",
    done="你的问题里能看出研究的对象或场景，以及你关心的一个变化或关系；并且可以去观察或测量。",
    gain="一条写着你自己研究问题的记录，它会成为后面选择证据的线索。", note="可以验证的研究问题")
EXPLORE = [OBSERVE, QUESTION, VARY, SAME, MEASURE, GUESS]
IDEA = [QUESTION, VARY, SAME, MEASURE, GUESS]


def _stages(stage):
    if stage == "explore":
        return EXPLORE
    if stage == "idea":
        return IDEA
    return None


def _step(stage, sid):
    for item in _stages(stage) or []:
        if item["id"] == sid:
            return item
    raise ValueError("这一步不在当前研究引导中。")


def _public(step):
    return {k: deepcopy(step[k]) for k in ("id", "label", "tab", "title", "why", "prompt", "frame", "example", "done", "gain", "note")}


def _guidance(data):
    value = data.get("guided")
    return value if isinstance(value, dict) else {}


def _track(data):
    stage = data.get("stage")
    steps = _stages(stage)
    if not steps:
        return None, []
    tracks = _guidance(data).get("tracks")
    raw = tracks.get(stage) if isinstance(tracks, dict) else None
    raw = raw if isinstance(raw, dict) else {}
    ids = [s["id"] for s in steps]
    records = {}
    for sid, rec in (raw.get("records") if isinstance(raw.get("records"), dict) else {}).items():
        if sid in ids and isinstance(rec, dict) and isinstance(rec.get("text"), str) and rec["text"].strip():
            try:
                revision = max(1, int(rec.get("revisions", 1)))
            except (TypeError, ValueError):
                revision = 1
            records[sid] = dict(text=rec["text"], at=str(rec.get("at", "")), revisions=revision)
    skipped = [sid for sid in ids if isinstance(raw.get("skipped"), list) and sid in raw["skipped"]]
    pos = raw.get("position") if isinstance(raw.get("position"), str) and raw.get("position") in ids and raw.get("position") not in records and raw.get("position") not in skipped else None
    if pos is None and len(records) < len(steps):
        pos = next((sid for sid in ids if sid not in records and sid not in skipped), None)
    return dict(records=records, skipped=skipped, position=pos, started=bool(records or skipped)), steps


def _next_stage(data):
    stage = data.get("stage")
    kind = data.get("kind", "课程报告")
    status = planner.material_status(data)
    if stage in ("explore", "idea"):
        if status["data"] == "yes" and kind != "文献综述":
            return dict(stage="experiment", title="用已有数据检验你的问题",
                        reason="你手里已有数据，又写出了可观察的指标和初步猜想。下一步不必重新采集，直接核对数据里有没有能回答问题的线索。",
                        alternatives=[dict(stage="read", label="先查文献", reason="想先看看别人怎样研究同类问题，也可以先去读文献。")])
        if kind == "文献综述":
            return dict(stage="read", title="带着问题去读文献",
                        reason="你的交付是一篇文献综述，不需要为了综述去做实验。下一步先确定检索范围和关键词，再比较已有研究。",
                        alternatives=[])
        return dict(stage="read", title="带着问题去查一查已有研究",
                    reason="你现在有了问题和可观察的指标。先读一点相关研究，看看别人怎样描述、怎样测量，再决定自己的实验或观察方案，会少走弯路。",
                    alternatives=[dict(stage="experiment", label="直接去设计实验", reason="如果课程不要求文献背景，或你已有可用的数据/设备，也可以直接进入实验。")])
    if stage == "read":
        if kind == "文献综述":
            return dict(stage="write", title="把比较结果整理成文献综述",
                        reason="文献综述的交付不是实验报告。梳理好已有观点、证据和分歧后，下一步就可以按综述结构进入写作。", alternatives=[])
        return dict(stage="experiment", title="把阅读变成可检验的方案",
                    reason="文献帮你知道了别人怎样做。下一步去设计或开展自己的观察/实验，让数据回答你的问题。",
                    alternatives=[dict(stage="write", label="先写理论或开题部分", reason="如果交付以开题、理论论证为主，可以先写已有依据的章节。")])
    if stage == "experiment":
        return dict(stage="write", title="把数据变成可核查的文字",
                    reason="数据只有被说明、比较和解释，才能成为报告里的证据。下一步进入写作，把方法、结果和局限写清楚。", alternatives=[])
    if stage == "write":
        return dict(stage="outcome", title="整理可以带走的成果",
                    reason="文稿交付后，可以整理成果摘要、证据链接和个人贡献，为答辩、分享或未来回看留下记录。", alternatives=[])
    if stage == "outcome":
        return dict(stage="explore", title="带着成果，回到好奇心",
                    reason="一次研究结束不是终点。回看你更愿意继续追的问题，再把值得留存的成果摘要交给先见，未来用来重新认识自己的兴趣和方向。", alternatives=[])
    return None


def view(data, today=None):
    """Return a read-only guidance snapshot; safe to call for old projects."""
    today = today or date.today()
    stage = data.get("stage", "idea")
    kind = data.get("kind", "课程报告")
    label, subtitle, legacy = j.STAGES.get(stage, j.STAGES["idea"])
    goal = GOALS.get(kind, "完成一份" + kind)
    status = planner.material_status(data)
    action = planner.first_action(data, today)
    track, steps = _track(data)
    result = dict(version=VERSION, tracked=bool(track), stage=stage, kind=kind, finalGoal=goal,
                  stageLabel=label, stageSubtitle=subtitle, material=status, action=action,
                  completed=False, allHandled=False, started=False,
                  saved=0, total=len(steps), current=None, steps=[],
                  next=_next_stage(data))
    if not track:
        result.update(how=action["tip"], done=_completion(stage, action), gain=_gain(stage, action))
        return result
    records, skipped, pos = track["records"], track["skipped"], track["position"]
    saved = len(records)
    for number, step in enumerate(steps, 1):
        row = _public(step)
        row.update(number=number, status=("done" if step["id"] in records else "skipped" if step["id"] in skipped else "todo"))
        if step["id"] in records:
            row.update(savedText=records[step["id"]]["text"], revisions=records[step["id"]]["revisions"])
        result["steps"].append(row)
    result.update(started=track["started"], saved=saved, completed=saved == len(steps),
                  allHandled=not pos, how=records[pos]["text"] if pos in records else "",
                  done=_completion(stage, action), gain=_gain(stage, action))
    if pos:
        item = dict(next(s for s in steps if s["id"] == pos))
        item.update(number=steps.index(next(s for s in steps if s["id"] == pos)) + 1,
                    status="done" if pos in records else "skipped" if pos in skipped else "todo",
                    savedText=records[pos]["text"] if pos in records else "")
        result["current"] = item
    return result


def _completion(stage, action):
    target = action.get("target")
    if target == "word":
        return "选定一份已有初稿并看过导入预览，再由你确认是否替换当前正文；原始内容会留下备份。"
    if target == "csv":
        return "先核对观测列和单位，再运行比较；结果出现在实验记录里，而且你知道每组代表什么。"
    return {
        "write": "回到正文，写下至少一句真正属于你的内容；已经写过部分内容时，就接着原处往下写。",
        "read": "把一篇材料的出处、它回答的问题和你的一句判断记进研究笔记。",
        "experiment": "写清你想改变的条件、要观察的指标、怎样记录和保持不变的条件。",
        "outcome": "用几句话写清你解决了什么问题、你的贡献是什么，以及还有哪些限制。",
    }.get(stage, "在研究笔记里留下今天的一小步，让下一次打开时能接着做。")


def _gain(stage, action):
    if action.get("target") == "word":
        return "一份可以继续修改、检查和导出的正文；不用从零开始。"
    if action.get("target") == "csv":
        return "可重复查看的比较结果，之后可把选中的结果写入报告并关联证据。"
    return {
        "write": "正文里有一条可继续生长的真实内容，而不是空白页。",
        "read": "一条可追溯的阅读记录，写作时能找到它的出处。",
        "experiment": "一份可以照着执行的实验设想；之后每一行数据都有来处。",
        "outcome": "一段能用于答辩、分享或交接的成果说明。",
    }.get(stage, "一条留在本机的真实研究记录，下一次打开可以接着往走。")


def _bucket(data, stage, create=False):
    guided = _guidance(data)
    if create and (guided.get("version") != VERSION or not isinstance(guided.get("tracks"), dict)):
        guided = {"version": VERSION, "tracks": {}}
        data["guided"] = guided
    tracks = guided.get("tracks")
    if not isinstance(tracks, dict):
        if not create:
            return None, None
        tracks = {}
        guided["tracks"] = tracks
    if not create:
        return tracks.get(stage), None
    raw = tracks.get(stage)
    if not isinstance(raw, dict):
        raw = {"records": {}, "skipped": [], "position": None}
        tracks[stage] = raw
    return raw, tracks


def _next_after(track, steps, sid):
    ids = [s["id"] for s in steps]
    start = ids.index(sid)
    handled = set(track["records"]) | set(track["skipped"])
    for offset in range(1, len(ids) + 1):
        candidate = ids[(start + offset) % len(ids)]
        if candidate not in handled:
            return candidate
    return None


def _append(old, block):
    if not old:
        return block + "\n"
    sep = "" if old.endswith("\n\n") else "\n" if old.endswith("\n") else "\n\n"
    return old + sep + block + "\n"


def save(data, sid, text, today=None):
    """Append one student-authored step. Caller owns file locking and version check."""
    today = today or date.today()
    stage = data.get("stage")
    steps = _stages(stage)
    if not steps:
        raise ValueError("当前阶段使用书房工作台，不需要保存起步记录。")
    _step(stage, sid)
    if not isinstance(text, str):
        raise ValueError("请写下你的内容。")
    value = text.replace("\r\n", "\n").strip()
    if not value:
        raise ValueError("先写下你自己的内容，再保存。这一步不会把示例当作你的记录。")
    if len(value) > LIMIT:
        raise ValueError("这一步最多记录 %d 个字符，请分几次写或精简后再保存。" % LIMIT)
    track, _ = _bucket(data, stage, create=True)
    prior = track["records"].get(sid)
    if prior and prior.get("text") == value:
        return dict(appended=False, revised=False, changed=False)
    page = j.page(data)
    old = page.get("text", "")
    title = _step(stage, sid)["note"]
    revised = bool(prior)
    stamp = today.isoformat()
    heading = "### 研究起步 · " + title + "（补充修订）" if revised else "## 研究起步 · " + title
    block = heading + "\n" + value
    done = list(page.get("done", [False] * 4))
    j.save_page(data, _append(old, block), done)
    count = (prior.get("revisions", 1) + 1) if prior else 1
    track["records"][sid] = dict(text=value, at=stamp, revisions=count)
    if sid in track.get("skipped", []):
        track["skipped"].remove(sid)
    track["position"] = _next_after(track, steps, sid)
    return dict(appended=True, revised=revised, changed=True)


def same(data, sid, text):
    """True only when this is an idempotent retry of the saved current value."""
    track, _ = _track(data)
    if not track or not isinstance(text, str) or sid not in track["records"]:
        return False
    return track["records"][sid]["text"] == text.replace("\r\n", "\n").strip()


def skip(data, sid, today=None):
    """Skip the chosen unfinished step without inventing a record."""
    stage = data.get("stage")
    steps = _stages(stage)
    if not steps:
        raise ValueError("当前阶段不需要跳过起步步骤。")
    _step(stage, sid)
    track, _ = _bucket(data, stage, create=True)
    if sid in track["records"]:
        raise ValueError("这一步已经保存了自己的记录；可以返回修改，但不能当作没写过。")
    if sid in track.get("skipped", []):
        return dict(changed=False)
    track.setdefault("skipped", []).append(sid)
    track["position"] = _next_after(track, steps, sid)
    return dict(changed=True)


def advance(data, target, today=None):
    """Change stage only after the student chooses the recommendation in the UI."""
    today = today or date.today()
    rec = _next_stage(data)
    allowed = [rec["stage"]] + [alt["stage"] for alt in rec.get("alternatives", [])] if rec else []
    if target not in allowed:
        raise ValueError("这个阶段不在当前建议中；可以在上方阶段选择里自主切换。")
    view_data = view(data, today)
    if view_data["tracked"] and not view_data["allHandled"]:
        raise ValueError("当前还有正在进行的起步步骤；可以先保存、跳过，或直接在上方自主切换阶段。")
    data["stage"] = target
    schedule = data.get("schedule")
    if isinstance(schedule, dict):
        schedule["start"] = today.isoformat()
        schedule["update"] = today.isoformat()
    return rec
