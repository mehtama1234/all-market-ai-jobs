"""Build zero-CDN Signal Desk All-873 Employer Directory & Remote AI Board.

Aggregates all live postings in data/all_market_ai_jobs.sqlite by normalized
company key (company_norm) into structured employer profiles and emits a
self-contained, zero-CDN docs/employers.html page.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.comp import FAMILY_CANONICAL, normalize_job_family

DEFAULT_DB = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
DEFAULT_ANALYTICS = REPO_ROOT / "data" / "all_market_analytics.json"
DEFAULT_OUT = REPO_ROOT / "docs" / "employers.html"

TRACK_IDS: tuple[str, ...] = tuple(f"JF{i:02d}" for i in range(1, 13))
MAX_SAMPLE_ROLES = 6


def linear_median(values: list[int]) -> int | None:
    """Compute exact linear-interpolated median of a non-empty list of ints."""
    if not values:
        return None
    ordered = sorted(int(v) for v in values)
    n = len(ordered)
    pos = (n - 1) * 0.5
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return ordered[lo]
    return int(round(ordered[lo] + (pos - lo) * (ordered[hi] - ordered[lo])))


def _pick_canonical_name(names: Counter[str]) -> str:
    """Pick the best display name for a normalized employer group."""
    if not names:
        return "Unknown Employer"

    def _sort_key(item: tuple[str, int]) -> tuple[int, int, int, str]:
        name, count = item
        has_upper = 1 if any(ch.isupper() for ch in name) else 0
        starts_upper = 1 if (name and name[0].isupper()) else 0
        return (-count, -starts_upper, -has_upper, name.lower())

    return sorted(names.items(), key=_sort_key)[0][0]


def _format_salary_label(
    sal_min: int | None,
    sal_max: int | None,
    currency: str,
) -> tuple[str, int | None]:
    """Return a concise salary label and valid USD midpoint (or None)."""
    cur = currency.strip().upper()
    if sal_min is None and sal_max is None:
        return ("Not disclosed", None)

    lo = int(sal_min if sal_min is not None else sal_max)
    hi = int(sal_max if sal_max is not None else sal_min)
    if lo > hi:
        lo, hi = hi, lo

    def _short_amt(val: int) -> str:
        if val >= 1000:
            if val % 1000 == 0:
                return f"{val // 1000:,}k"
            return f"{val / 1000:.1f}k"
        return f"{val:,}"

    prefix = "$" if cur in ("USD", "CAD") else ("€" if cur == "EUR" else "")
    suffix = f" {cur}" if cur else ""
    if lo == hi:
        label = f"{prefix}{_short_amt(lo)}{suffix}".strip()
    else:
        label = f"{prefix}{_short_amt(lo)}–{prefix}{_short_amt(hi)}{suffix}".strip()

    if cur == "USD" and 25_000 <= lo <= hi <= 950_000:
        return (label, (lo + hi) // 2)
    return (label, None)


def _format_usd(val: int | None) -> str:
    if val is None:
        return "—"
    return f"${val:,}"


def _safe_json_for_html(payload: Any) -> str:
    """Serialize JSON safely for embedding inside a <script type='application/json'> tag."""
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def load_employer_directory(db_path: Path) -> dict[str, Any]:
    """Aggregate all SQLite postings into normalized employer profiles and summary KPIs."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT
                company_name,
                company_norm,
                title,
                location,
                region,
                work_mode,
                vertical,
                job_family,
                salary_min,
                salary_max,
                salary_currency,
                source_name,
                url,
                LENGTH(TRIM(COALESCE(description_text, ''))) AS desc_len
            FROM job_postings
            """
        ).fetchall()
    finally:
        conn.close()

    groups: dict[str, list[sqlite3.Row]] = defaultdict(list)
    total_postings = len(rows)
    jds_with_text = 0
    total_remote_postings = 0
    all_usd_mids: list[int] = []

    for row in rows:
        if int(row["desc_len"] or 0) > 0:
            jds_with_text += 1
        norm_key = str(row["company_norm"] or "").strip().lower()
        if not norm_key:
            norm_key = str(row["company_name"] or "unknown").strip().lower()
        groups[norm_key].append(row)

    employers: list[dict[str, Any]] = []
    track_emp_counts: Counter[str] = Counter()
    vertical_emp_counts: Counter[str] = Counter()
    region_emp_counts: Counter[str] = Counter()

    for _norm_key, emp_rows in groups.items():
        name_counts: Counter[str] = Counter()
        track_counts: Counter[str] = Counter()
        vertical_counts: Counter[str] = Counter()
        region_counts: Counter[str] = Counter()
        source_counts: Counter[str] = Counter()
        usd_mids: list[int] = []
        remote_roles = 0
        role_candidates: list[tuple[tuple[int, int, int, str], dict[str, str]]] = []

        for r in emp_rows:
            cname = str(r["company_name"] or "").strip()
            if cname:
                name_counts[cname] += 1

            work_mode = str(r["work_mode"] or "Unspecified").strip() or "Unspecified"
            if work_mode == "Remote":
                remote_roles += 1
                total_remote_postings += 1

            fid, _ = normalize_job_family(str(r["job_family"] or ""))
            if fid in FAMILY_CANONICAL:
                track_counts[fid] += 1

            vert = str(r["vertical"] or "").strip()
            if vert:
                vertical_counts[vert] += 1

            reg = str(r["region"] or "").strip()
            if reg:
                region_counts[reg] += 1

            src = str(r["source_name"] or "").strip()
            if src:
                source_counts[src] += 1

            sal_label, usd_mid = _format_salary_label(
                r["salary_min"],
                r["salary_max"],
                str(r["salary_currency"] or ""),
            )
            if usd_mid is not None:
                usd_mids.append(usd_mid)
                all_usd_mids.append(usd_mid)

            title = str(r["title"] or "AI Role").strip() or "AI Role"
            url = str(r["url"] or "").strip()
            role_obj = {
                "title": title,
                "url": url,
                "salary": sal_label,
                "work_mode": work_mode,
                "track": fid if fid in FAMILY_CANONICAL else "",
            }
            priority = (
                0 if usd_mid is not None else 1,
                0 if work_mode == "Remote" else 1,
                -(usd_mid or 0),
                title.lower(),
            )
            role_candidates.append((priority, role_obj))

        canonical_name = _pick_canonical_name(name_counts)
        top_tracks = [t for t, _ in sorted(track_counts.items(), key=lambda kv: (-kv[1], kv[0]))]
        top_verticals = [v for v, _ in sorted(vertical_counts.items(), key=lambda kv: (-kv[1], kv[0]))]
        regions = [rg for rg, _ in sorted(region_counts.items(), key=lambda kv: (-kv[1], kv[0]))]
        sources = [s for s, _ in sorted(source_counts.items(), key=lambda kv: (-kv[1], kv[0]))]

        for t in top_tracks:
            track_emp_counts[t] += 1
        for v in top_verticals:
            vertical_emp_counts[v] += 1
        for rg in regions:
            region_emp_counts[rg] += 1

        role_candidates.sort(key=lambda item: item[0])
        sample_roles = [item[1] for item in role_candidates[:MAX_SAMPLE_ROLES]]

        employers.append(
            {
                "company_name": canonical_name,
                "open_roles": len(emp_rows),
                "remote_roles": remote_roles,
                "disclosed_usd_count": len(usd_mids),
                "median_usd": linear_median(usd_mids),
                "top_tracks": top_tracks,
                "top_verticals": top_verticals,
                "regions": regions,
                "sources": sources,
                "sample_roles": sample_roles,
            }
        )

    employers.sort(
        key=lambda e: (
            -int(e["open_roles"]),
            -(int(e["median_usd"]) if e["median_usd"] is not None else -1),
            -int(e["remote_roles"]),
            str(e["company_name"]).lower(),
        )
    )

    remote_employers = sum(1 for e in employers if e["remote_roles"] > 0)
    usd_employers = sum(1 for e in employers if e["disclosed_usd_count"] > 0)

    track_meta = [
        {
            "id": fid,
            "label": FAMILY_CANONICAL[fid],
            "short_label": FAMILY_CANONICAL[fid].split(" · ", 1)[1],
            "employer_count": int(track_emp_counts.get(fid, 0)),
        }
        for fid in TRACK_IDS
    ]
    verticals_meta = [
        {"name": v, "employer_count": cnt}
        for v, cnt in sorted(vertical_emp_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    regions_meta = [
        {"name": rg, "employer_count": cnt}
        for rg, cnt in sorted(region_emp_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    return {
        "total_employers": len(employers),
        "total_postings": total_postings,
        "jds_with_text": jds_with_text,
        "remote_employers": remote_employers,
        "remote_postings": total_remote_postings,
        "usd_employers": usd_employers,
        "usd_postings": len(all_usd_mids),
        "overall_median_usd": linear_median(all_usd_mids),
        "tracks": track_meta,
        "verticals": verticals_meta,
        "regions": regions_meta,
        "employers": employers,
    }


def _render_static_preview_cards(employers: list[dict[str, Any]], limit: int = 12) -> str:
    """Render initial static employer cards for instant first paint and no-JS fallback."""
    cards: list[str] = []
    for emp in employers[:limit]:
        name_esc = html.escape(str(emp["company_name"]))
        open_roles = int(emp["open_roles"])
        remote_roles = int(emp["remote_roles"])
        usd_cnt = int(emp["disclosed_usd_count"])
        med_usd = emp["median_usd"]

        badges = [f'<span class="pill">{open_roles} open {"role" if open_roles == 1 else "roles"}</span>']
        if remote_roles > 0:
            badges.append(f'<span class="pill pill-rust">Remote ({remote_roles})</span>')
        if usd_cnt > 0 and med_usd is not None:
            badges.append(f'<span class="pill">USD Median {_format_usd(int(med_usd))} (n={usd_cnt})</span>')

        track_pills = "".join(
            f'<span class="tag mono">{html.escape(t)}</span>' for t in emp["top_tracks"][:4]
        )
        vert_text = html.escape(", ".join(emp["top_verticals"][:2]) or "General / Unspecified")
        reg_text = html.escape(", ".join(emp["regions"][:2]) or "Other / Regional")
        cards.append(
            f'<article class="emp-card">'
            f'<div class="emp-head">'
            f'<div><h3 class="emp-name">{name_esc}</h3>'
            f'<div class="emp-sub">{vert_text} &middot; {reg_text}</div></div>'
            f'<div class="emp-badges">{"".join(badges)}</div>'
            f"</div>"
            f'<div class="emp-meta">{track_pills}</div>'
            f"</article>"
        )
    return "\n".join(cards)


def render_employers_html(data: dict[str, Any], analytics: dict[str, Any]) -> str:
    """Render self-contained, zero-CDN Signal Desk All-873 Employer Directory HTML."""
    generated_at = str(analytics.get("generated_at_utc") or "").strip()
    snapshot_date = generated_at[:10] if len(generated_at) >= 10 else "current snapshot"

    total_emp = int(data["total_employers"])
    total_postings = int(data["total_postings"])
    jds_with_text = int(data["jds_with_text"])
    remote_emp = int(data["remote_employers"])
    remote_postings = int(data["remote_postings"])
    usd_emp = int(data["usd_employers"])
    usd_postings = int(data["usd_postings"])
    overall_median = data["overall_median_usd"]

    payload = {
        "schema": "all_market_ai_jobs.employer_directory.v1",
        "snapshot_date": snapshot_date,
        "summary": {
            "total_employers": total_emp,
            "total_postings": total_postings,
            "jds_with_text": jds_with_text,
            "remote_employers": remote_emp,
            "remote_postings": remote_postings,
            "usd_employers": usd_emp,
            "usd_postings": usd_postings,
            "overall_median_usd": overall_median,
        },
        "tracks": data["tracks"],
        "employers": data["employers"],
    }
    embedded_json = _safe_json_for_html(payload)

    track_options = "\n".join(
        f'<option value="{html.escape(t["id"])}">{html.escape(t["label"])} ({t["employer_count"]} employers)</option>'
        for t in data["tracks"]
    )
    vertical_options = "\n".join(
        f'<option value="{html.escape(v["name"])}">{html.escape(v["name"])} ({v["employer_count"]})</option>'
        for v in data["verticals"]
    )
    region_options = "\n".join(
        f'<option value="{html.escape(r["name"])}">{html.escape(r["name"])} ({r["employer_count"]})</option>'
        for r in data["regions"]
    )
    static_preview = _render_static_preview_cards(data["employers"], limit=12)

    remote_pct = round(100.0 * remote_emp / total_emp, 1) if total_emp else 0.0

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Signal Desk &middot; All-{total_emp} Employer Directory &amp; Remote AI Board</title>
<meta name="description" content="Zero-CDN Signal Desk searchable directory of all {total_emp:,} AI employers across {total_postings:,} live postings, {jds_with_text:,} full JDs, and {usd_postings:,} disclosed USD salary bands.">
<style>
:root {{
  --paper: #f3ede2;
  --card: #faf6ee;
  --card-alt: #ede4d5;
  --ink: #1f1b18;
  --ink-muted: #574e46;
  --ink-faint: #786d63;
  --stone: #a89a88;
  --stone-soft: #d9cfc0;
  --rule: #d8cebe;
  --rule-strong: #b9ab96;
  --rust: #9a4a22;
  --rust-dark: #783717;
  --rust-soft: #f2e1d5;
  --rust-border: #d4a48a;
  --shadow: 0 1px 2px rgba(31, 27, 24, 0.06), 0 8px 22px rgba(31, 27, 24, 0.05);
  --radius: 8px;
  --font-serif: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "Times New Roman", serif;
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace;
}}

*, *::before, *::after {{ box-sizing: border-box; }}

html {{ scroll-behavior: smooth; }}

body {{
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 15px;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}}

a {{
  color: var(--rust);
  text-decoration: none;
}}

a:hover {{
  text-decoration: underline;
}}

.wrap {{
  max-width: 1240px;
  margin: 0 auto;
  padding: 0 22px;
}}

/* Topbar */
.topbar {{
  position: sticky;
  top: 0;
  z-index: 40;
  background: rgba(243, 237, 226, 0.96);
  backdrop-filter: blur(6px);
  border-bottom: 1px solid var(--rule);
}}

.topbar-inner {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 12px 0;
  flex-wrap: wrap;
}}

.brand {{
  display: flex;
  align-items: center;
  gap: 10px;
}}

.brand-mark {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 6px;
  background: var(--ink);
  color: var(--paper);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
}}

.brand-name {{
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 700;
  color: var(--ink);
}}

.brand-sub {{
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
  text-transform: uppercase;
  letter-spacing: 0.06em;
  border-left: 1px solid var(--rule-strong);
  padding-left: 10px;
}}

.top-nav {{
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}}

.nav-link {{
  font-size: 12.5px;
  font-weight: 500;
  color: var(--ink-muted);
  padding: 5px 9px;
  border-radius: 6px;
  border: 1px solid transparent;
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}}

.nav-link:hover {{
  color: var(--ink);
  background: var(--card);
  border-color: var(--rule);
  text-decoration: none;
}}

.nav-link.active {{
  color: var(--rust-dark);
  background: var(--rust-soft);
  border-color: var(--rust-border);
  font-weight: 600;
}}

/* Masthead */
.masthead {{
  padding: 30px 0 22px;
  border-bottom: 1px solid var(--rule);
}}

.eyebrow {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--rust);
  font-weight: 600;
  margin-bottom: 10px;
}}

h1 {{
  margin: 0 0 10px;
  font-family: var(--font-serif);
  font-size: clamp(27px, 3.6vw, 40px);
  line-height: 1.15;
  letter-spacing: -0.015em;
  color: var(--ink);
}}

.lede {{
  margin: 0 0 22px;
  max-width: 860px;
  font-size: 15.5px;
  color: var(--ink-muted);
}}

/* KPI Strip */
.kpi-strip {{
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}}

.kpi-card {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 14px 16px;
  box-shadow: var(--shadow);
}}

.kpi-label {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-faint);
  margin-bottom: 6px;
}}

.kpi-value {{
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 700;
  line-height: 1.1;
  color: var(--ink);
}}

.kpi-value.accent {{
  color: var(--rust);
}}

.kpi-sub {{
  margin-top: 6px;
  font-size: 12px;
  color: var(--ink-muted);
}}

/* Filter Panel */
.filter-panel {{
  margin-top: 22px;
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 18px;
  box-shadow: var(--shadow);
  display: flex;
  flex-direction: column;
  gap: 14px;
}}

.filter-row-top {{
  display: grid;
  grid-template-columns: minmax(240px, 2fr) repeat(4, minmax(150px, 1fr));
  gap: 12px;
  align-items: end;
}}

.field {{
  display: flex;
  flex-direction: column;
  gap: 5px;
}}

.field label {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-muted);
  font-weight: 600;
}}

.field input[type="search"],
.field select {{
  width: 100%;
  padding: 8px 10px;
  border: 1px solid var(--rule-strong);
  border-radius: 6px;
  background: #fffdf9;
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 13.5px;
}}

.field input[type="search"]:focus,
.field select:focus {{
  outline: 2px solid var(--rust-border);
  border-color: var(--rust);
}}

.filter-row-bottom {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-top: 10px;
  border-top: 1px solid var(--rule);
}}

.toggles-group {{
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}}

.toggle-chip {{
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  border-radius: 999px;
  background: var(--paper);
  border: 1px solid var(--rule-strong);
  font-size: 13px;
  font-weight: 500;
  color: var(--ink);
  cursor: pointer;
  user-select: none;
  transition: background 0.15s ease, border-color 0.15s ease;
}}

.toggle-chip:has(input:checked) {{
  background: var(--rust-soft);
  border-color: var(--rust);
  color: var(--rust-dark);
  font-weight: 600;
}}

.toggle-chip input {{
  margin: 0;
  accent-color: var(--rust);
}}

.actions-group {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}}

.btn {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 7px 13px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}}

.btn:hover {{
  background: var(--card-alt);
  border-color: var(--ink-faint);
}}

.btn:disabled {{
  opacity: 0.45;
  cursor: not-allowed;
}}

.btn-primary {{
  background: var(--rust);
  border-color: var(--rust-dark);
  color: #fffdf9;
}}

.btn-primary:hover {{
  background: var(--rust-dark);
  border-color: var(--rust-dark);
  color: #fffdf9;
}}

.btn-sm {{
  padding: 5px 10px;
  font-size: 12px;
}}

.btn-copied {{
  background: var(--ink);
  border-color: var(--ink);
  color: var(--paper);
}}

/* Toolbar & Pagination */
.results-bar {{
  margin: 18px 0 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}}

.results-count {{
  font-family: var(--font-mono);
  font-size: 12.5px;
  color: var(--ink-muted);
}}

.pager {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}}

.pager-info {{
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-muted);
  padding: 0 4px;
}}

.pager-size {{
  padding: 5px 8px;
  border: 1px solid var(--rule-strong);
  border-radius: 6px;
  background: var(--card);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 12px;
}}

/* Employer Cards */
.directory-list {{
  display: flex;
  flex-direction: column;
  gap: 12px;
}}

.emp-card {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 16px 18px;
  box-shadow: var(--shadow);
}}

.emp-head {{
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
}}

.emp-name {{
  margin: 0;
  font-family: var(--font-serif);
  font-size: 20px;
  line-height: 1.2;
  color: var(--ink);
}}

.emp-sub {{
  margin-top: 4px;
  font-size: 13px;
  color: var(--ink-muted);
}}

.emp-badges {{
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}}

.pill {{
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 11px;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--paper);
  border: 1px solid var(--rule-strong);
  color: var(--ink);
}}

.pill-rust {{
  background: var(--rust-soft);
  border-color: var(--rust-border);
  color: var(--rust-dark);
  font-weight: 600;
}}

.pill-ink {{
  background: var(--ink);
  border-color: var(--ink);
  color: var(--paper);
  font-weight: 600;
}}

.pill-muted {{
  color: var(--ink-faint);
  border-color: var(--rule);
}}

.emp-meta {{
  margin-top: 10px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}}

.tag-row {{
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}}

.tag {{
  display: inline-block;
  font-size: 11.5px;
  padding: 2px 7px;
  border-radius: 4px;
  background: var(--card-alt);
  border: 1px solid var(--rule);
  color: var(--ink-muted);
}}

.mono {{
  font-family: var(--font-mono);
}}

.emp-actions {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}}

/* Expandable Role Drawer */
.role-drawer {{
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px dashed var(--rule-strong);
}}

.role-drawer-note {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-faint);
  margin-bottom: 8px;
}}

.role-list {{
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 7px;
}}

.role-item {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 10px;
  border-radius: 6px;
  background: var(--paper);
  border: 1px solid var(--rule);
  flex-wrap: wrap;
}}

.role-title {{
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink);
}}

.role-title a {{
  color: var(--rust-dark);
}}

.role-right {{
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}}

.empty-state {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 32px 20px;
  text-align: center;
  color: var(--ink-muted);
}}

.toast-live {{
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--rust-dark);
  min-height: 18px;
}}

/* Boundary Footer */
.boundary {{
  margin: 34px 0 40px;
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-left: 4px solid var(--rust);
  border-radius: var(--radius);
  padding: 20px 22px;
  box-shadow: var(--shadow);
}}

.boundary h2 {{
  margin: 0 0 10px;
  font-family: var(--font-serif);
  font-size: 20px;
  color: var(--ink);
}}

.boundary ul {{
  margin: 0;
  padding-left: 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 13.5px;
  color: var(--ink-muted);
}}

.footer-meta {{
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px solid var(--rule);
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-faint);
  display: flex;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}}

@media (max-width: 1060px) {{
  .filter-row-top {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  .kpi-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}

@media (max-width: 600px) {{
  .filter-row-top {{ grid-template-columns: 1fr; }}
  .kpi-strip {{ grid-template-columns: 1fr; }}
}}
</style>
</head>
<body>

<header class="topbar">
  <div class="wrap topbar-inner">
    <div class="brand">
      <span class="brand-mark">SD</span>
      <span class="brand-name">Signal Desk</span>
      <span class="brand-sub">Employer Directory &amp; Remote AI Board</span>
    </div>
    <nav class="top-nav" aria-label="Primary Navigation">
      <a class="nav-link" href="index.html">3-Way Web Atlas</a>
      <a class="nav-link" href="digest.html">Market Pulse Digest</a>
      <a class="nav-link" href="interviews.html">12-Track Interviews</a>
      <a class="nav-link" href="comp-benchmark.html">Comp Benchmark</a>
      <a class="nav-link" href="skills.html">Skills Matrix</a>
      <a class="nav-link" href="matcher.html">Profile Matcher</a>
      <a class="nav-link" href="trends.html">Market Trends</a>
      <a class="nav-link" href="open-data.html">Open Data</a>
      <a class="nav-link" href="cross-census.html">Cross-Census</a>
      <a class="nav-link" href="negotiation.html">Negotiation Planner</a>
      <a class="nav-link active" href="employers.html" aria-current="page">Employer Directory</a>
    </nav>
  </div>
</header>

<main class="wrap">
  <section class="masthead">
    <div class="eyebrow">Signal Desk Interactive Directory &middot; Snapshot {html.escape(snapshot_date)} &middot; Zero External CDNs</div>
    <h1>All-{total_emp:,} Employer Directory &amp; Remote AI Board</h1>
    <p class="lede">
      Every normalized employer hiring in the open-market AI census &mdash; <strong>{total_emp:,} unique employers</strong>
      aggregated across <strong>{total_postings:,} live postings</strong>, <strong>{jds_with_text:,} full job descriptions</strong>,
      and <strong>{usd_postings:,} disclosed USD salary bands</strong>. Filter by remote availability, USD pay disclosure,
      career track (JF01&ndash;JF12), industry vertical, or region, inspect open roles inline, copy a tailored outreach pitch,
      or export your filtered slice to CSV.
    </p>

    <div class="kpi-strip" aria-label="Live Filtered Directory KPIs">
      <div class="kpi-card">
        <div class="kpi-label">Matching Employers</div>
        <div class="kpi-value" id="kpiEmployers">{total_emp:,}</div>
        <div class="kpi-sub" id="kpiEmployersSub">100.0% of {total_emp:,} census employers</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Open Live Roles</div>
        <div class="kpi-value" id="kpiRoles">{total_postings:,}</div>
        <div class="kpi-sub" id="kpiRolesSub">{remote_postings:,} explicitly tagged Remote</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Remote-Friendly Employers</div>
        <div class="kpi-value accent" id="kpiRemote">{remote_emp:,}</div>
        <div class="kpi-sub" id="kpiRemoteSub">{remote_pct:.1f}% of matching employers</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Median Disclosed USD</div>
        <div class="kpi-value accent" id="kpiMedianUsd">{_format_usd(overall_median)}</div>
        <div class="kpi-sub" id="kpiMedianUsdSub">{usd_emp:,} employers &middot; {usd_postings:,} USD bands</div>
      </div>
    </div>
  </section>

  <section class="filter-panel" aria-label="Directory Filters">
    <div class="filter-row-top">
      <div class="field">
        <label for="searchInput">Employer or Role Search</label>
        <input id="searchInput" type="search" placeholder="Search company, role title, vertical, or source...">
      </div>
      <div class="field">
        <label for="trackFilter">Career Track (JF01&ndash;JF12)</label>
        <select id="trackFilter">
          <option value="ALL">All Tracks (JF01&ndash;JF12)</option>
          {track_options}
        </select>
      </div>
      <div class="field">
        <label for="verticalFilter">Industry Vertical</label>
        <select id="verticalFilter">
          <option value="ALL">All Verticals</option>
          {vertical_options}
        </select>
      </div>
      <div class="field">
        <label for="regionFilter">Region</label>
        <select id="regionFilter">
          <option value="ALL">All Regions</option>
          {region_options}
        </select>
      </div>
      <div class="field">
        <label for="sortSelect">Sort Employers</label>
        <select id="sortSelect">
          <option value="roles_desc">Open Roles (High &rarr; Low)</option>
          <option value="usd_desc">Median USD (High &rarr; Low)</option>
          <option value="remote_desc">Remote Roles (High &rarr; Low)</option>
          <option value="name_asc">Name (A &rarr; Z)</option>
        </select>
      </div>
    </div>

    <div class="filter-row-bottom">
      <div class="toggles-group">
        <label class="toggle-chip">
          <input type="checkbox" id="remoteOnlyToggle">
          <span>Remote-Friendly Only ({remote_emp:,})</span>
        </label>
        <label class="toggle-chip">
          <input type="checkbox" id="usdOnlyToggle">
          <span>Disclosed USD Pay Only ({usd_emp:,})</span>
        </label>
        <span class="toast-live" id="statusToast" aria-live="polite"></span>
      </div>
      <div class="actions-group">
        <button type="button" class="btn" id="btnReset">Reset Filters</button>
        <button type="button" class="btn btn-primary" id="btnExportCsv">Export Filtered Employers CSV</button>
      </div>
    </div>
  </section>

  <div class="results-bar">
    <div class="results-count" id="resultsSummary">Showing 1&ndash;25 of {total_emp:,} employers</div>
    <div class="pager">
      <label for="pageSizeSelect" class="pager-info">Per page:</label>
      <select id="pageSizeSelect" class="pager-size" aria-label="Employers per page">
        <option value="25" selected>25</option>
        <option value="50">50</option>
        <option value="100">100</option>
      </select>
      <button type="button" class="btn btn-sm" id="btnPrevTop">Prev</button>
      <span class="pager-info" id="pageIndicatorTop">Page 1</span>
      <button type="button" class="btn btn-sm" id="btnNextTop">Next</button>
    </div>
  </div>

  <section class="directory-list" id="directoryList" aria-label="Employer Directory">
    {static_preview}
  </section>

  <div class="results-bar">
    <div class="results-count" id="resultsSummaryBottom">Showing 1&ndash;25 of {total_emp:,} employers</div>
    <div class="pager">
      <button type="button" class="btn btn-sm" id="btnPrevBottom">Prev</button>
      <span class="pager-info" id="pageIndicatorBottom">Page 1</span>
      <button type="button" class="btn btn-sm" id="btnNextBottom">Next</button>
    </div>
  </div>

  <footer class="boundary" id="boundaries">
    <h2>What This Does Not Show</h2>
    <ul>
      <li><strong>Snapshot postings, not total company headcount:</strong> Counts reflect {total_postings:,} deduplicated live postings across {total_emp:,} normalized employers in the current SQLite census, not total engineering headcount, stealth requisitions, or unindexed ATS boards.</li>
      <li><strong>Sample open-role drawer cap:</strong> Each expandable employer drawer displays up to {MAX_SAMPLE_ROLES} prioritized open postings (disclosed-USD and remote roles surfaced first). Employers with more than {MAX_SAMPLE_ROLES} open roles have full records available in <code>data/all_market_ai_jobs.sqlite</code> and <a href="open-data.html">Open Data</a> exports.</li>
      <li><strong>USD pay disclosure skew:</strong> Exactly {usd_postings:,} postings across {usd_emp:,} employers disclose annual USD base bands. Employers without USD disclosures display <code>&mdash;</code> rather than imputed estimates; non-USD currencies (CAD, EUR, PLN) are shown on individual roles when present but excluded from USD medians.</li>
      <li><strong>Remote-friendly classification boundary:</strong> An employer is flagged Remote-Friendly only when at least one live posting is explicitly tagged <code>Remote</code>. Postings marked <code>Hybrid</code>, <code>Onsite</code>, or <code>Unspecified</code> are not counted as remote.</li>
    </ul>
    <div class="footer-meta">
      <span>Signal Desk &middot; All-Market AI Jobs Census ({total_emp:,} employers &middot; {total_postings:,} postings &middot; {jds_with_text:,} full JDs &middot; {usd_postings:,} USD bands)</span>
      <span>Snapshot: {html.escape(snapshot_date)} &middot; Zero External CDNs</span>
    </div>
  </footer>
</main>

<script id="employerDirectoryData" type="application/json">{embedded_json}</script>
<script>
(function () {{
  "use strict";

  const rawEl = document.getElementById("employerDirectoryData");
  const DATA = JSON.parse(rawEl ? rawEl.textContent : "{{}}");
  const EMPLOYERS = Array.isArray(DATA.employers) ? DATA.employers : [];
  const TRACKS = Array.isArray(DATA.tracks) ? DATA.tracks : [];
  const TOTAL_EMPLOYERS = EMPLOYERS.length;

  const TRACK_LABEL_BY_ID = {{}};
  for (let i = 0; i < TRACKS.length; i += 1) {{
    TRACK_LABEL_BY_ID[TRACKS[i].id] = TRACKS[i].short_label || TRACKS[i].label || TRACKS[i].id;
  }}

  // Precompute lowercase search haystack for fast client-side filtering across 873 employers
  for (let i = 0; i < EMPLOYERS.length; i += 1) {{
    const e = EMPLOYERS[i];
    const parts = [
      e.company_name || "",
      (e.top_tracks || []).join(" "),
      (e.top_verticals || []).join(" "),
      (e.regions || []).join(" "),
      (e.sources || []).join(" ")
    ];
    const roles = e.sample_roles || [];
    for (let j = 0; j < roles.length; j += 1) {{
      parts.push(roles[j].title || "");
      parts.push(roles[j].work_mode || "");
    }}
    e._haystack = parts.join(" ").toLowerCase();
    e._id = i;
  }}

  const state = {{
    query: "",
    remoteOnly: false,
    usdOnly: false,
    track: "ALL",
    vertical: "ALL",
    region: "ALL",
    sort: "roles_desc",
    page: 1,
    pageSize: 25,
    expanded: {{}}
  }};

  const elSearch = document.getElementById("searchInput");
  const elTrack = document.getElementById("trackFilter");
  const elVertical = document.getElementById("verticalFilter");
  const elRegion = document.getElementById("regionFilter");
  const elSort = document.getElementById("sortSelect");
  const elRemoteOnly = document.getElementById("remoteOnlyToggle");
  const elUsdOnly = document.getElementById("usdOnlyToggle");
  const elBtnReset = document.getElementById("btnReset");
  const elBtnExport = document.getElementById("btnExportCsv");
  const elPageSize = document.getElementById("pageSizeSelect");
  const elList = document.getElementById("directoryList");
  const elStatusToast = document.getElementById("statusToast");

  const elKpiEmp = document.getElementById("kpiEmployers");
  const elKpiEmpSub = document.getElementById("kpiEmployersSub");
  const elKpiRoles = document.getElementById("kpiRoles");
  const elKpiRolesSub = document.getElementById("kpiRolesSub");
  const elKpiRemote = document.getElementById("kpiRemote");
  const elKpiRemoteSub = document.getElementById("kpiRemoteSub");
  const elKpiUsd = document.getElementById("kpiMedianUsd");
  const elKpiUsdSub = document.getElementById("kpiMedianUsdSub");

  const elResTop = document.getElementById("resultsSummary");
  const elResBot = document.getElementById("resultsSummaryBottom");
  const elIndTop = document.getElementById("pageIndicatorTop");
  const elIndBot = document.getElementById("pageIndicatorBottom");
  const elPrevTop = document.getElementById("btnPrevTop");
  const elNextTop = document.getElementById("btnNextTop");
  const elPrevBot = document.getElementById("btnPrevBottom");
  const elNextBot = document.getElementById("btnNextBottom");

  let lastFiltered = EMPLOYERS.slice();
  let toastTimer = null;

  function showToast(msg) {{
    if (!elStatusToast) return;
    elStatusToast.textContent = msg;
    if (toastTimer) window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () {{
      elStatusToast.textContent = "";
    }}, 2600);
  }}

  function escHtml(str) {{
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function fmtNum(n) {{
    return Number(n || 0).toLocaleString("en-US");
  }}

  function fmtUsd(val) {{
    if (val === null || val === undefined || isNaN(val)) return "—";
    return "$" + Math.round(Number(val)).toLocaleString("en-US");
  }}

  function computeMedian(nums) {{
    if (!nums.length) return null;
    const arr = nums.slice().sort(function (a, b) {{ return a - b; }});
    const mid = (arr.length - 1) * 0.5;
    const lo = Math.floor(mid);
    const hi = Math.ceil(mid);
    if (lo === hi) return arr[lo];
    return Math.round(arr[lo] + (mid - lo) * (arr[hi] - arr[lo]));
  }}

  function filterAndSort() {{
    const q = state.query.trim().toLowerCase();
    const out = [];
    for (let i = 0; i < EMPLOYERS.length; i += 1) {{
      const e = EMPLOYERS[i];
      if (state.remoteOnly && !(e.remote_roles > 0)) continue;
      if (state.usdOnly && !(e.disclosed_usd_count > 0)) continue;
      if (state.track !== "ALL" && (e.top_tracks || []).indexOf(state.track) === -1) continue;
      if (state.vertical !== "ALL" && (e.top_verticals || []).indexOf(state.vertical) === -1) continue;
      if (state.region !== "ALL" && (e.regions || []).indexOf(state.region) === -1) continue;
      if (q && e._haystack.indexOf(q) === -1) continue;
      out.push(e);
    }}

    out.sort(function (a, b) {{
      if (state.sort === "usd_desc") {{
        const am = a.median_usd !== null && a.median_usd !== undefined ? a.median_usd : -1;
        const bm = b.median_usd !== null && b.median_usd !== undefined ? b.median_usd : -1;
        if (bm !== am) return bm - am;
        if (b.open_roles !== a.open_roles) return b.open_roles - a.open_roles;
        return a.company_name.localeCompare(b.company_name);
      }}
      if (state.sort === "remote_desc") {{
        if (b.remote_roles !== a.remote_roles) return b.remote_roles - a.remote_roles;
        if (b.open_roles !== a.open_roles) return b.open_roles - a.open_roles;
        return a.company_name.localeCompare(b.company_name);
      }}
      if (state.sort === "name_asc") {{
        return a.company_name.localeCompare(b.company_name);
      }}
      // Default: roles_desc
      if (b.open_roles !== a.open_roles) return b.open_roles - a.open_roles;
      const am2 = a.median_usd !== null && a.median_usd !== undefined ? a.median_usd : -1;
      const bm2 = b.median_usd !== null && b.median_usd !== undefined ? b.median_usd : -1;
      if (bm2 !== am2) return bm2 - am2;
      if (b.remote_roles !== a.remote_roles) return b.remote_roles - a.remote_roles;
      return a.company_name.localeCompare(b.company_name);
    }});

    return out;
  }}

  function buildOutreachPitch(emp) {{
    const topTrackId = (emp.top_tracks && emp.top_tracks[0]) || "JF03";
    const topTrackName = TRACK_LABEL_BY_ID[topTrackId] || topTrackId;
    const sampleRole = (emp.sample_roles && emp.sample_roles[0]) ? emp.sample_roles[0].title : "your open AI engineering role";
    const rolePhrase = emp.open_roles === 1 ? "an open AI role" : (emp.open_roles + " open AI roles");
    const remoteClause = emp.remote_roles > 0
      ? (" including " + emp.remote_roles + " remote-friendly " + (emp.remote_roles === 1 ? "opening" : "openings"))
      : "";
    const payClause = (emp.disclosed_usd_count > 0 && emp.median_usd)
      ? (" (disclosed median base " + fmtUsd(emp.median_usd) + ")")
      : "";

    return (
      "Subject: " + sampleRole + " at " + emp.company_name + " — production AI systems background\\n\\n" +
      "Hi " + emp.company_name + " Recruiting Team,\\n\\n" +
      "I noticed " + emp.company_name + " currently has " + rolePhrase + remoteClause + payClause +
      ", with focus on " + topTrackId + " (" + topTrackName + ") — specifically " + sampleRole + ".\\n\\n" +
      "My recent work directly maps to this scope: shipping production AI systems with measurable latency, " +
      "evaluation coverage, and reliability gains. I would value a brief 15-minute conversation on how I can " +
      "contribute to the " + topTrackName + " roadmap at " + emp.company_name + ".\\n\\n" +
      "Best regards,\\n[Your Name]"
    );
  }}

  function copyText(text, onSuccess) {{
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(text).then(onSuccess, function () {{
        fallbackCopy(text, onSuccess);
      }});
    }} else {{
      fallbackCopy(text, onSuccess);
    }}
  }}

  function fallbackCopy(text, onSuccess) {{
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    try {{
      document.execCommand("copy");
      onSuccess();
    }} catch (_err) {{
      // Ignore copy failure
    }}
    document.body.removeChild(ta);
  }}

  function csvEscape(val) {{
    const s = String(val == null ? "" : val);
    if (s.indexOf(",") !== -1 || s.indexOf('"') !== -1 || s.indexOf("\\n") !== -1 || s.indexOf("\\r") !== -1) {{
      return '"' + s.replace(/"/g, '""') + '"';
    }}
    return s;
  }}

  function exportFilteredCsv() {{
    const headers = [
      "company_name",
      "open_roles",
      "remote_roles",
      "disclosed_usd_count",
      "median_usd",
      "top_tracks",
      "top_verticals",
      "regions",
      "sources",
      "sample_role_titles",
      "sample_role_urls"
    ];
    const lines = [headers.join(",")];
    for (let i = 0; i < lastFiltered.length; i += 1) {{
      const e = lastFiltered[i];
      const titles = (e.sample_roles || []).map(function (r) {{ return r.title || ""; }}).join(" | ");
      const urls = (e.sample_roles || []).map(function (r) {{ return r.url || ""; }}).join(" | ");
      const row = [
        e.company_name,
        e.open_roles,
        e.remote_roles,
        e.disclosed_usd_count,
        e.median_usd !== null && e.median_usd !== undefined ? e.median_usd : "",
        (e.top_tracks || []).join("; "),
        (e.top_verticals || []).join("; "),
        (e.regions || []).join("; "),
        (e.sources || []).join("; "),
        titles,
        urls
      ];
      lines.push(row.map(csvEscape).join(","));
    }}
    const blob = new Blob([lines.join("\\n") + "\\n"], {{ type: "text/csv;charset=utf-8;" }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "signal-desk-employers-" + lastFiltered.length + ".csv";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    showToast("Exported " + fmtNum(lastFiltered.length) + " employers to CSV.");
  }}

  function updateKpis(filtered) {{
    const empCount = filtered.length;
    let rolesSum = 0;
    let remoteRolesSum = 0;
    let remoteEmpCount = 0;
    let usdEmpCount = 0;
    let usdBandsSum = 0;
    const empMedians = [];

    for (let i = 0; i < empCount; i += 1) {{
      const e = filtered[i];
      rolesSum += e.open_roles;
      remoteRolesSum += e.remote_roles;
      if (e.remote_roles > 0) remoteEmpCount += 1;
      if (e.disclosed_usd_count > 0 && e.median_usd !== null && e.median_usd !== undefined) {{
        usdEmpCount += 1;
        usdBandsSum += e.disclosed_usd_count;
        empMedians.push(e.median_usd);
      }}
    }}

    const empShare = TOTAL_EMPLOYERS > 0 ? ((100 * empCount) / TOTAL_EMPLOYERS).toFixed(1) : "0.0";
    const remoteShare = empCount > 0 ? ((100 * remoteEmpCount) / empCount).toFixed(1) : "0.0";
    const medUsd = computeMedian(empMedians);

    elKpiEmp.textContent = fmtNum(empCount);
    elKpiEmpSub.textContent = empShare + "% of " + fmtNum(TOTAL_EMPLOYERS) + " census employers";
    elKpiRoles.textContent = fmtNum(rolesSum);
    elKpiRolesSub.textContent = fmtNum(remoteRolesSum) + " explicitly tagged Remote";
    elKpiRemote.textContent = fmtNum(remoteEmpCount);
    elKpiRemoteSub.textContent = remoteShare + "% of matching employers";
    elKpiUsd.textContent = fmtUsd(medUsd);
    elKpiUsdSub.textContent = fmtNum(usdEmpCount) + " employers · " + fmtNum(usdBandsSum) + " USD bands";
  }}

  function renderCard(emp) {{
    const isExpanded = !!state.expanded[emp._id];
    const badges = [
      '<span class="pill pill-ink">' + fmtNum(emp.open_roles) + " open " + (emp.open_roles === 1 ? "role" : "roles") + "</span>"
    ];
    if (emp.remote_roles > 0) {{
      badges.push('<span class="pill pill-rust">Remote (' + fmtNum(emp.remote_roles) + ")</span>");
    }}
    if (emp.disclosed_usd_count > 0 && emp.median_usd !== null && emp.median_usd !== undefined) {{
      badges.push('<span class="pill">USD Median ' + escHtml(fmtUsd(emp.median_usd)) + " (n=" + fmtNum(emp.disclosed_usd_count) + ")</span>");
    }} else {{
      badges.push('<span class="pill pill-muted">USD Not Disclosed</span>');
    }}

    const trackTags = (emp.top_tracks || []).slice(0, 5).map(function (t) {{
      const shortLbl = TRACK_LABEL_BY_ID[t] ? (" · " + TRACK_LABEL_BY_ID[t]) : "";
      return '<span class="tag mono" title="' + escHtml(t + shortLbl) + '">' + escHtml(t) + "</span>";
    }}).join("");

    const sourceTags = (emp.sources || []).slice(0, 3).map(function (s) {{
      return '<span class="tag mono">' + escHtml(s) + "</span>";
    }}).join("");

    const vertStr = (emp.top_verticals && emp.top_verticals.length) ? emp.top_verticals.slice(0, 2).join(", ") : "General / Unspecified";
    const regStr = (emp.regions && emp.regions.length) ? emp.regions.slice(0, 3).join(", ") : "Other / Regional";

    let drawerHtml = "";
    if (isExpanded) {{
      const roles = emp.sample_roles || [];
      const itemsHtml = roles.map(function (r) {{
        const titleHtml = r.url
          ? '<a href="' + escHtml(r.url) + '" target="_blank" rel="noopener noreferrer">' + escHtml(r.title) + "</a>"
          : escHtml(r.title);
        const modeClass = r.work_mode === "Remote" ? "pill pill-rust" : "pill";
        const salClass = r.salary && r.salary !== "Not disclosed" ? "pill" : "pill pill-muted";
        const trackChip = r.track ? '<span class="tag mono">' + escHtml(r.track) + "</span>" : "";
        return (
          '<li class="role-item">' +
            '<span class="role-title">' + titleHtml + "</span>" +
            '<span class="role-right">' +
              trackChip +
              '<span class="' + modeClass + '">' + escHtml(r.work_mode || "Unspecified") + "</span>" +
              '<span class="' + salClass + '">' + escHtml(r.salary || "Not disclosed") + "</span>" +
            "</span>" +
          "</li>"
        );
      }}).join("");

      const capNote = emp.open_roles > roles.length
        ? ("Showing top " + roles.length + " prioritized roles of " + fmtNum(emp.open_roles) + " open postings (USD-disclosed &amp; remote surfaced first).")
        : ("Showing all " + roles.length + " open " + (roles.length === 1 ? "posting" : "postings") + " in current SQLite snapshot.");

      drawerHtml =
        '<div class="role-drawer">' +
          '<div class="role-drawer-note">' + capNote + "</div>" +
          '<ul class="role-list">' + itemsHtml + "</ul>" +
        "</div>";
    }}

    return (
      '<article class="emp-card" data-emp-id="' + emp._id + '">' +
        '<div class="emp-head">' +
          '<div>' +
            '<h3 class="emp-name">' + escHtml(emp.company_name) + "</h3>" +
            '<div class="emp-sub">' + escHtml(vertStr) + " &middot; " + escHtml(regStr) + "</div>" +
          "</div>" +
          '<div class="emp-badges">' + badges.join("") + "</div>" +
        "</div>" +
        '<div class="emp-meta">' +
          '<div class="tag-row">' + trackTags + sourceTags + "</div>" +
          '<div class="emp-actions">' +
            '<button type="button" class="btn btn-sm js-toggle-drawer" data-emp-id="' + emp._id + '" aria-expanded="' + (isExpanded ? "true" : "false") + '">' +
              (isExpanded ? "Hide Open Roles" : ("Inspect Open Roles (" + Math.min(emp.open_roles, (emp.sample_roles || []).length) + ")")) +
            "</button>" +
            '<button type="button" class="btn btn-sm js-copy-pitch" data-emp-id="' + emp._id + '">Copy Outreach Pitch</button>' +
          "</div>" +
        "</div>" +
        drawerHtml +
      "</article>"
    );
  }}

  function render() {{
    lastFiltered = filterAndSort();
    updateKpis(lastFiltered);

    const total = lastFiltered.length;
    const totalPages = Math.max(1, Math.ceil(total / state.pageSize));
    if (state.page > totalPages) state.page = totalPages;
    if (state.page < 1) state.page = 1;

    const startIdx = (state.page - 1) * state.pageSize;
    const endIdx = Math.min(total, startIdx + state.pageSize);
    const pageItems = lastFiltered.slice(startIdx, endIdx);

    const summaryText = total === 0
      ? "No employers match the current filters."
      : ("Showing " + fmtNum(startIdx + 1) + "–" + fmtNum(endIdx) + " of " + fmtNum(total) + " matching employers");
    elResTop.textContent = summaryText;
    elResBot.textContent = summaryText;

    const pageText = "Page " + state.page + " of " + totalPages;
    elIndTop.textContent = pageText;
    elIndBot.textContent = pageText;

    const prevDisabled = state.page <= 1;
    const nextDisabled = state.page >= totalPages;
    elPrevTop.disabled = prevDisabled;
    elPrevBot.disabled = prevDisabled;
    elNextTop.disabled = nextDisabled;
    elNextBot.disabled = nextDisabled;

    if (!pageItems.length) {{
      elList.innerHTML =
        '<div class="empty-state">' +
          "<strong>No matching employers found.</strong><br>" +
          "Try clearing your search query or relaxing the Remote / USD / Track / Vertical / Region filters." +
        "</div>";
      return;
    }}

    const htmlParts = [];
    for (let i = 0; i < pageItems.length; i += 1) {{
      htmlParts.push(renderCard(pageItems[i]));
    }}
    elList.innerHTML = htmlParts.join("");
  }}

  function resetFilters() {{
    state.query = "";
    state.remoteOnly = false;
    state.usdOnly = false;
    state.track = "ALL";
    state.vertical = "ALL";
    state.region = "ALL";
    state.sort = "roles_desc";
    state.page = 1;
    elSearch.value = "";
    elRemoteOnly.checked = false;
    elUsdOnly.checked = false;
    elTrack.value = "ALL";
    elVertical.value = "ALL";
    elRegion.value = "ALL";
    elSort.value = "roles_desc";
    render();
    showToast("Filters reset.");
  }}

  elSearch.addEventListener("input", function () {{
    state.query = elSearch.value;
    state.page = 1;
    render();
  }});

  elTrack.addEventListener("change", function () {{
    state.track = elTrack.value;
    state.page = 1;
    render();
  }});

  elVertical.addEventListener("change", function () {{
    state.vertical = elVertical.value;
    state.page = 1;
    render();
  }});

  elRegion.addEventListener("change", function () {{
    state.region = elRegion.value;
    state.page = 1;
    render();
  }});

  elSort.addEventListener("change", function () {{
    state.sort = elSort.value;
    state.page = 1;
    render();
  }});

  elRemoteOnly.addEventListener("change", function () {{
    state.remoteOnly = elRemoteOnly.checked;
    state.page = 1;
    render();
  }});

  elUsdOnly.addEventListener("change", function () {{
    state.usdOnly = elUsdOnly.checked;
    state.page = 1;
    render();
  }});

  elPageSize.addEventListener("change", function () {{
    state.pageSize = parseInt(elPageSize.value, 10) || 25;
    state.page = 1;
    render();
  }});

  function goPrev() {{
    if (state.page > 1) {{
      state.page -= 1;
      render();
      window.scrollTo({{ top: 0, behavior: "smooth" }});
    }}
  }}

  function goNext() {{
    const totalPages = Math.max(1, Math.ceil(lastFiltered.length / state.pageSize));
    if (state.page < totalPages) {{
      state.page += 1;
      render();
      window.scrollTo({{ top: 0, behavior: "smooth" }});
    }}
  }}

  elPrevTop.addEventListener("click", goPrev);
  elPrevBot.addEventListener("click", goPrev);
  elNextTop.addEventListener("click", goNext);
  elNextBot.addEventListener("click", goNext);
  elBtnReset.addEventListener("click", resetFilters);
  elBtnExport.addEventListener("click", exportFilteredCsv);

  elList.addEventListener("click", function (ev) {{
    const target = ev.target;
    if (!target || !target.closest) return;

    const toggleBtn = target.closest(".js-toggle-drawer");
    if (toggleBtn) {{
      const empId = parseInt(toggleBtn.getAttribute("data-emp-id"), 10);
      if (!isNaN(empId)) {{
        state.expanded[empId] = !state.expanded[empId];
        render();
      }}
      return;
    }}

    const copyBtn = target.closest(".js-copy-pitch");
    if (copyBtn) {{
      const empId = parseInt(copyBtn.getAttribute("data-emp-id"), 10);
      const emp = EMPLOYERS[empId];
      if (!emp) return;
      const pitch = buildOutreachPitch(emp);
      copyText(pitch, function () {{
        copyBtn.textContent = "Copied Pitch!";
        copyBtn.classList.add("btn-copied");
        showToast("Copied outreach pitch for " + emp.company_name + ".");
        window.setTimeout(function () {{
          copyBtn.textContent = "Copy Outreach Pitch";
          copyBtn.classList.remove("btn-copied");
        }}, 1800);
      }});
    }}
  }});

  render();
}})();
</script>
</body>
</html>
"""


