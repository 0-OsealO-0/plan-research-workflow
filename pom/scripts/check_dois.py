# -*- coding: utf-8 -*-
"""批量验证 DOI 是否可解析（只做事实检查，不改 verified_by）。

判定：
- doi.org 返回 302/301 并在 Location 给出目标 → ok
- 返回 404 → invalid（DOI 未注册）
- 其它（403 反爬、超时、5xx）→ unknown，人工复核

用法：
  python check_dois.py --citations citations.csv --out citations.checked.csv --workers 6
"""
from __future__ import annotations

import argparse
import csv
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = "plan-research-workflow/0.1 (mailto:research@seu.edu.cn)"


def doi_of(url: str) -> str:
    u = (url or "").strip()
    if u.startswith("https://doi.org/"):
        return u[len("https://doi.org/"):]
    if u.startswith("http://doi.org/"):
        return u[len("http://doi.org/"):]
    if u.startswith("10."):
        return u
    return ""


def head(url: str, timeout: float = 15.0) -> tuple[int | None, str, str]:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as fh:
            # urllib 会自动跟随 302：最终 URL 若已离开 doi.org 说明解析成功
            location = fh.headers.get("Location") or ""
            if not location and fh.url and "doi.org" not in fh.url:
                location = fh.url
            return fh.status, location, fh.url
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location") or "", f"HTTP {e.code}"
    except Exception as e:  # noqa: BLE001
        return None, "", f"{type(e).__name__}"


def check(url: str) -> tuple[str, str, str]:
    """返回 (status, target_host, note)。"""
    doi = doi_of(url)
    if not doi:
        return "n/a", "", "非 DOI"
    endpoint = f"https://doi.org/{doi}"
    code, location, note = head(endpoint)
    if code is not None and 200 <= code < 400 and Location_host(location) and "doi.org" not in Location_host(location):
        return "ok", Location_host(location), f"{code} -> {Location_host(location)}"
    if code in (301, 302, 303, 307, 308):
        host = Location_host(location)
        return "ok", host, f"{code}"
    if code == 404:
        return "invalid", "", "doi.org 404"
    if code in (401, 403, 405) or code is None:
        # HEAD 被拒时用 GET 再试一次
        req = urllib.request.Request(endpoint, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=20) as fh:
                return "ok", Location_host(fh.url), f"GET {fh.status}"
        except urllib.error.HTTPError as e:
            return ("unknown", "", f"GET HTTP {e.code}") if e.code != 404 else ("invalid", "", "GET 404")
        except Exception as e:  # noqa: BLE001
            return "unknown", "", f"GET {type(e).__name__}"
    return "unknown", "", note or f"HTTP {code}"


def Location_host(location: str) -> str:
    from urllib.parse import urlparse

    try:
        return urlparse(location).hostname or ""
    except Exception:  # noqa: BLE001
        return ""


def cr_title(doi: str) -> tuple[str, str]:
    """用 Crossref 元数据取标题；查不到返回 ("", "")。"""
    import json
    import urllib.parse

    req_headers = {"User-Agent": UA}
    try:
        if doi.lower().startswith("10.48550/arxiv"):
            url = "https://api.datacite.org/dois/" + urllib.parse.quote(doi, safe="/")
            with urllib.request.urlopen(urllib.request.Request(url, headers=req_headers), timeout=20) as fh:
                data = json.loads(fh.read().decode("utf-8", "replace"))
            titles = ((data.get("data") or {}).get("attributes") or {}).get("titles") or []
            title = (titles[0].get("title", "") if titles else "").strip()
            return ("", "") if not title else ("ok", title)
        url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="")
        with urllib.request.urlopen(urllib.request.Request(url, headers=req_headers), timeout=20) as fh:
            data = json.loads(fh.read().decode("utf-8", "replace"))
        title = " ".join((data.get("message") or {}).get("title") or [""]).strip()
        return ("", "") if not title else ("ok", title)
    except Exception:  # noqa: BLE001
        return "", ""


def title_ratio(raw: str, title: str) -> float:
    import difflib
    import re

    def norm(s: str) -> str:
        s = s.lower()
        s = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", s)
        return re.sub(r"\s+", " ", s).strip()

    nt, nc = norm(raw), norm(title)
    if not nc:
        return 0.0
    if nc in nt:
        return 1.0
    return round(difflib.SequenceMatcher(None, nt, nc).ratio(), 3)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--citations", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args(argv)

    rows = list(csv.DictReader(open(a.citations, encoding="utf-8")))
    if not rows:
        print("E: CSV 无数据", file=sys.stderr)
        return 1
    urls = [r.get("doi_or_url", "") for r in rows]

    def work(u: str):
        return check(u)

    with ThreadPoolExecutor(max_workers=max(1, a.workers)) as ex:
        results = list(ex.map(work, urls))

    stats = {"ok": 0, "invalid": 0, "unknown": 0, "n/a": 0}
    for r, (st, host, note) in zip(rows, results):
        r["title_ratio"] = ""
        r["cr_title"] = ""
        if st != "ok" and r.get("doi_or_url"):
            # doi.org 被出版商反爬挡住时，退一步用 Crossref 元数据证明 DOI 已注册
            mark, t = cr_title(doi_of(r.get("doi_or_url", "")))
            if t:
                st, host, note = "ok", "crossref", "Crossref 元数据（doi.org 被挡）"
                r["cr_title"] = t
        if st == "ok" and not r["cr_title"]:
            _, t = cr_title(doi_of(r.get("doi_or_url", "")))
            r["cr_title"] = t
        if r["cr_title"]:
            r["title_ratio"] = f"{title_ratio(r.get('raw', ''), r['cr_title']):.2f}"
        r["doi_status"] = st
        r["doi_target"] = host
        r["doi_note"] = note
        stats[st] += 1

    fields = list(rows[0].keys())
    with open(a.out, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"[OK] {len(rows)} 条 -> {a.out}")
    print(f"     ok={stats['ok']} invalid={stats['invalid']} unknown={stats['unknown']} n/a={stats['n/a']}")
    bad = [r["id"] for r in rows if r["doi_status"] == "invalid"]
    if bad:
        print(f"     invalid 编号：{'、'.join(bad)}")
    return 0 if stats["invalid"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
