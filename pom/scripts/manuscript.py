"""Conservative, non-recursive selection of manuscript inputs."""
from pathlib import Path

DEFAULT_DRAFT_NAMES = ["draft_v3_seu.md", "draft.md", "content.md", "正文.md", "manuscript.md", "稿.md"]

GENERATED = {"report.md", "language-report.md", "results-candidates.md", "contrib-candidates.md",
             "runlog.md", "report.html", "report.json", "receipt.json"}


def candidates_in(directory):
    return [directory / name for name in DEFAULT_DRAFT_NAMES if (directory / name).is_file()]


def find_draft(pom, explicit=None):
    """Only known manuscript names are eligible for automatic selection."""
    if explicit:
        path = Path(explicit).resolve()
        if not path.is_file() or path.name.casefold() in GENERATED:
            raise ValueError(f"草稿不存在或属于生成文件：{path}")
    else:
        candidates = candidates_in(pom.parent)
        if len(candidates) != 1:
            return None
        path = candidates[0].resolve()
    if path == pom or path.name.casefold() in GENERATED or path.suffix.lower() not in {".md", ".markdown", ".txt"}:
        raise ValueError(f"请指定 Markdown 或纯文本正文：{path}")
    if not path.read_bytes().decode("utf-8-sig", errors="replace").strip():
        raise ValueError(f"正文为空：{path}")
    return path
