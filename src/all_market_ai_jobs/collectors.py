"""Polite, company-agnostic collectors across open public job APIs (zero anti-bot bypass)."""
from __future__ import annotations

import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

from all_market_ai_jobs.db import compute_posting_hash, normalize_company
from all_market_ai_jobs.extractor import analyze_posting, is_ai_posting, strip_html

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


def _ssl_ctx() -> ssl.SSLContext:
    return ssl.create_default_context()


def _http_get_json(url: str, timeout: float = 15.0) -> tuple[int, Any, str]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx()) as resp:
            raw = resp.read(20_000_000).decode("utf-8", errors="ignore")
            return int(resp.status), json.loads(raw), ""
    except urllib.error.HTTPError as exc:
        return int(exc.code), None, f"HTTP {exc.code}"
    except Exception as exc:
        return 0, None, str(exc)[:180]


def _int_or_none(val: Any) -> int | None:
    if val is None or val == "":
        return None
    try:
        n = int(float(str(val).replace(",", "").replace("$", "").strip()))
        return n if n > 0 else None
    except Exception:
        return None


def _build_posting(
    *,
    source_name: str,
    external_id: str,
    company_name: str,
    title: str,
    location: str,
    description_raw: str,
    url: str,
    posted_at: str,
    tags: list[str],
    now_utc: str,
    is_remote_hint: bool | None = None,
    api_salary_min: int | None = None,
    api_salary_max: int | None = None,
    api_currency: str = "",
) -> dict[str, Any]:
    desc = strip_html(description_raw)[:12000]
    analysis = analyze_posting(
        company_name,
        title,
        location,
        desc,
        is_remote_hint=is_remote_hint,
        api_salary_min=api_salary_min,
        api_salary_max=api_salary_max,
        api_currency=api_currency,
    )
    return {
        "posting_hash": compute_posting_hash(company_name, title, url or external_id),
        "source_name": source_name,
        "external_id": str(external_id),
        "company_name": company_name.strip() or "Unknown",
        "company_norm": normalize_company(company_name),
        "title": title.strip(),
        "location": location.strip(),
        "region": analysis["region"],
        "work_mode": analysis["work_mode"],
        "vertical": analysis["vertical"],
        "job_family": analysis["job_family"],
        "seniority": analysis["seniority"],
        "salary_min": analysis["salary_min"],
        "salary_max": analysis["salary_max"],
        "salary_currency": analysis["salary_currency"],
        "posted_at": str(posted_at or ""),
        "url": str(url or ""),
        "description_text": desc,
        "tags_json": json.dumps(tags[:15]),
        "collected_at_utc": now_utc,
    }


