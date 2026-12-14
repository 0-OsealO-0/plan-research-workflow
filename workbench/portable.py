"""Build a Windows x64 portable folder from a trusted stock CPython 3.12 install."""
import argparse
from importlib import metadata
from pathlib import Path
import shutil
import subprocess
import sys
import os

HERE = Path(__file__).resolve().parent
PACKAGES = ("PyYAML matplotlib numpy openpyxl et-xmlfile fonttools kiwisolver contourpy "
            "cycler pillow packaging pyparsing python-dateutil six python-docx lxml typing_extensions").split()


def copy(src, dest):
    dest.parent.mkdir(exist_ok=True, parents=True)
    shutil.copy2(src, dest)


def build(out):
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12):
        raise RuntimeError("Requires Windows Python 3.12")
    out.mkdir()
    base = Path(sys.base_prefix)
    rt = out / "runtime"
    for name in ["python.exe", "pythonw.exe", "python3.dll", "python312.dll",
                 "vcruntime140.dll", "vcruntime140_1.dll", "LICENSE.txt"]:
        copy(base/name, rt/name)
    for name in ("DLLs", "Lib", "tcl"):
        shutil.copytree(base/name, rt/name, ignore=shutil.ignore_patterns(
            "site-packages", "__pycache__", "*.pyc", "test", "tests", "idlelib", "ensurepip"))
    (rt/"python312._pth").write_text(".\nDLLs\nLib\nLib/site-packages\n../workbench\n../pom/scripts\n../examples/denoise\nimport site\n", encoding="ascii")
    versions = []
    for name in PACKAGES:
        dist = metadata.distribution(name)
        versions.append(f"{name}=={dist.version}")
        for rel in dist.files or []:
            if ".." in rel.parts or "__pycache__" in rel.parts or rel.suffix == ".pyc":
                continue
            src = Path(dist.locate_file(rel))
            if src.is_file():
                copy(src, rt/"Lib/site-packages"/rel)
    (out/"packages.txt").write_text("\n".join(versions), encoding="utf8")
    for part in ("workbench", "pom/scripts", "examples/denoise"):
        for src in (HERE.parent/part).iterdir():
            if src.name == "intake_cases.json" or src.suffix in (".py", ".js", ".html", ".md", ".csv", ".ps1", ".png"):
                copy(src, out/part/src.name)
    copy(HERE.parent/"LICENSE", out/"LICENSE")
    copy(HERE/"trial.txt", out/"从这里开始.txt")
    launcher = out/"Launcher.cs"
    launcher.write_text(r'''using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
class Launcher {
    [STAThread] static int Main(string[] args) {
        try {
            var root = AppDomain.CurrentDomain.BaseDirectory;
            bool studio = Path.GetFileNameWithoutExtension(Application.ExecutablePath) == "YanjiStudio";
            bool test = args.Length == 1 && args[0] == "--self-test";
            var script = studio ? @"workbench\studio.py" + (test ? " --self-test" : "") :
                         (test ? @"workbench\check_mentor.py" : @"workbench\desktop.py");
            var cmd = new ProcessStartInfo(Path.Combine(root, @"runtime\python.exe"),
                "-X utf8 " + script);
            cmd.WorkingDirectory = root;
            cmd.UseShellExecute = false;
            cmd.CreateNoWindow = true;
            cmd.RedirectStandardError = true;
            using (var p = Process.Start(cmd)) {
                var error = p.StandardError.ReadToEnd();
                p.WaitForExit();
                if (p.ExitCode != 0 && args.Length == 0) MessageBox.Show(error, "Research Lab");
                return p.ExitCode;
            }
        } catch (Exception e) { MessageBox.Show(e.Message); return 1; }
    }
}''', encoding="ascii")
    compiler = Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    subprocess.run([compiler, "/nologo", "/target:winexe", "/win32icon:"+str(HERE/"yanji.ico"), "/out:ResearchLab.exe",
                    "/reference:System.Windows.Forms.dll", "Launcher.cs"], cwd=out, check=True)
    copy(out/"ResearchLab.exe",out/"YanjiStudio.exe")
    print(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    build(parser.parse_args().out.resolve())
