"""Explicit text import and native DOCX export for local drafts."""
from pathlib import Path
from io import BytesIO
import re
from zipfile import ZipFile

HEADING = re.compile(r"^(#{1,6})[ \t]+(.+)$", re.M)
REF = re.compile(r"^\s*\[(\d+)\][ \t]*(\S.*)$", re.M)
CITE = re.compile(r"\[(\d+(?:\s*[-–,，、]\s*\d+)*)\]")
BIB = re.compile(r"^(?:#{1,6}\s*)?(?:参考文献|参考资料|references)\s*$",re.I|re.M)


def load(path):
    path = Path(path)
    if path.stat().st_size > 25*1024**2:
        raise ValueError("请使用小于 25 MiB 的文件")
    if path.suffix.lower() in (".md",".txt"):
        return path.read_text(encoding="utf-8-sig"), "按 UTF-8 文本导入"
    if path.suffix.lower() != ".docx":
        raise ValueError("仅支持 DOCX、Markdown 和 UTF-8 TXT")
    from docx import Document
    from docx.text.paragraph import Paragraph
    with ZipFile(path) as z:
        if sum(f.file_size for f in z.infolist()) > 100*1024**2:
            raise ValueError("文档解压后过大")
    doc = Document(path)
    lines = []
    for block in doc.iter_inner_content():
        if isinstance(block, Paragraph):
            style = block.style.name if block.style else ""
            m = re.fullmatch(r"(?:Heading|标题)\s*([1-6])",style,re.I)
            prefix = "#"*int(m[1])+" " if m else "# " if style=="Title" else ""
            lines.append(prefix+block.text)
        else:
            for row in block.rows:
                lines.append(" | ".join(c.text.replace("\n"," ") for c in row.cells))
    text = "\n".join(lines)
    if not text.strip():
        raise ValueError("未提取到可编辑文字，请先检查文档是否只有图片。")
    return text, ("仅提取正文及标题，表格转为文字。图片、公式、脚注、自动编号、批注、修订和原排版不会保留。")


def requirements(text):
    result = {}
    n = r"(\d{2,7})"
    span = re.search(n+r"\s*(?:至|到|[-–—~～])\s*"+n+r"\s*字",text)
    if span:
        result.update(min=int(span[1]),max=int(span[2]))
    for key, pattern in [
        ("min",r"(?:不少于|至少|最低)\s*"+n+r"\s*字"),
        ("max",r"(?:不超过|至多|最多)\s*"+n+r"\s*字"),
        ("refs",r"(?:至少|不少于)\s*(\d+)\s*篇")]:
        hit=re.search(pattern,text)
        if hit:
            result[key]=int(hit[1])
    target=re.search(n+r"\s*字",text)
    if target and "min" not in result and "max" not in result:
        result["target"]=int(target[1])
    sections=re.search(r"(?:必须包含|须包含|要求包含|必含)[：: ]*([^。；;\n]+)",text)
    if sections:
        result["sections"]=[x.strip() for x in re.split("[、，,]",sections[1]) if x.strip()]
    return result


def move(text,index,direction):
    heads=list(HEADING.finditer(text))
    if not 0<=index<len(heads):
        return text
    level=len(heads[index][1])
    def end(i):
        return next((j for j in range(i+1,len(heads)) if len(heads[j][1])<=level),len(heads))
    if direction<0:
        prev=next((j for j in range(index-1,-1,-1) if len(heads[j][1])<=level),-1)
        if prev<0 or len(heads[prev][1])!=level:
            return text
        index=prev
    mid=end(index)
    if mid==len(heads) or len(heads[mid][1])!=level:
        return text
    stop=end(mid)
    a,b,c=heads[index].start(),heads[mid].start(),heads[stop].start() if stop<len(heads) else len(text)
    return text[:a]+text[b:c].rstrip("\n")+"\n\n"+text[a:b]+text[c:]