def _make_receipt(
    source_key: str,
    source_name: str,
    endpoint: str,
    status: str,
    http_status: int,
    raw_scanned: int,
    posts: list[dict[str, Any]],
    t0: float,
    error_note: str = "",
) -> dict[str, Any]:
    return {
        "source_key": source_key,
        "source_name": source_name,
        "endpoint": endpoint,
        "status": status,
        "http_status": http_status,
        "raw_items_scanned": raw_scanned,
        "ai_jobs_matched": len(posts),
        "jds_with_text": sum(1 for p in posts if len(p["description_text"]) >= 120),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        "error_note": error_note,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def collect_remotive() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    t0 = time.perf_counter()
    now_utc = datetime.now(timezone.utc).isoformat()
    url = "https://remotive.com/api/remote-jobs"
    code, data, err = _http_get_json(url, timeout=20.0)
    if code != 200 or not isinstance(data, dict):
        return _make_receipt("remotive", "remotive", url, "http_error", code, 0, [], t0, err), []
    jobs = data.get("jobs") or []
    posts: list[dict[str, Any]] = []
    for item in jobs:
        title = str(item.get("title") or "").strip()
        desc_raw = str(item.get("description") or "")
        tags = [str(t) for t in (item.get("tags") or []) if t]
        if not is_ai_posting(title, strip_html(desc_raw), tags):
            continue
        posts.append(
            _build_posting(
                source_name="remotive",
                external_id=str(item.get("id") or ""),
                company_name=str(item.get("company_name") or ""),
                title=title,
                location=str(item.get("candidate_required_location") or "Remote"),
                description_raw=f"{item.get('salary') or ''} {desc_raw}",
                url=str(item.get("url") or ""),
                posted_at=str(item.get("publication_date") or ""),
                tags=tags,
                now_utc=now_utc,
                is_remote_hint=True,
            )
        )
    return _make_receipt("remotive", "remotive", url, "ok", code, len(jobs), posts, t0), posts


def collect_remoteok() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    t0 = time.perf_counter()
    now_utc = datetime.now(timezone.utc).isoformat()
    url = "https://remoteok.com/api"
    code, data, err = _http_get_json(url, timeout=20.0)
    if code != 200 or not isinstance(data, list):
        return _make_receipt("remoteok", "remoteok", url, "http_error", code, 0, [], t0, err), []
    # First entry is legal/metadata object
    items = [x for x in data if isinstance(x, dict) and x.get("position")]
    posts: list[dict[str, Any]] = []
    for item in items:
        title = str(item.get("position") or "").strip()
        desc_raw = str(item.get("description") or "")
        tags = [str(t) for t in (item.get("tags") or []) if t]
        if not is_ai_posting(title, strip_html(desc_raw), tags):
            continue
        posts.append(
            _build_posting(
                source_name="remoteok",
                external_id=str(item.get("id") or item.get("slug") or ""),
                company_name=str(item.get("company") or ""),
                title=title,
                location=str(item.get("location") or "Worldwide"),
                description_raw=desc_raw,
                url=str(item.get("url") or item.get("apply_url") or ""),
                posted_at=str(item.get("date") or ""),
                tags=tags,
                now_utc=now_utc,
                is_remote_hint=True,
                api_salary_min=_int_or_none(item.get("salary_min")),
                api_salary_max=_int_or_none(item.get("salary_max")),
                api_currency="USD" if item.get("salary_min") else "",
            )
        )
    return _make_receipt("remoteok", "remoteok", url, "ok", code, len(items), posts, t0), posts


def collect_workingnomads() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    t0 = time.perf_counter()
    now_utc = datetime.now(timezone.utc).isoformat()
    url = "https://www.workingnomads.com/api/exposed_jobs/"
    code, data, err = _http_get_json(url, timeout=20.0)
    if code != 200 or not isinstance(data, list):
        return _make_receipt("workingnomads", "workingnomads", url, "http_error", code, 0, [], t0, err), []
    posts: list[dict[str, Any]] = []
    for idx, item in enumerate(data):
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        desc_raw = str(item.get("description") or "")
        raw_tags = str(item.get("tags") or "")
        tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
        if not is_ai_posting(title, strip_html(desc_raw), tags):
            continue
        posts.append(
            _build_posting(
                source_name="workingnomads",
                external_id=str(item.get("url") or idx),
                company_name=str(item.get("company_name") or ""),
                title=title,
                location=str(item.get("location") or "Remote"),
                description_raw=desc_raw,
                url=str(item.get("url") or ""),
                posted_at=str(item.get("pub_date") or ""),
                tags=tags,
                now_utc=now_utc,
                is_remote_hint=True,
            )
        )
    return _make_receipt("workingnomads", "workingnomads", url, "ok", code, len(data), posts, t0), posts


def collect_jobicy() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    t0 = time.perf_counter()
    now_utc = datetime.now(timezone.utc).isoformat()
    base = "https://jobicy.com/api/v2/remote-jobs"
    queries = ("ai", "machine-learning", "data-science", "llm", "python")
    seen_ids: set[str] = set()
    posts: list[dict[str, Any]] = []
    total_scanned = 0
    last_code = 0
    for q in queries:
        url = f"{base}?count=50&tag={urllib.parse.quote(q)}"
        code, data, _ = _http_get_json(url, timeout=15.0)
        last_code = code or last_code
        if code != 200 or not isinstance(data, dict):
            continue
        jobs = data.get("jobs") or []
        total_scanned += len(jobs)
        for item in jobs:
            jid = str(item.get("id") or "")
            if jid in seen_ids:
                continue
            seen_ids.add(jid)
            title = str(item.get("jobTitle") or "").strip()
            desc_raw = str(item.get("jobDescription") or item.get("jobExcerpt") or "")
            tags = [str(x) for x in (item.get("jobIndustry") or []) if x]
            if not is_ai_posting(title, strip_html(desc_raw), tags):
                continue
            posts.append(
                _build_posting(
                    source_name="jobicy",
                    external_id=jid,
                    company_name=str(item.get("companyName") or ""),
                    title=title,
                    location=str(item.get("jobGeo") or "Anywhere"),
                    description_raw=desc_raw,
                    url=str(item.get("url") or ""),
                    posted_at=str(item.get("pubDate") or ""),
                    tags=tags,
                    now_utc=now_utc,
                    is_remote_hint=True,
                    api_salary_min=_int_or_none(item.get("salaryMin")),
                    api_salary_max=_int_or_none(item.get("salaryMax")),
                    api_currency=str(item.get("salaryCurrency") or ""),
                )
            )
    status = "ok" if last_code == 200 else "http_error"
    return _make_receipt("jobicy", "jobicy", base, status, last_code, total_scanned, posts, t0), posts


def collect_himalayas(max_pages: int = 12) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    t0 = time.perf_counter()
    now_utc = datetime.now(timezone.utc).isoformat()
    base = "https://himalayas.app/jobs/api"
    posts: list[dict[str, Any]] = []
    total_scanned = 0
    last_code = 0
    for page in range(max_pages):
        offset = page * 100
        url = f"{base}?limit=100&offset={offset}"
        code, data, _ = _http_get_json(url, timeout=15.0)
        last_code = code or last_code
        if code != 200 or not isinstance(data, dict):
            break
        jobs = data.get("jobs") or []
        if not jobs:
            break
        total_scanned += len(jobs)
        for item in jobs:
            title = str(item.get("title") or "").strip()
            desc_raw = str(item.get("description") or item.get("excerpt") or "")
            tags = [str(x) for x in (item.get("categories") or []) if x]
            if not is_ai_posting(title, strip_html(desc_raw), tags):
                continue
            locs = item.get("locationRestrictions") or []
            loc_str = ", ".join(str(x) for x in locs) if isinstance(locs, list) and locs else "Worldwide"
            posts.append(
                _build_posting(
                    source_name="himalayas",
                    external_id=str(item.get("guid") or item.get("applicationLink") or ""),
                    company_name=str(item.get("companyName") or ""),
                    title=title,
                    location=loc_str,
                    description_raw=desc_raw,
                    url=str(item.get("applicationLink") or item.get("guid") or ""),
                    posted_at=str(item.get("pubDate") or ""),
                    tags=tags,
                    now_utc=now_utc,
                    is_remote_hint=True,
                    api_salary_min=_int_or_none(item.get("minSalary")),
                    api_salary_max=_int_or_none(item.get("maxSalary")),
                    api_currency=str(item.get("currency") or ""),
                )
            )
        time.sleep(0.15)
    status = "ok" if last_code == 200 else "http_error"
    return _make_receipt("himalayas", "himalayas", base, status, last_code, total_scanned, posts, t0), posts


def collect_arbeitnow(max_pages: int = 12) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    t0 = time.perf_counter()
    now_utc = datetime.now(timezone.utc).isoformat()
    base = "https://www.arbeitnow.com/api/job-board-api"
    posts: list[dict[str, Any]] = []
    total_scanned = 0
    last_code = 0
    for page in range(1, max_pages + 1):
        url = f"{base}?page={page}"
        code, data, _ = _http_get_json(url, timeout=15.0)
        last_code = code or last_code
        if code != 200 or not isinstance(data, dict):
            break
        jobs = data.get("data") or []
        if not jobs:
            break
        total_scanned += len(jobs)
        for item in jobs:
            title = str(item.get("title") or "").strip()
            desc_raw = str(item.get("description") or "")
            tags = [str(x) for x in (item.get("tags") or []) if x]
            if not is_ai_posting(title, strip_html(desc_raw), tags):
                continue
            is_rem = bool(item.get("remote"))
            posts.append(
                _build_posting(
                    source_name="arbeitnow",
                    external_id=str(item.get("slug") or ""),
                    company_name=str(item.get("company_name") or ""),
                    title=title,
                    location=str(item.get("location") or ""),
                    description_raw=desc_raw,
                    url=str(item.get("url") or ""),
                    posted_at=str(item.get("created_at") or ""),
                    tags=tags,
                    now_utc=now_utc,
                    is_remote_hint=is_rem,
                )
            )
        time.sleep(0.15)
    status = "ok" if last_code == 200 else "http_error"
    return _make_receipt("arbeitnow", "arbeitnow", base, status, last_code, total_scanned, posts, t0), posts


def collect_hn_who_is_hiring(max_threads: int = 2) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Fetch recent 'Ask HN: Who is hiring?' threads via public Algolia API and parse AI roles."""
    t0 = time.perf_counter()
    now_utc = datetime.now(timezone.utc).isoformat()
    search_url = (
        "https://hn.algolia.com/api/v1/search_by_date"
        "?query=%22Ask+HN%3A+Who+is+hiring%22&tags=story,author_whoishiring&hitsPerPage=4"
    )
    code, sdata, err = _http_get_json(search_url, timeout=15.0)
    if code != 200 or not isinstance(sdata, dict):
        return _make_receipt("hn_who_is_hiring", "hn_who_is_hiring", search_url, "http_error", code, 0, [], t0, err), []

    stories = [h for h in (sdata.get("hits") or []) if "who is hiring" in str(h.get("title") or "").lower()][:max_threads]
    posts: list[dict[str, Any]] = []
    total_scanned = 0
    for st in stories:
        sid = str(st.get("objectID") or "")
        if not sid:
            continue
        c_url = f"https://hn.algolia.com/api/v1/search?tags=comment,story_{sid}&hitsPerPage=500"
        cc, cdata, _ = _http_get_json(c_url, timeout=15.0)
        if cc != 200 or not isinstance(cdata, dict):
            continue
        hits = cdata.get("hits") or []
        total_scanned += len(hits)
        for h in hits:
            # Keep only top-level hiring posts (parent_id == story_id)
            if str(h.get("parent_id") or "") != sid:
                continue
            raw_html = str(h.get("comment_text") or "")
            if not raw_html:
                continue
            # First line/paragraph is typically "Company | Role | Location | Salary"
            first_para = strip_html(raw_html.split("<p>")[0])
            full_text = strip_html(raw_html)
            parts = [p.strip() for p in first_para.split("|") if p.strip()]
            company = parts[0][:80] if parts else "HN Employer"
            role_line = parts[1][:120] if len(parts) >= 2 else first_para[:120]
            loc_line = " | ".join(parts[2:4])[:120] if len(parts) >= 3 else ""
            if not is_ai_posting(role_line, full_text):
                continue
            # Clean company name if it has URLs in parens
            company_clean = re.sub(r"\(https?://[^)]+\)", "", company).strip(" -|") or company
            cid = str(h.get("objectID") or "")
            posts.append(
                _build_posting(
                    source_name="hn_who_is_hiring",
                    external_id=cid,
                    company_name=company_clean,
                    title=role_line,
                    location=loc_line or "Unspecified",
                    description_raw=full_text,
                    url=f"https://news.ycombinator.com/item?id={cid}",
                    posted_at=str(h.get("created_at") or ""),
                    tags=["hacker-news", str(st.get("title") or "")[:40]],
                    now_utc=now_utc,
                )
            )
    return _make_receipt("hn_who_is_hiring", "hn_who_is_hiring", search_url, "ok", code, total_scanned, posts, t0), posts


def probe_themuse_honest() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Check The Muse public endpoint honestly; log 403/blocked without bypassing."""
    t0 = time.perf_counter()
    url = "https://www.themuse.com/api/public/jobs?category=Data%20Science&page=1"
    code, _, err = _http_get_json(url, timeout=8.0)
    status = "ok" if code == 200 else ("blocked_antibot" if code in (403, 429) else "http_error")
    return _make_receipt("themuse", "themuse", url, status, code, 0, [], t0, err), []


def run_all_collectors() -> list[tuple[dict[str, Any], list[dict[str, Any]]]]:
    return [
        collect_remotive(),
        collect_remoteok(),
        collect_workingnomads(),
        collect_jobicy(),
        collect_himalayas(max_pages=12),
        collect_arbeitnow(max_pages=12),
        collect_hn_who_is_hiring(max_threads=2),
        probe_themuse_honest(),
    ]
