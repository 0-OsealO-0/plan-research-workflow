"""Offline writing workspace acceptance."""
from pathlib import Path
import tempfile
import tkinter as tk
from unittest.mock import patch

from docx import Document
import desktop
import projects as lab
import journey
import manuscript_io as io
from check_journey import click, widgets


def check(root):
    source=root/"原件.docx"
    doc=Document()
    doc.add_heading("滑动平均与信号失真",1)
    doc.add_heading("方法",2)
    doc.add_paragraph("在同一段合成信号上比较两种窗宽。")
    doc.add_heading("结果",2)
    doc.add_heading("观察",3)
    doc.add_paragraph("此处仅为导入测试。")
    table=doc.add_table(rows=1,cols=2)
    table.cell(0,0).text="窗宽"
    table.cell(0,1).text="五点"
    doc.save(source)
    original=source.read_bytes()
    text,_=io.load(source)
    assert "窗宽 | 五点" in text
    moved=io.move(text,1,1)
    assert moved.index("观察") < moved.index("方法")
    report=io.check(text+"\n[2]\n## 参考文献\n[1] 合成条目\n[1] 重复","不少于3000字。至少5篇文献。必须包含：方法、结论。")
    for x in ("低于最低","编号参考条目数量不足","重复编号","无条目","未找到要求的标题 · 结论"):
        assert x in report, report
    assert io.cite_ids("[1,3–5]")=={1,3,4,5}
    try:
        io.export(source,text)
        raise AssertionError("overwritten")
    except FileExistsError:
        assert source.read_bytes()==original
    project=lab.save(root,lab.DEFAULT)
    lab.write(project/"journey.json",dict(stage="write",kind="课程报告",pages={},materials=[]))
    win=tk.Tk()
    win.withdraw()
    ui=desktop.Desktop(win,root)
    ui.load(project)
    panel=ui.roadmap()
    click(win.grab_current(),"写作工作台")
    desk=win.grab_current()
    with patch("writing.filedialog.askopenfilename",return_value=str(source)):
        click(desk,"导入稿件")
        click(win.grab_current(),"已核对，备份并替换")
    assert list((project/"draft-backups").glob("*.json"))
    click(desk,"插入引用")
    modal=win.grab_current()
    next(widgets(modal,tk.Text)).insert("1.0","教学用模拟条目，不作为真实来源。")
    click(modal,"在正文光标处插入编号并追加条目")
    dest=root/"导出稿.docx"
    with patch("writing.filedialog.asksaveasfilename",return_value=str(dest)):
        click(desk,"导出 Word")
    click(desk,"保存并返回")
    final=journey.page(journey.route(project))["text"]
    assert "[1]" in final and "## 参考文献" in final
    assert io.load(dest)[0].strip()==final.replace("\n\n","\n").strip()
    assert source.read_bytes()==original
    win.destroy()


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder))
    print("writing OK")