def cite_ids(body):
    ids=set()
    for m in CITE.finditer(body):
        for part in re.split("[,，、]",m[1]):
            nums=list(map(int,re.split("[-–]",part)))
            if nums[-1]-nums[0]>500 or nums[-1]<nums[0]:
                raise ValueError("引用范围异常 "+m[0])
            ids.update(range(nums[0],nums[-1]+1))
    return ids


def check(text,brief):
    parts=BIB.split(text,1)
    body=parts[0]
    bib=parts[1] if len(parts)>1 else ""
    entries=REF.findall(bib)
    ids=[int(x[0]) for x in entries]
    used=cite_ids(body)
    sections=list(HEADING.finditer(text))
    count=len(re.findall(r"[\u3400-\u9fff]|[a-zA-Z0-9]+", CITE.sub("",HEADING.sub("",body))))
    rules=requirements(brief)
    issues=[]
    if not count:
        issues.append("正文为空")
    if not sections:
        issues.append("未识别大纲，请使用 Word 标题样式或 ## 标题")
    for i,h in enumerate(sections):
        end=sections[i+1].start() if i+1<len(sections) else len(text)
        if not text[h.end():end].strip() and (i+1==len(sections) or len(sections[i+1][1])<=len(h[1])):
            issues.append("空章节 · "+h[2])
    if count<rules.get("min",0):
        issues.append("低于最低字数")
    if count>rules.get("max",float("inf")):
        issues.append("超过字数上限")
    if len(set(ids))<rules.get("refs",0):
        issues.append("编号参考条目数量不足")
    for name in rules.get("sections",[]):
        if not any(name in h[2] for h in sections):
            issues.append("未找到要求的标题 · "+name)
    for label,values in [("正文引用无条目",used-set(ids)),("未引用条目",set(ids)-used),
                         ("重复编号",{i for i in ids if ids.count(i)>1})]:
        if values:
            issues.append(label+" · "+", ".join(map(str,sorted(values))))
    names=dict(min="至少",max="至多",refs="最低参考篇数",sections="要求章节",target="目标字数（仅提示）")
    parsed="；".join(f"{names[k]} {v}" for k,v in rules.items()) or "未识别硬性要求，请人工核对"
    return (f"正文约 {count} 字 · 标题 {len(sections)} · 参考编号 {len(set(ids))}\n"
            f"识别结果　{parsed}\n\n"+"\n".join(issues or ["仅按已识别的格式与篇幅要求检查，未发现缺项"])+
            "\n\n正文按汉字和连续英文数字串估算，不含标题、编号引文和参考文献区。仅核对结构与数字编号，不核实文献真实性或论证。")


def export(path,text):
    from docx import Document
    from docx.shared import Pt, Cm, RGBColor
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    doc=Document()
    section=doc.sections[0]
    section.page_width,section.page_height=Cm(21),Cm(29.7)
    section.left_margin=section.right_margin=Cm(2.6)
    normal=doc.styles["Normal"]
    normal.font.name="Times New Roman"
    normal.font.size=Pt(12)
    normal.paragraph_format.line_spacing=1.5
    normal.paragraph_format.space_after=Pt(5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"),"宋体")
    for i in range(1,7):
        h=doc.styles[f"Heading {i}"]
        h.font.name="Arial"
        h.font.size=Pt(20 if i==1 else 15 if i==2 else 13)
        h.font.color.rgb=RGBColor.from_string("193456")
        h.element.rPr.rFonts.set(qn("w:eastAsia"),"黑体")
    for line in text.splitlines():
        match=HEADING.fullmatch(line)
        if match:
            doc.add_heading(match[2],level=len(match[1]))
        elif line.strip():
            doc.add_paragraph(line)
    footer=section.footer.paragraphs[0]
    footer.alignment=1
    field=OxmlElement("w:fldSimple")
    field.set(qn("w:instr"),"PAGE")
    footer._p.append(field)
    buf=BytesIO()
    doc.save(buf)
    with Path(path).open("xb") as stream:
        stream.write(buf.getvalue())
