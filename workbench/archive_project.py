"""Versioned, checked local project backups. Restore only trusted personal archives."""
import hashlib
import json
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED, BadZipFile

import projects as lab

MAX_BYTES = 2 * 1024**3
MAX_FILES = 20000


def check_name(name):
    parts = name.split("/")
    if ("\\" in name or ":" in name or any(
            p in ("", ".", "..") or p.endswith((" ", ".")) or PureWindowsPath(p).is_reserved()
            for p in parts)):
        raise ValueError("备份包含不适用的文件名")


def transfer(src, dst):
    h = hashlib.sha256()
    for chunk in iter(lambda: src.read(1024*1024), b""):
        h.update(chunk)
        dst.write(chunk)
    return h.hexdigest()


def backup(project, target):
    if target.resolve().is_relative_to(project.resolve()) or target.exists():
        raise ValueError("请选择项目目录之外的新文件名。")
    files = {}
    size = 0
    with TemporaryDirectory(dir=target.parent) as temp:
        pending = Path(temp) / "writing.zip"
        with ZipFile(pending, "x", compression=ZIP_DEFLATED, compresslevel=3) as z:
            for path in project.rglob("*"):
                if path.is_symlink() or not path.resolve().is_relative_to(project.resolve()):
                    raise ValueError("请先移除项目内的外部链接。")
                if not path.is_file():
                    continue
                name = path.relative_to(project).as_posix()
                check_name(name)
                size += path.stat().st_size
                if size > MAX_BYTES or len(files) >= MAX_FILES:
                    raise ValueError("项目超过 2 GiB 或 20000 个文件，请分开归档。")
                with path.open("rb") as src, z.open("data/"+name, "w") as dst:
                    files[name] = transfer(src, dst)
            z.writestr("manifest.json", json.dumps(dict(format="yanji-1", files=files)))
        with ZipFile(pending) as z:
            if z.testzip():
                raise ValueError("备份校验失败")
        pending.rename(target)
    return target


def restore(root, source):
    result = root / lab.stamp()
    try:
        with TemporaryDirectory(dir=root) as temp, ZipFile(source) as z:
            folder = Path(temp) / "project"
            infos = z.infolist()
            if len(infos) > MAX_FILES+1 or z.getinfo("manifest.json").file_size > 16*1024**2:
                raise ValueError("备份清单过大")
            meta = json.loads(z.read("manifest.json"))
            files = meta["files"]
            if (meta["format"] != "yanji-1" or not isinstance(files, dict)
                    or "project.json" not in files or len(infos) != len(files)+1
                    or sum(i.file_size for i in infos) > MAX_BYTES+16*1024**2):
                raise ValueError("备份版本、大小或清单不符")
            for name, expected in files.items():
                check_name(name)
                dest = folder / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                with z.open("data/"+name) as src, dest.open("xb") as dst:
                    if transfer(src, dst) != expected:
                        raise ValueError("文件摘要不符：" + name)
            data = lab.read(folder/"project.json")
            if not all(isinstance(data[k], str) and data[k].strip() for k in lab.DEFAULT):
                raise ValueError("项目内容不完整")
            (folder / ".restored").write_bytes(b"")
            folder.rename(result)
    except (BadZipFile, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("无法读取研迹备份，请使用完整的个人备份 ZIP。") from exc
    return result
