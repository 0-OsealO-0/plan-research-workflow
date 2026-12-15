"""Offline synthetic package regression. No student project or user profile required."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import portable


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def blocked(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("unexpectedly accepted")


def check(root):
    app=root/"src"/"workbench"
    app.mkdir(parents=True)
    approved={"workbench/signal.csv":digest(b"PUBLIC_SAMPLE")}
    sample=app/"signal.csv"
    sample.write_bytes(b"PUBLIC_SAMPLE")
    sentinels={"private/roster.csv":b"CANARY_ROSTER_7Q2",
               "private/guardian.CSV":b"CANARY_GUARDIAN_5K9",
               "roster.csv":b"CANARY_TOPLEVEL",
               "guardian.CSV":b"CANARY_UPPER",
               "notes.md":b"CANARY_NOTES","photo.png":b"CANARY_IMAGE"}
    for name,marker in sentinels.items():
        target=app/name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(marker)
    # Replay only Preview 3.5's direct-child selection predicate.
    legacy={p.name for p in app.iterdir() if p.suffix in (".py",".js",".html",".md",".csv",".ps1",".png")}
    assert legacy=={"signal.csv","roster.csv","notes.md","photo.png"}
    print("legacy selected",sorted(legacy))
    out=root/"Trial"
    portable.copy_payload(app.parent,out,approved)
    with ZipFile(portable.archive(out,approved)) as z:
        assert z.namelist()==["Trial/workbench/signal.csv"]
        data=z.read(z.namelist()[0])
        assert data==b"PUBLIC_SAMPLE"
        for name,marker in sentinels.items():
            assert marker not in data
            print("excluded",name)
    for raw in (b"C:/Users/synthetic/tool",r"C:\Users\synthetic\file".encode("utf-16le")):
        sample.write_bytes(raw)
        blocked(lambda:portable.copy_payload(app.parent,root/"Bad",{"workbench/signal.csv":digest(raw)}))
    print("profile paths blocked")
    sample.write_bytes(b"CANARY_REPLACED")
    blocked(lambda:portable.copy_payload(app.parent,root/"Other",approved))
    (out/"extra.CSV").write_bytes(b"CANARY_ADDED")
    blocked(lambda:portable.archive(out,approved))
    print("replacement and extra output blocked")


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        check(Path(tmp))