def build_employers_page(
    db_path: Path = DEFAULT_DB,
    analytics_path: Path = DEFAULT_ANALYTICS,
    out_path: Path = DEFAULT_OUT,
) -> Path:
    """Build docs/employers.html from live SQLite postings."""
    if not db_path.is_file():
        raise FileNotFoundError(f"Missing SQLite database: {db_path}")
    analytics: dict[str, Any] = {}
    if analytics_path.is_file():
        analytics = json.loads(analytics_path.read_text(encoding="utf-8"))

    data = load_employer_directory(db_path)
    html_out = render_employers_html(data, analytics)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_out, encoding="utf-8", newline="\n")
    print(
        f"[OK] Wrote {out_path} ({len(html_out):,} bytes, "
        f"{data['total_employers']} employers across {data['total_postings']} postings, "
        f"{data['remote_employers']} remote-friendly, {data['usd_postings']} USD bands)"
    )
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build zero-CDN Signal Desk All-873 Employer Directory & Remote AI Board."
    )
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to SQLite database.")
    parser.add_argument("--analytics", type=Path, default=DEFAULT_ANALYTICS, help="Path to analytics JSON.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output HTML path.")
    args = parser.parse_args()
    build_employers_page(db_path=args.db, analytics_path=args.analytics, out_path=args.out)


if __name__ == "__main__":
    main()
