"""Configure a data-driven study without executing anything on file selection."""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import series


def show(ui, button, windows=None, plan=None):
    project = ui.project
    panel = tk.Toplevel(ui.win)
    panel.title("研迹  /  自定义实验")
    panel.geometry("720x620")
    panel.configure(bg="#f2f5fa")
    panel.grab_set()
    source, script, info = tk.StringVar(), tk.StringVar(), tk.StringVar()
    data = {}
    main = tk.Frame(panel, bg="white", padx=22, pady=15)
    main.pack(fill="both", expand=True, padx=16, pady=16)

    def label(t):
        tk.Label(main, text=t, bg="white", anchor="w", fg="#233555").pack(fill="x", pady=(8, 3))

    def line():
        frame = tk.Frame(main, bg="white")
        frame.pack(fill="x")
        return frame

    def choose():
        name = filedialog.askopenfilename(parent=panel, filetypes=[("CSV / Excel", "*.csv *.xlsx")])
        if not name:
            return
        try:
            raw, cols, rows = series.load(Path(name))
        except Exception as e:
            messagebox.showerror("导入失败", str(e), parent=panel)
            return
        data.update(path=Path(name), sha=series.digest(raw), length=len(rows))
        source.set(f"{Path(name).name}   /   {len(rows)} 行   ·   {len(cols)} 列")
        observed.configure(values=cols)
        reference.configure(values=[""] + cols)
        observed.current(0)
        reference.current(0)
        info.set("首行预览　" + "   ".join(f"{k}: {v}" for k,v in zip(cols, rows[0]))[:70])

    def mode(path=None):
        nonlocal plan
        if path is not None:
            plan = None
        data["path_script"] = path
        script.set(str(path) if path else "内置 · 居中滑动平均")
        parameters.delete("1.0", "end")
        parameters.insert("1.0", '[{"scale":1},{"scale":2}]' if path else "3, 5, 11")
        hint.set("JSON 参数数组，每个对象独立执行一次。仅使用已审阅的可信脚本。" if path
                 else "逗号分隔的正奇数窗宽（单位为采样点），各组使用同一有效区间。")

    def pick():
        name = filedialog.askopenfilename(parent=panel, filetypes=[("Python", "*.py")])
        if name:
            mode(Path(name))

    def start():
        try:
            path = data.get("path")
            if not path:
                raise ValueError("请先选择数据表")
            name, ref, symbol = observed.get(), reference.get(), unit.get().strip()
            if ref == name:
                raise ValueError("观测列与参考列不能相同")
            codepath = data["path_script"]
            text = parameters.get("1.0", "end-1c")
            series.params(text, bool(codepath), data["length"])
            code = codepath.read_bytes() if codepath else None
            if code is not None:
                confirm = (f"将以当前用户权限执行 {codepath} 的副本。脚本可访问本机文件和网络。"
                           "请确认你已审阅并信任此脚本。\n\nSHA-256 " + series.digest(code))
                if not messagebox.askyesno("执行自定义 Python", confirm, parent=panel, default="no"):
                    return
        except Exception as e:
            messagebox.showerror("检查配置", str(e), parent=panel)
            return
        origin = plan if code is None else None
        panel.destroy()
        ui.submit("多组实验", lambda: series.run(project, path, data["sha"], name, ref, symbol, text, code, origin))

    label("01    数据表　 /　 UTF-8 CSV 或 XLSX 第一张表，首行为列名")
    frame = line()
    button(frame, "导入文件", choose).pack(side="left")
    tk.Label(frame, textvariable=source, bg="white").pack(side="left", padx=12)
    tk.Label(main, textvariable=info, bg="white", fg="#536482", anchor="w").pack(fill="x")
    label("02    观测列　　　　　　　　  参考列（可留空）　　　  共用单位")
    frame = line()
    observed = ttk.Combobox(frame, state="readonly", width=19)
    reference = ttk.Combobox(frame, state="readonly", width=19)
    unit = ttk.Entry(frame, width=13)
    for widget in (observed, reference, unit):
        widget.pack(side="left", padx=(0, 10))
    label("请确认两列同单位且按行对齐。留空参考列时不计算重建误差。")
    label("03    实验方法")
    frame = line()
    button(frame, "滑动平均", mode, "#304768").pack(side="left")
    button(frame, "选择 Python 脚本", pick, "#304768").pack(side="left", padx=8)
    tk.Label(main, textvariable=script, anchor="w", bg="white").pack(fill="x")
    label("04    参数组")
    parameters = tk.Text(main, height=3, relief="flat", bg="#edf2ff", padx=9, pady=6)
    parameters.pack(fill="x")
    hint = tk.StringVar()
    tk.Label(main, textvariable=hint, bg="white", anchor="w").pack(fill="x", pady=5)
    button(main, "运行并生成对比图", start).pack(anchor="e", pady=6)
    mode()
    if windows:
        parameters.delete("1.0", "end")
        parameters.insert("1.0", ", ".join(map(str, windows)))
        hint.set("导师建议已填入，可修改。采样率和参考列请自行核实。")
