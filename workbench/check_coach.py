"""Offline GUI checks. No model or user files required."""
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import time
import tkinter as tk
import coach
import desktop
import journey
from check_journey import widgets, click


def check(folder):
    assert "均见于" in coach.quote_note("依据“测试”","这是测试")
    assert "未逐字匹配" in coach.quote_note("依据“矛盾”","这是测试")
    assert "未识别" in coach.quote_note("测试","测试")
    root=tk.Tk()
    root.withdraw()
    ui=desktop.Desktop(root,folder)
    ui.home.input.insert("1.0","我想写课程论文")
    ui.home.suggest()
    click(root.grab_current(),"确认并打开工作区")
    panel=root.grab_current()
    body=next(widgets(panel,tk.Text))
    body.insert("end","私人笔记")
    original=body.get("1.0","end-1c")
    click(panel,"随身导师")
    w=root.grab_current()
    click(w,"帮我选题")
    question,excerpt,output=list(widgets(w,tk.Text))
    assert "频段" in output.get("1.0","end")
    click(w,"核对文献")
    click(w,"预览发送内容")
    assert root.grab_current()==w
    next(widgets(w,tk.Entry)).insert(0,"合成出处")
    excerpt.insert("1.0","合成材料")
    question.insert("1.0","有哪些局限")
    def wait():
        limit=time.monotonic()+4
        while str(question["state"])=="disabled":
            root.update()
            assert time.monotonic()<limit
    with patch("dsh_local.ask",return_value={"answer":"测试建议"}) as ask:
        click(w,"预览发送内容")
        click(root.grab_current(),"取消")
        assert not ask.called
        click(w,"预览发送内容")
        click(root.grab_current(),"确认发送至 DSH")
        wait()
        spec=ask.call_args.args[0]
        assert "私人笔记" not in str(spec) and spec["files"]==[]
        assert spec["context"]["摘录"]=="合成材料"
        assert "测试建议" in output.get("1.0","end")
        click(w,"保存到导师笔记")
        click(w,"查看笔记")
        assert "合成出处" in journey.route(ui.project)["coach_notes"][0]["text"]
        click(w,"今天怎么做")
        click(w,"预览发送内容")
        ask.side_effect=RuntimeError("offline")
        click(root.grab_current(),"确认发送至 DSH")
        wait()
        assert "合成材料" not in str(ask.call_args)
        assert "怎样算完成" in output.get("1.0","end")
        assert body.get("1.0","end-1c")==original
    root.destroy()


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        check(Path(folder))
    print("coach OK")
