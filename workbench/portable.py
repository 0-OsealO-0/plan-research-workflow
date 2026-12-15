"""Build a Windows x64 portable folder from a trusted stock CPython 3.12 install."""
import argparse
import hashlib
import json
from zipfile import ZipFile, ZIP_DEFLATED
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


def require(ok,message):
    if not ok:
        raise ValueError(message)


def check_profile_path(raw):
    # Check both literal and escaped absolute Windows profile paths.
    lower=raw.lower()
    for sep in ("/",chr(92),chr(92)*2):
        prefix=sep+"users"+sep
        for codec in ("utf8","utf-16le"):
            require(prefix.encode(codec) not in lower,"Review user-profile path in application file")


def copy_payload(root,out,approved):
    for name,digest in approved.items():
        path=root/name
        require(path.resolve()==path.absolute() and path.is_file(),f"Missing or linked asset: {name}")
        raw=path.read_bytes()
        if path.suffix not in (".png",".ico"):
            raw=raw.replace(b"\r\n",b"\n")
        require(hashlib.sha256(raw).hexdigest()==digest,f"Review changed asset: {name}")
        check_profile_path(raw)
        dest=out/("从这里开始.txt" if name=="workbench/trial.txt" else name)
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(raw)


def archive(out,inventory):
    """Only package the original inventory. Refuse additions and byte changes."""
    target=out.with_name(out.name+"-win64.zip")
    actual={p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
    require(actual==set(inventory),"Unexpected or missing file in staging folder")
    require(len({k.casefold() for k in inventory})==len(inventory),"Ambiguous Windows names")
    with ZipFile(target,"x",compression=ZIP_DEFLATED,compresslevel=3) as z:
        for name,digest in sorted(inventory.items()):
            path=out/name
            require(path.resolve()==path.absolute(),"Linked output")
            raw=path.read_bytes()
            require(hashlib.sha256(raw).hexdigest()==digest,"Changed output")
            z.writestr(out.name+"/"+name,raw)
    with ZipFile(target) as z:
        require(len(z.infolist())==len(inventory),"Wrong ZIP entry count")
        for name,digest in inventory.items():
            require(hashlib.sha256(z.read(out.name+"/"+name)).hexdigest()==digest,"ZIP mismatch")
    return target


def build(out):
    lock=json.loads((HERE/"portable-assets.json").read_text(encoding="utf8"))
    approved=lock["assets"]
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
    copy_payload(HERE.parent,out,approved)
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
    subprocess.run([compiler, "/nologo", "/target:winexe", "/win32icon:"+str(out/"workbench/yanji.ico"), "/out:ResearchLab.exe",
                    "/reference:System.Windows.Forms.dll", "Launcher.cs"], cwd=out, check=True)
    copy(out/"ResearchLab.exe",out/"YanjiStudio.exe")
    inventory={p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
               for p in out.rglob("*") if p.is_file()}
    expected={"从这里开始.txt" if k=="workbench/trial.txt" else k:v for k,v in approved.items()}
    generated={"Launcher.cs","YanjiStudio.exe","ResearchLab.exe","packages.txt"}
    runtime={k:v for k,v in inventory.items() if k.startswith("runtime/")}
    require(set(inventory)==set(expected)|generated|set(runtime),"Unexpected build output")
    require(all(inventory[k]==v for k,v in expected.items()),"Asset mismatch")
    require(hashlib.sha256(json.dumps(runtime,sort_keys=True).encode()).hexdigest()
            ==lock["runtime_sha256"],"Review runtime changes before distributing")
    print(out)
    return inventory


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--zip",action="store_true")
    args=parser.parse_args()
    out=args.out.resolve()
    inventory=build(out)
    if args.zip:
        print(archive(out,inventory))
