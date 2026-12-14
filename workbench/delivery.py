"""Local preflight for numbered citations and explicitly named measurements."""
from decimal import Decimal
import re

import manuscript_io as io

NUMBER = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d{1,4})?"
CUE = re.compile(r"已有研究|研究表明|文献指出|据报道|有学者")
AI = re.compile(r"AI\s*建议|人工智能建议|ChatGPT|DeepSeek|待核实|待补充|待查证",re.I)


def measurements(body, records):
    issues=[]
    for i,line in enumerate(records.splitlines(),1):
        line=line.strip()
        if not line or line.startswith("#"):
            continue
        item=re.fullmatch(r"([^=＝]{1,60}?)\s*[=＝]\s*("+NUMBER+r")\s*(\S*)",line)
        if not item:
            issues.append(f"记录第 {i} 行无法识别，请用 指标=数值单位")
            continue
        key,value,unit=item.groups()
        key=key.strip()
        hits=list(re.finditer(re.escape(key)+r"\s*(?:为|是|达|[:：=＝])?\s*("+NUMBER+r")(?![\d.]|[eE][+-]?\d)",body))
        if not hits:
            issues.append(f"正文未定位到「{key}」的数值，请人工比对")
        for m in hits:
            tail=body[m.end():].lstrip()
            if Decimal(m[1])!=Decimal(value) or not tail.startswith(unit) or (unit and re.match(r"[a-zA-Z]",tail[len(unit):])) or (
                not unit and tail.startswith(("%","％","‰"))):
                issues.append(f"第 {body.count(chr(10),0,m.start())+1} 行 · {key} 与记录 {value}{unit} 不一致，请复核单位和精度")
    return issues


def review(text,brief,records,data):
    body=io.BIB.split(text,1)[0]
    issues=measurements(body,records)
    if data.get("request") and body.startswith(data["request"]):
        issues.append("稿首含原始任务描述，请确认是否保留")
    suggestions=set()
    for item in data.get("coach_notes",[]):
        content=item.get("text","")
        if content.startswith("【AI 建议"):
            suggestions.update(x.strip() for x in re.split(r"[。！？\n]",content.split("用户提供的出处")[0]) if len(x.strip())>=12)
    for n,line in enumerate(body.splitlines(),1):
        if AI.search(line) or any(s in line for s in suggestions):
            issues.append(f"第 {n} 行 · 可能含 AI 建议或待核实文字，请回到原始证据")
        for sentence in re.split(r"[。！？]",line):
            if CUE.search(sentence) and not io.CITE.search(sentence):
                issues.append(f"第 {n} 行 · 研究论断未见同句编号引用")
                break
    if not records.strip():
        issues.append("未填实验记录，未比对数值。无实验可忽略。")
    return ("交稿前复核\n"+"\n".join(issues or ["未发现上述线索，仍需人工核实。"])+
            "\n\n"+io.check(text,brief)+"\n只比对同名指标和原单位，不换算。AI 提示基于关键词和已保存建议的长句匹配，可能漏报或误报。")
