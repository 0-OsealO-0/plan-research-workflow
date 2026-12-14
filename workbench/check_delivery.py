"""Complete offline course-report workflow using deliberately synthetic readings."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import tkinter as tk

import delivery
import desktop
import journey
import manuscript_io as io
import projects as lab
from check_journey import click, widgets


def check(folder):
    ref="\n## 参考文献\n[1] 合成教学记录，测试用。"
    for sentence,needle in [
        ("AI建议称基线准确率为90%，本文据此论证。","AI 建议"),
        ("表2显示准确率提升5%，模型显著更优。","不一致"),
        ("已有研究表明该方法在大规模数据上更稳定。","同句编号引用")]:
        assert needle in delivery.review(sentence+ref,"","准确率提升=18%",{})
    assert "同句编号引用" not in delivery.review("已有研究指出方法对噪声敏感[1]。"+ref,"","",{})
    assert delivery.measurements("耗时为12ms","耗时=12s")
    assert not delivery.measurements("耗时为12ms","耗时=12.0ms")
    note="这条未验证的推测需要进一步研究"
    assert "AI 建议" in delivery.review(note,"","",{"coach_notes":[{"text":"【AI 建议 · 待核实】\n"+note}]})
    root=tk.Tk()
    ui=desktop.Desktop(root,folder)
    request="两周后交课程论文，不少于100字。至少1篇文献。必须包含：方法、结果、结论。"
    ui.home.input.insert("1.0",request)
    ui.home.suggest()
    click(root.grab_current(),"确认并打开工作区")
    panel=root.grab_current()
    project=ui.project
    path=project/"runs"/"synthetic"/"run.json"
    path.parent.mkdir(parents=True)
    lab.write(path,dict(state="完成",metrics={"平均耗时":dict(after=12,unit="ms")}))
    other=project/"runs"/"z-series"/"run.json"
    other.parent.mkdir(parents=True)
    lab.write(other,dict(state="完成",metrics=[{"RMSE":{"value":0.1,"unit":"V"}}]))
    click(panel,"写作工作台")
    desk=root.grab_current()
    report,brief,evidence,editor=list(widgets(desk,tk.Text))
    assert request in brief.get("1.0","end") and request not in editor.get("1.0","end")
    draft="""# 不同设置下的任务耗时比较（合成练习）
## 研究问题
在输入和设备保持一致时，两种设置的平均耗时是否相同？
## 方法
本练习使用模拟记录[1]。甲组耗时为十和十四毫秒，乙组为十五和十七毫秒，分别计算算术平均值。
## 结果
甲组平均耗时为19ms。乙组两次记录的均值为十六毫秒。
## 结论
在这组模拟数据中，甲组耗时较短。样本量很小，且数据为人工构造，无法推断实际设备的性能。"""+ref
    editor.delete("1.0","end")
    editor.insert("1.0",draft)
    click(desk,"追加最近实验指标")
    click(desk,"交稿检查")
    assert "不一致" in report.get("1.0","end") and report.winfo_ismapped()
    corrected=draft.replace("19ms","12ms")
    editor.delete("1.0","end")
    editor.insert("1.0",corrected)
    root.update()
    assert not report.frame.winfo_manager()
    click(desk,"交稿检查")
    result=report.get("1.0","end")
    assert "不一致" not in result and "未发现缺项" in result,result
    dest=folder/"合成报告.docx"
    with patch("writing.filedialog.asksaveasfilename",return_value=str(dest)):
        click(desk,"导出 Word")
    click(desk,"保存并返回")
    data=journey.route(project)
    assert "synthetic" in data["evidence"]["课程报告"]
    assert io.load(dest)[0].strip()==corrected.strip()
    root.destroy()


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        check(Path(folder))
    print("delivery OK")
