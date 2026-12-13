"""Shared parsing for numbered references and legacy verification records."""
import re

CITATION = re.compile(r"\[(\d+(?:\s*[,，、\-–]\s*\d+)*)\]")
NEGATIVE = {"pending", "unverified", "failed", "manual_review", "not_applicable",
            "unknown", "none", "null", "n/a", "false", "0", "no", "n", "未核验",
            "未验证", "待核验", "待验证", "未通过", "失败", "需人工复核", "待复核", "否"}
POSITIVE = {"y", "yes", "true", "1", "verified", "已核验"}


def verified(row):
    """Legacy nonempty verifier names are attestations, not DOI/semantic proof."""
    def norm(x):
        return str(x).strip().casefold().replace("-", "_").replace(" ", "_") if x is not None else ""

    person = norm(row.get("verified_by"))
    flag = norm(row.get("verified"))
    if person in NEGATIVE or (flag and flag not in POSITIVE):
        return False
    return bool(person) or flag in POSITIVE


def parse_citations(text):
    nums = set()
    for m in CITATION.finditer(text):
        for part in re.split(r"[,，、]", m.group(1)):
            ends = re.split(r"[\-–]", part)
            if len(ends) == 1:
                nums.add(int(part))
            elif len(ends) == 2:
                lo, hi = map(int, ends)
                if 0 <= hi - lo < 200:
                    nums.update(range(lo, hi + 1))
    return nums
