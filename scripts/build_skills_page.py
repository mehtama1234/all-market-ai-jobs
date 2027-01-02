"""Build zero-CDN Signal Desk interactive Live AI Stack Co-Occurrence & Skill Pay Premium Matrix HTML page."""
from __future__ import annotations

import argparse
import html
import json
import sqlite3
import statistics
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.comp import FAMILY_CANONICAL, normalize_job_family
from all_market_ai_jobs.extractor import (
    CLOUD_AI_PATTERNS,
    COMPLIANCE_PATTERNS,
    LEGACY_ENTERPRISE_PATTERNS,
    extract_tags,
)

DEFAULT_DB = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
DEFAULT_COOC = REPO_ROOT / "data" / "stack_cooccurrence.json"
DEFAULT_ANALYTICS = REPO_ROOT / "data" / "all_market_analytics.json"
DEFAULT_OUT = REPO_ROOT / "docs" / "skills.html"

TECHNICAL_TRACK_IDS = [f"JF{i:02d}" for i in range(1, 13)]

CATEGORY_META: list[tuple[str, str, dict[str, Any]]] = [
    ("cloud_ai", "Cloud & AI", CLOUD_AI_PATTERNS),
    ("legacy", "Legacy Enterprise", LEGACY_ENTERPRISE_PATTERNS),
    ("compliance", "Compliance", COMPLIANCE_PATTERNS),
]


def _safe_json_for_html(payload: Any) -> str:
    """Serialize JSON safely for embedding inside an HTML <script type='application/json'> block."""
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _median_int(values: list[int]) -> int | None:
    if not values:
        return None
    return int(round(statistics.median(values)))


def build_skills_payload(
    db_path: Path = DEFAULT_DB,
    cooc_path: Path = DEFAULT_COOC,
    analytics_path: Path = DEFAULT_ANALYTICS,
) -> dict[str, Any]:
    """Scan all postings in SQLite using extractor patterns and combine with stack_cooccurrence.json."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT
                posting_hash, company_name, job_family, title,
                description_text, salary_min, salary_max, salary_currency
            FROM job_postings
            ORDER BY posting_hash ASC
            """
        ).fetchall()
    finally:
        conn.close()

    cooc_data = json.loads(cooc_path.read_text(encoding="utf-8"))
    analytics_data: dict[str, Any] = {}
    if analytics_path.exists():
        analytics_data = json.loads(analytics_path.read_text(encoding="utf-8"))

    skill_catalog: list[dict[str, str]] = []
    for cat_key, cat_label, patterns in CATEGORY_META:
        for skill_name in patterns:
            skill_catalog.append(
                {
                    "name": skill_name,
                    "category": cat_key,
                    "category_label": cat_label,
                }
            )

    slice_ids = ["All", *TECHNICAL_TRACK_IDS]
    slice_totals: dict[str, int] = {sid: 0 for sid in slice_ids}
    slice_full_jd: dict[str, int] = {sid: 0 for sid in slice_ids}
    slice_usd_mids: dict[str, list[int]] = {sid: [] for sid in slice_ids}
    skill_counts: dict[str, dict[str, int]] = {
        sid: {item["name"]: 0 for item in skill_catalog} for sid in slice_ids
    }
    skill_usd_mids: dict[str, dict[str, list[int]]] = {
        sid: {item["name"]: [] for item in skill_catalog} for sid in slice_ids
    }

    companies: set[str] = set()
    for row in rows:
        company = str(row["company_name"] or "").strip()
        if company:
            companies.add(company)

        fam_id, _ = normalize_job_family(str(row["job_family"] or ""))
        title = str(row["title"] or "")
        desc = str(row["description_text"] or "")
        has_full_jd = len(desc.strip()) > 0
        combined = f"{title}\n{desc}"

        matched_skills = (
            extract_tags(combined, CLOUD_AI_PATTERNS)
            + extract_tags(combined, LEGACY_ENTERPRISE_PATTERNS)
            + extract_tags(combined, COMPLIANCE_PATTERNS)
        )

        usd_mid: int | None = None
        curr = str(row["salary_currency"] or "").strip().upper()
        sal_min = row["salary_min"]
        sal_max = row["salary_max"]
        if curr == "USD" and (sal_min is not None or sal_max is not None):
            lo = int(sal_min if sal_min is not None else sal_max)
            hi = int(sal_max if sal_max is not None else sal_min)
            if lo > hi:
                lo, hi = hi, lo
            if 25_000 <= lo <= hi <= 950_000:
                usd_mid = (lo + hi) // 2

        target_slices = ["All"]
        if fam_id in slice_totals:
            target_slices.append(fam_id)

        for sid in target_slices:
            slice_totals[sid] += 1
            if has_full_jd:
                slice_full_jd[sid] += 1
            if usd_mid is not None:
                slice_usd_mids[sid].append(usd_mid)
            for sname in matched_skills:
                skill_counts[sid][sname] += 1
                if usd_mid is not None:
                    skill_usd_mids[sid][sname].append(usd_mid)

    slices_out: dict[str, Any] = {}
    for sid in slice_ids:
        base_median = _median_int(slice_usd_mids[sid])
        full_jd_n = slice_full_jd[sid]
        skills_rows: list[dict[str, Any]] = []
        for item in skill_catalog:
            sname = item["name"]
            cnt = skill_counts[sid][sname]
            pct_jd = round((cnt / full_jd_n) * 100.0, 1) if full_jd_n > 0 else 0.0
            mids = skill_usd_mids[sid][sname]
            med = _median_int(mids)
            prem = (med - base_median) if (med is not None and base_median is not None) else None
            skills_rows.append(
                {
                    "name": sname,
                    "cat": item["category"],
                    "cat_label": item["category_label"],
                    "count": cnt,
                    "pct_jd": pct_jd,
                    "usd_n": len(mids),
                    "median_usd": med,
                    "premium_usd": prem,
                }
            )
        slices_out[sid] = {
            "total_postings": slice_totals[sid],
            "full_jd_postings": full_jd_n,
            "usd_postings": len(slice_usd_mids[sid]),
            "baseline_median_usd": base_median,
            "skills": skills_rows,
        }

    tracks_meta = [
        {
            "id": fid,
            "label": FAMILY_CANONICAL[fid],
            "total": slice_totals[fid],
            "full_jd": slice_full_jd[fid],
            "usd_n": len(slice_usd_mids[fid]),
        }
        for fid in TECHNICAL_TRACK_IDS
    ]

    generated_at = str(
        cooc_data.get("generated_at_utc")
        or analytics_data.get("generated_at_utc")
        or ""
    ).strip()
    snapshot_date = generated_at[:10] if len(generated_at) >= 10 else "current snapshot"

    return {
        "schema": "all_market_ai_jobs.skills_matrix.v1",
        "snapshot_date": snapshot_date,
        "generated_at_utc": generated_at,
        "total_postings": slice_totals["All"],
        "full_jd_postings": slice_full_jd["All"],
        "usd_postings": len(slice_usd_mids["All"]),
        "unique_companies": len(companies),
        "skill_count_total": len(skill_catalog),
        "baseline_median_usd": slices_out["All"]["baseline_median_usd"],
        "tracks": tracks_meta,
        "slices": slices_out,
        "cooccurrence": {
            "total_postings": int(cooc_data.get("total_postings") or slice_totals["All"]),
            "postings_with_any_skill": int(cooc_data.get("postings_with_any_skill") or 0),
            "skills": cooc_data.get("skills") or [],
            "skill_counts": cooc_data.get("skill_counts") or {},
            "counts_matrix": cooc_data.get("counts_matrix") or [],
            "lift_matrix": cooc_data.get("lift_matrix") or [],
            "top_pairs": cooc_data.get("top_pairs") or [],
        },
    }


def render_skills_html(payload: dict[str, Any]) -> str:
    """Render the self-contained, zero-CDN Signal Desk Skills & Co-Occurrence Matrix page."""
    embedded_json = _safe_json_for_html(payload)
    total_postings = int(payload["total_postings"])
    full_jd_postings = int(payload["full_jd_postings"])
    usd_postings = int(payload["usd_postings"])
    unique_companies = int(payload["unique_companies"])
    snapshot_date = str(payload["snapshot_date"])
    baseline_median = payload["baseline_median_usd"]
    baseline_fmt = f"${baseline_median:,}" if baseline_median else "N/A"
    skill_total = int(payload["skill_count_total"])

    track_options_html = [
        f'<option value="All">All Tracks (JF01&ndash;JF12 &middot; {total_postings:,} postings)</option>'
    ]
    for tm in payload["tracks"]:
        track_options_html.append(
            f'<option value="{html.escape(tm["id"])}">{html.escape(tm["label"])} ({tm["total"]:,})</option>'
        )

    # Static noscript preview of top skills
    all_skills_sorted = sorted(
        payload["slices"]["All"]["skills"],
        key=lambda x: (-x["count"], x["name"]),
    )
    noscript_items = []
    for sk in all_skills_sorted[:12]:
        med_str = f"${sk['median_usd']:,} (n={sk['usd_n']})" if sk["median_usd"] else "n/a"
        noscript_items.append(
            f"<li><strong>{html.escape(sk['name'])}</strong> ({html.escape(sk['cat_label'])}) &mdash; "
            f"{sk['count']:,} postings ({sk['pct_jd']}% of full JDs) &middot; Median USD base: {med_str}</li>"
        )
    noscript_html = "\n".join(noscript_items)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Signal Desk &middot; Live AI Stack Co-Occurrence &amp; Skill Pay Premium Matrix</title>
<meta name="description" content="Zero-CDN Signal Desk interactive AI Stack Co-Occurrence and Skill Pay Premium Matrix backed by {total_postings:,} live AI job postings ({full_jd_postings:,} full JDs, {usd_postings:,} USD salary bands).">
<style>
:root {{
  --paper: #f3ede2;
  --card: #faf6ee;
  --card-alt: #ede4d5;
  --ink: #1f1b18;
  --ink-muted: #574e46;
  --ink-faint: #786d63;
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
  font-size: 14.5px;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}}

a {{
  color: var(--rust);
  text-decoration: none;
}}

a:hover {{
  color: var(--rust-dark);
  text-decoration: underline;
}}

code {{
  font-family: var(--font-mono);
  font-size: 0.9em;
  background: var(--card-alt);
  padding: 1px 5px;
  border-radius: 4px;
}}

.wrap {{
  max-width: 1180px;
  margin: 0 auto;
  padding: 0 20px;
}}

/* Topbar */
.topbar {{
  position: sticky;
  top: 0;
  z-index: 40;
  background: rgba(243, 237, 226, 0.95);
  backdrop-filter: blur(6px);
  border-bottom: 1px solid var(--rule);
}}

.topbar-inner {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 11px 0;
  flex-wrap: wrap;
}}

.brand {{
  display: flex;
  align-items: baseline;
  gap: 9px;
}}

.brand-mark {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: var(--ink);
  color: var(--card);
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
  letter-spacing: -0.01em;
}}

.brand-sub {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--rust);
  font-weight: 700;
}}

.top-nav {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}}

.nav-link {{
  display: inline-flex;
  align-items: center;
  padding: 6px 11px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: border-color 0.14s ease, color 0.14s ease, background 0.14s ease;
}}

.nav-link:hover {{
  border-color: var(--rust);
  color: var(--rust);
  text-decoration: none;
}}

.nav-link.primary {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

.nav-link.primary:hover {{
  background: var(--rust-dark);
  border-color: var(--rust-dark);
  color: var(--card);
}}

/* Masthead */
.masthead {{
  padding: 28px 0 20px;
  border-bottom: 2px solid var(--ink);
  margin-bottom: 22px;
}}

.eyebrow {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: var(--rust);
  font-weight: 700;
  margin-bottom: 8px;
}}

.masthead h1 {{
  margin: 0 0 10px;
  font-family: var(--font-serif);
  font-size: clamp(26px, 3.6vw, 38px);
  line-height: 1.15;
  letter-spacing: -0.02em;
  color: var(--ink);
}}

.deck {{
  margin: 0 0 16px;
  max-width: 78ch;
  font-size: 15.5px;
  color: var(--ink-muted);
}}

.meta-strip {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}}

.meta-pill {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border-radius: 999px;
  border: 1px solid var(--rule);
  background: var(--card);
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}}

.meta-pill strong {{
  color: var(--ink);
}}

/* KPI Strip */
.kpi-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 12px;
  margin-bottom: 20px;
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
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-faint);
  font-weight: 700;
  margin-bottom: 4px;
}}

.kpi-value {{
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.15;
}}

.kpi-value.accent {{
  color: var(--rust);
}}

.kpi-note {{
  margin-top: 4px;
  font-size: 12px;
  color: var(--ink-muted);
}}

/* Panels */
.panel {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 20px 22px;
  box-shadow: var(--shadow);
  margin-bottom: 20px;
}}

.panel-head {{
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  flex-wrap: wrap;
  padding-bottom: 12px;
  margin-bottom: 16px;
  border-bottom: 1px solid var(--rule);
}}

.panel-title {{
  margin: 0;
  font-family: var(--font-serif);
  font-size: 21px;
  font-weight: 700;
  color: var(--ink);
}}

.panel-sub {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-faint);
}}

/* Filter Controls */
.controls-grid {{
  display: grid;
  grid-template-columns: minmax(220px, 1.4fr) minmax(180px, 1fr) minmax(200px, 1.1fr) auto;
  gap: 12px;
  align-items: end;
}}

@media (max-width: 900px) {{
  .controls-grid {{
    grid-template-columns: 1fr 1fr;
  }}
}}

@media (max-width: 580px) {{
  .controls-grid {{
    grid-template-columns: 1fr;
  }}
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
  letter-spacing: 0.07em;
  color: var(--ink-muted);
  font-weight: 700;
}}

.field select,
.field input[type="search"] {{
  width: 100%;
  padding: 9px 11px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 13.5px;
}}

.field select:focus,
.field input[type="search"]:focus {{
  outline: 2px solid var(--rust-soft);
  border-color: var(--rust);
  background: var(--card);
}}

.cat-pills {{
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 14px;
}}

.cat-pill {{
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink-muted);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.14s ease;
}}

.cat-pill:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

.cat-pill.active {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

.reset-btn {{
  padding: 9px 14px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card-alt);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}}

.reset-btn:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

/* Skill Frequency & Pay Premium Table */
.table-scroll {{
  overflow-x: auto;
  border: 1px solid var(--rule);
  border-radius: 7px;
  background: var(--card);
}}

table.skill-table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
}}

table.skill-table thead th {{
  text-align: left;
  padding: 10px 12px;
  background: var(--card-alt);
  border-bottom: 1px solid var(--rule-strong);
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  white-space: nowrap;
}}

table.skill-table thead th.num,
table.skill-table tbody td.num {{
  text-align: right;
  font-variant-numeric: tabular-nums;
}}

table.skill-table tbody td {{
  padding: 10px 12px;
  border-bottom: 1px solid var(--rule);
  vertical-align: middle;
}}

table.skill-table tbody tr:last-child td {{
  border-bottom: none;
}}

table.skill-table tbody tr:hover {{
  background: var(--paper);
}}

.rank-num {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-faint);
  font-weight: 700;
}}

.skill-name {{
  font-weight: 700;
  color: var(--ink);
}}

.cat-badge {{
  display: inline-block;
  margin-left: 6px;
  padding: 2px 7px;
  border-radius: 4px;
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.03em;
  border: 1px solid var(--rule);
  background: var(--paper);
  color: var(--ink-muted);
  vertical-align: middle;
}}

.cat-badge.cloud_ai {{
  background: var(--rust-soft);
  border-color: var(--rust-border);
  color: var(--rust-dark);
}}

.cat-badge.legacy {{
  background: var(--card-alt);
  border-color: var(--rule-strong);
  color: var(--ink);
}}

.cat-badge.compliance {{
  background: var(--paper);
  border-color: var(--ink-faint);
  color: var(--ink);
}}

/* Pure-CSS Rust Frequency Bar */
.bar-cell {{
  min-width: 170px;
}}

.bar-track {{
  width: 100%;
  height: 10px;
  border-radius: 999px;
  background: var(--card-alt);
  border: 1px solid var(--rule);
  overflow: hidden;
}}

.bar-fill {{
  height: 100%;
  border-radius: 999px;
  background: var(--rust);
  transition: width 0.2s ease;
}}

.bar-caption {{
  margin-top: 3px;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}}

.pay-val {{
  font-family: var(--font-mono);
  font-weight: 700;
  color: var(--ink);
}}

.pay-sample {{
  display: block;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}}

.prem-pill {{
  display: inline-block;
  padding: 3px 8px;
  border-radius: 999px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  white-space: nowrap;
}}

.prem-pill.above {{
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  color: var(--rust-dark);
}}

.prem-pill.below {{
  background: var(--card-alt);
  border: 1px solid var(--rule-strong);
  color: var(--ink-muted);
}}

.prem-pill.flat {{
  background: var(--paper);
  border: 1px solid var(--rule);
  color: var(--ink-faint);
}}

.empty-state {{
  padding: 28px 16px;
  text-align: center;
  color: var(--ink-muted);
  font-family: var(--font-mono);
  font-size: 12.5px;
}}

/* Co-Occurrence Section */
.cooc-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(310px, 1fr));
  gap: 12px;
}}

.pair-card {{
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 7px;
  padding: 13px 15px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}}

.pair-head {{
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
}}

.pair-title {{
  font-weight: 700;
  font-size: 14px;
  color: var(--ink);
  line-height: 1.3;
}}

.pair-plus {{
  color: var(--rust);
  font-family: var(--font-mono);
  padding: 0 3px;
}}

.lift-badge {{
  flex-shrink: 0;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  color: var(--rust-dark);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
}}

.pair-bar-track {{
  width: 100%;
  height: 8px;
  border-radius: 999px;
  background: var(--card-alt);
  border: 1px solid var(--rule);
  overflow: hidden;
}}

.pair-bar-fill {{
  height: 100%;
  border-radius: 999px;
  background: var(--rust);
}}

.pair-meta {{
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-muted);
}}

/* Co-Occurrence Heatmap Matrix (Pure CSS, Rust Scale) */
.matrix-wrap {{
  margin-top: 18px;
  overflow-x: auto;
  border: 1px solid var(--rule);
  border-radius: 7px;
  background: var(--card);
}}

table.cooc-matrix {{
  width: 100%;
  border-collapse: collapse;
  font-family: var(--font-mono);
  font-size: 11px;
}}

table.cooc-matrix th,
table.cooc-matrix td {{
  padding: 6px 7px;
  border: 1px solid var(--rule);
  text-align: center;
  white-space: nowrap;
}}

table.cooc-matrix thead th {{
  background: var(--card-alt);
  color: var(--ink-muted);
  font-weight: 700;
}}

table.cooc-matrix tbody th {{
  text-align: left;
  background: var(--paper);
  color: var(--ink);
  font-weight: 700;
  position: sticky;
  left: 0;
  z-index: 2;
}}

table.cooc-matrix td.diag {{
  background: var(--card-alt);
  color: var(--ink);
  font-weight: 700;
}}

/* Boundary Box */
.boundary-box {{
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-left: 4px solid var(--rust);
  border-radius: var(--radius);
  padding: 18px 20px;
  margin-top: 22px;
}}

.boundary-box h2 {{
  margin: 0 0 10px;
  font-family: var(--font-serif);
  font-size: 18px;
  color: var(--ink);
}}

.boundary-list {{
  margin: 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  color: var(--ink-muted);
}}

.boundary-list strong {{
  color: var(--ink);
}}

/* Footer */
.page-footer {{
  margin: 24px 0 36px;
  padding-top: 16px;
  border-top: 1px solid var(--rule);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-faint);
}}

.footer-links {{
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}}

.footer-pill {{
  padding: 4px 10px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink);
  font-weight: 600;
}}

.footer-pill:hover {{
  border-color: var(--rust);
  color: var(--rust);
  text-decoration: none;
}}

@media print {{
  .topbar, .controls-grid, .cat-pills {{ display: none !important; }}
  body {{ background: #ffffff; }}
  .panel, .kpi-card {{ box-shadow: none; break-inside: avoid; }}
}}
</style>
</head>
<body>

<header class="topbar">
  <div class="wrap topbar-inner">
    <div class="brand">
      <span class="brand-mark">SD</span>
      <span class="brand-name">Signal Desk</span>
      <span class="brand-sub">Skills &amp; Co-Occurrence Matrix</span>
    </div>
    <nav class="top-nav" aria-label="Primary Navigation">
      <a class="nav-link" href="index.html">3-Way Web Atlas</a>
      <a class="nav-link" href="digest.html">Market Pulse Digest</a>
      <a class="nav-link" href="interviews.html">12-Track Interviews</a>
      <a class="nav-link" href="comp-benchmark.html">Comp Benchmark</a>
      <button type="button" class="nav-link primary" id="printBtn">Print / PDF</button>
    </nav>
  </div>
</header>

<main class="wrap">
  <section class="masthead">
    <div class="eyebrow">Signal Desk &middot; Live Stack Telemetry &amp; Pay Premiums</div>
    <h1>Live AI Stack Co-Occurrence &amp; Skill Pay Premium Matrix</h1>
    <p class="deck">
      Empirical skill frequency, disclosed USD base salary midpoints, and co-occurrence lift across
      <strong>{total_postings:,} live AI job postings</strong> ({full_jd_postings:,} full job descriptions,
      {usd_postings:,} disclosed USD salary bands) spanning {unique_companies:,} hiring companies.
      Filter by technical track (<code>JF01</code>&ndash;<code>JF12</code>), stack category, or keyword to inspect
      which skills dominate demand and which correlate with higher disclosed base bands.
    </p>
    <div class="meta-strip">
      <span class="meta-pill">Corpus: <strong>{total_postings:,} live postings</strong></span>
      <span class="meta-pill">Full JDs: <strong>{full_jd_postings:,}</strong></span>
      <span class="meta-pill">USD Bands: <strong>{usd_postings:,} (Median {baseline_fmt})</strong></span>
      <span class="meta-pill">Tracked Patterns: <strong>{skill_total} skills</strong></span>
      <span class="meta-pill">Snapshot: <strong>{html.escape(snapshot_date)}</strong></span>
    </div>
  </section>

  <section class="kpi-grid" aria-label="Slice Summary Metrics">
    <div class="kpi-card">
      <div class="kpi-label">Active Slice Postings</div>
      <div class="kpi-value" id="kpiPostings">{total_postings:,}</div>
      <div class="kpi-note" id="kpiFullJd">{full_jd_postings:,} with full JD text</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Slice Median USD Base</div>
      <div class="kpi-value accent" id="kpiMedian">{baseline_fmt}</div>
      <div class="kpi-note" id="kpiUsdN">Across {usd_postings:,} disclosed USD bands</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Top Skill in Slice</div>
      <div class="kpi-value" id="kpiTopSkill">&mdash;</div>
      <div class="kpi-note" id="kpiTopSkillNote">Highest posting frequency</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Highest-Paying Skill (n&ge;5)</div>
      <div class="kpi-value accent" id="kpiTopPay">&mdash;</div>
      <div class="kpi-note" id="kpiTopPayNote">Disclosed USD base midpoint</div>
    </div>
  </section>

  <section class="panel" aria-label="Skill Filters and Ranked Pay Premium Matrix">
    <div class="panel-head">
      <h2 class="panel-title">Skill Frequency &amp; Disclosed USD Pay Premium Matrix</h2>
      <span class="panel-sub" id="sliceSummary">Loading skill telemetry...</span>
    </div>

    <div class="controls-grid">
      <div class="field">
        <label for="trackSelect">Track Filter (JF01&ndash;JF12)</label>
        <select id="trackSelect">
          {"".join(track_options_html)}
        </select>
      </div>
      <div class="field">
        <label for="sortSelect">Sort Skills By</label>
        <select id="sortSelect">
          <option value="freq">Posting Frequency (High &rarr; Low)</option>
          <option value="median">Median USD Base (High &rarr; Low)</option>
          <option value="premium">Pay Premium vs Slice Median</option>
          <option value="name">Skill Name (A &rarr; Z)</option>
        </select>
      </div>
      <div class="field">
        <label for="searchInput">Search Skills</label>
        <input id="searchInput" type="search" placeholder="e.g. PyTorch, HIPAA, Kubernetes, Bedrock..." autocomplete="off">
      </div>
      <button type="button" class="reset-btn" id="resetBtn">Reset</button>
    </div>

    <div class="cat-pills" role="group" aria-label="Category Filter">
      <button type="button" class="cat-pill active" data-cat="All">All Categories ({skill_total})</button>
      <button type="button" class="cat-pill" data-cat="cloud_ai">Cloud &amp; AI ({len(CLOUD_AI_PATTERNS)})</button>
      <button type="button" class="cat-pill" data-cat="legacy">Legacy Enterprise ({len(LEGACY_ENTERPRISE_PATTERNS)})</button>
      <button type="button" class="cat-pill" data-cat="compliance">Compliance ({len(COMPLIANCE_PATTERNS)})</button>
    </div>

    <div class="table-scroll" style="margin-top: 16px;">
      <table class="skill-table" aria-label="Ranked Skills Table">
        <thead>
          <tr>
            <th style="width: 44px;">#</th>
            <th>Skill &amp; Category</th>
            <th class="num">Postings</th>
            <th class="num">% Full JDs</th>
            <th class="bar-cell">Demand Share</th>
            <th class="num">Median USD Base</th>
            <th class="num">vs Slice Median</th>
          </tr>
        </thead>
        <tbody id="skillsBody">
          <tr><td colspan="7" class="empty-state">Loading ranked skills...</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <section class="panel" aria-label="Top Co-Occurring Skill Pairs">
    <div class="panel-head">
      <h2 class="panel-title">Top Co-Occurring Skill Pairs</h2>
      <span class="panel-sub" id="coocSummary">Corpus-wide stack pairings from stack_cooccurrence.json</span>
    </div>
    <div class="cooc-grid" id="pairsGrid"></div>

    <div class="panel-head" style="margin-top: 24px;">
      <h3 class="panel-title" style="font-size: 17px;">Top-12 Stack Co-Occurrence Matrix (Shared Postings)</h3>
      <span class="panel-sub">Diagonal = total skill postings; off-diagonal = co-mentions (rust intensity = lift)</span>
    </div>
    <div class="matrix-wrap">
      <table class="cooc-matrix" id="coocMatrix" aria-label="Skill Co-Occurrence Matrix"></table>
    </div>
  </section>

  <noscript>
    <section class="panel">
      <h2 class="panel-title">Static Preview (JavaScript Disabled)</h2>
      <p>Top skills across {total_postings:,} live AI job postings:</p>
      <ul>
        {noscript_html}
      </ul>
    </section>
  </noscript>

  <section class="boundary-box" aria-label="What This Does Not Show">
    <h2>What This Does Not Show</h2>
    <ul class="boundary-list">
      <li><strong>No Causal Pay Attribution:</strong> A skill&rsquo;s median USD base midpoint reflects the postings that mention that skill, not an isolated causal raise. Seniority mix, employer tier, and geography confound raw skill premiums.</li>
      <li><strong>Base Salary Bands Only (No Equity or Bonus):</strong> Disclosed USD figures represent posted base-salary midpoints from {usd_postings:,} postings. Equity grants, sign-on bonuses, and variable cash are excluded because public JDs rarely disclose them consistently.</li>
      <li><strong>Small-Sample Noise in Narrow Tracks:</strong> Filtering to a single track (such as <code>JF07</code> or <code>JF10</code>) can reduce disclosed USD sample counts (<code>n</code>) below 5. Always inspect the <code>n=</code> sample badge before drawing conclusions.</li>
      <li><strong>Regex Pattern Scope:</strong> Skill detection uses deterministic regex patterns from <code>extractor.py</code> across title and full JD text ({full_jd_postings:,} of {total_postings:,} postings have full JD text). Unlisted niche libraries or implicit requirements are not counted.</li>
      <li><strong>Co-Occurrence Is Corpus-Wide:</strong> The Top Co-Occurring Skill Pairs and 12&times;12 matrix are precomputed across the full corpus in <code>data/stack_cooccurrence.json</code> and do not filter by individual track.</li>
    </ul>
  </section>

  <footer class="page-footer">
    <div>Signal Desk &middot; Zero-CDN Static Telemetry &middot; Snapshot {html.escape(snapshot_date)}</div>
    <div class="footer-links">
      <a class="footer-pill" href="index.html">3-Way Web Atlas</a>
      <a class="footer-pill" href="digest.html">Market Pulse Digest</a>
      <a class="footer-pill" href="interviews.html">12-Track Interviews</a>
      <a class="footer-pill" href="comp-benchmark.html">Comp Benchmark</a>
    </div>
  </footer>
</main>

<script id="skillsData" type="application/json">{embedded_json}</script>
<script>
(function () {{
  "use strict";

  var dataEl = document.getElementById("skillsData");
  if (!dataEl) {{
    return;
  }}
  var DATA = JSON.parse(dataEl.textContent || "{{}}");

  var state = {{
    track: "All",
    category: "All",
    sort: "freq",
    query: ""
  }};

  var trackSelect = document.getElementById("trackSelect");
  var sortSelect = document.getElementById("sortSelect");
  var searchInput = document.getElementById("searchInput");
  var resetBtn = document.getElementById("resetBtn");
  var printBtn = document.getElementById("printBtn");
  var catButtons = Array.prototype.slice.call(document.querySelectorAll(".cat-pill"));
  var skillsBody = document.getElementById("skillsBody");
  var sliceSummary = document.getElementById("sliceSummary");
  var kpiPostings = document.getElementById("kpiPostings");
  var kpiFullJd = document.getElementById("kpiFullJd");
  var kpiMedian = document.getElementById("kpiMedian");
  var kpiUsdN = document.getElementById("kpiUsdN");
  var kpiTopSkill = document.getElementById("kpiTopSkill");
  var kpiTopSkillNote = document.getElementById("kpiTopSkillNote");
  var kpiTopPay = document.getElementById("kpiTopPay");
  var kpiTopPayNote = document.getElementById("kpiTopPayNote");

  function esc(str) {{
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }}

  function fmtInt(n) {{
    return Number(n || 0).toLocaleString("en-US");
  }}

  function fmtUsd(n) {{
    if (n == null || isNaN(n)) {{
      return "N/A";
    }}
    return "$" + Math.round(Number(n)).toLocaleString("en-US");
  }}

  function fmtDelta(n) {{
    if (n == null || isNaN(n)) {{
      return "n/a";
    }}
    var v = Math.round(Number(n));
    if (v === 0) {{
      return "$0";
    }}
    return (v > 0 ? "+$" : "-$") + Math.abs(v).toLocaleString("en-US");
  }}

  function shortLabel(name) {{
    var map = {{
      "AWS / Bedrock": "AWS",
      "Azure / Azure OpenAI": "Azure",
      "GCP / Vertex AI": "GCP",
      "RAG / Vector Search": "RAG",
      "Kubernetes / Docker": "K8s/Docker",
      "LangChain / LangGraph / MCP": "Lang/MCP",
      "TensorFlow / JAX": "TF/JAX",
      "Anthropic / Claude": "Claude",
      "TypeScript / Next.js / React": "TS/React",
      "OpenAI / GPT": "OpenAI"
    }};
    return map[name] || name;
  }}

  function renderSkillsTable() {{
    var slice = (DATA.slices && DATA.slices[state.track]) || DATA.slices.All;
    if (!slice) {{
      return;
    }}

    kpiPostings.textContent = fmtInt(slice.total_postings);
    kpiFullJd.textContent = fmtInt(slice.full_jd_postings) + " with full JD text";
    kpiMedian.textContent = fmtUsd(slice.baseline_median_usd);
    kpiUsdN.textContent = "Across " + fmtInt(slice.usd_postings) + " disclosed USD bands";

    var allSliceSkills = slice.skills || [];
    var byFreq = allSliceSkills.slice().sort(function (a, b) {{
      return (b.count - a.count) || a.name.localeCompare(b.name);
    }});
    if (byFreq.length > 0 && byFreq[0].count > 0) {{
      kpiTopSkill.textContent = shortLabel(byFreq[0].name);
      kpiTopSkillNote.textContent = fmtInt(byFreq[0].count) + " postings (" + byFreq[0].pct_jd.toFixed(1) + "% of full JDs)";
    }} else {{
      kpiTopSkill.textContent = "—";
      kpiTopSkillNote.textContent = "No matched skills in slice";
    }}

    var qualifiedPay = allSliceSkills.filter(function (s) {{
      return s.median_usd != null && s.usd_n >= 5;
    }}).sort(function (a, b) {{
      return (b.median_usd - a.median_usd) || (b.usd_n - a.usd_n);
    }});
    if (qualifiedPay.length === 0) {{
      qualifiedPay = allSliceSkills.filter(function (s) {{
        return s.median_usd != null && s.usd_n > 0;
      }}).sort(function (a, b) {{
        return (b.median_usd - a.median_usd) || (b.usd_n - a.usd_n);
      }});
    }}
    if (qualifiedPay.length > 0) {{
      kpiTopPay.textContent = shortLabel(qualifiedPay[0].name);
      kpiTopPayNote.textContent = fmtUsd(qualifiedPay[0].median_usd) + " median (n=" + qualifiedPay[0].usd_n + ")";
    }} else {{
      kpiTopPay.textContent = "—";
      kpiTopPayNote.textContent = "No disclosed USD bands";
    }}

    var q = state.query.trim().toLowerCase();
    var filtered = allSliceSkills.filter(function (sk) {{
      if (state.category !== "All" && sk.cat !== state.category) {{
        return false;
      }}
      if (q) {{
        var hay = (sk.name + " " + sk.cat_label).toLowerCase();
        if (hay.indexOf(q) === -1) {{
          return false;
        }}
      }}
      return true;
    }});

    filtered.sort(function (a, b) {{
      if (state.sort === "median") {{
        var am = a.median_usd == null ? -1 : a.median_usd;
        var bm = b.median_usd == null ? -1 : b.median_usd;
        return (bm - am) || (b.count - a.count) || a.name.localeCompare(b.name);
      }}
      if (state.sort === "premium") {{
        var ap = a.premium_usd == null ? -9999999 : a.premium_usd;
        var bp = b.premium_usd == null ? -9999999 : b.premium_usd;
        return (bp - ap) || (b.usd_n - a.usd_n) || a.name.localeCompare(b.name);
      }}
      if (state.sort === "name") {{
        return a.name.localeCompare(b.name);
      }}
      return (b.count - a.count) || a.name.localeCompare(b.name);
    }});

    var maxCount = 1;
    for (var i = 0; i < filtered.length; i += 1) {{
      if (filtered[i].count > maxCount) {{
        maxCount = filtered[i].count;
      }}
    }}

    sliceSummary.textContent =
      "Showing " + filtered.length + " of " + allSliceSkills.length + " skills · " +
      (state.track === "All" ? "All Tracks" : state.track) +
      " (" + fmtInt(slice.full_jd_postings) + " full JDs · " + fmtInt(slice.usd_postings) + " USD bands)";

    if (filtered.length === 0) {{
      skillsBody.innerHTML = '<tr><td colspan="7" class="empty-state">No skills match your current filter.</td></tr>';
      return;
    }}

    var rowsHtml = filtered.map(function (sk, idx) {{
      var barPct = sk.count > 0 ? Math.max(2, Math.round((sk.count / maxCount) * 100)) : 0;
      var medHtml = sk.median_usd != null
        ? '<span class="pay-val">' + esc(fmtUsd(sk.median_usd)) + '</span><span class="pay-sample">n=' + fmtInt(sk.usd_n) + '</span>'
        : '<span class="pay-sample">n=0</span>';

      var premClass = "flat";
      if (sk.premium_usd != null) {{
        if (sk.premium_usd > 0) {{
          premClass = "above";
        }} else if (sk.premium_usd < 0) {{
          premClass = "below";
        }}
      }}
      var premHtml = '<span class="prem-pill ' + premClass + '">' + esc(fmtDelta(sk.premium_usd)) + '</span>';

      return (
        "<tr>" +
          '<td class="rank-num">' + (idx + 1) + "</td>" +
          '<td><span class="skill-name">' + esc(sk.name) + '</span>' +
            '<span class="cat-badge ' + esc(sk.cat) + '">' + esc(sk.cat_label) + "</span></td>" +
          '<td class="num"><strong>' + fmtInt(sk.count) + "</strong></td>" +
          '<td class="num">' + sk.pct_jd.toFixed(1) + "%</td>" +
          '<td class="bar-cell">' +
            '<div class="bar-track"><div class="bar-fill" style="width:' + barPct + '%"></div></div>' +
            '<div class="bar-caption">' + sk.pct_jd.toFixed(1) + "% of slice full JDs</div>" +
          "</td>" +
          '<td class="num">' + medHtml + "</td>" +
          '<td class="num">' + premHtml + "</td>" +
        "</tr>"
      );
    }});

    skillsBody.innerHTML = rowsHtml.join("");
  }}

  function renderCooccurrence() {{
    var cooc = DATA.cooccurrence || {{}};
    var pairs = cooc.top_pairs || [];
    var pairsGrid = document.getElementById("pairsGrid");
    var coocSummary = document.getElementById("coocSummary");

    if (coocSummary) {{
      coocSummary.textContent =
        fmtInt(cooc.postings_with_any_skill) + " of " + fmtInt(cooc.total_postings) +
        " postings matched >=1 tracked skill · Top " + pairs.length + " pairings";
    }}

    if (pairsGrid) {{
      var maxCo = 1;
      for (var i = 0; i < pairs.length; i += 1) {{
        if (pairs[i].co_mentions > maxCo) {{
          maxCo = pairs[i].co_mentions;
        }}
      }}
      pairsGrid.innerHTML = pairs.map(function (p, idx) {{
        var w = Math.max(4, Math.round((p.co_mentions / maxCo) * 100));
        return (
          '<article class="pair-card">' +
            '<div class="pair-head">' +
              '<div class="pair-title">#' + (idx + 1) + " " + esc(p.skill_a) +
                '<span class="pair-plus">+</span>' + esc(p.skill_b) + "</div>" +
              '<span class="lift-badge">' + Number(p.lift).toFixed(2) + "x lift</span>" +
            "</div>" +
            '<div class="pair-bar-track"><div class="pair-bar-fill" style="width:' + w + '%"></div></div>' +
            '<div class="pair-meta">' +
              "<span><strong>" + fmtInt(p.co_mentions) + "</strong> shared postings</span>" +
              "<span>" + Number(p.pct_of_a).toFixed(1) + "% of A &middot; " + Number(p.pct_of_b).toFixed(1) + "% of B</span>" +
            "</div>" +
          "</article>"
        );
      }}).join("");
    }}

    var matrixEl = document.getElementById("coocMatrix");
    var skills = cooc.skills || [];
    var counts = cooc.counts_matrix || [];
    var lifts = cooc.lift_matrix || [];
    if (!matrixEl || skills.length === 0) {{
      return;
    }}

    var thead = "<thead><tr><th>Skill</th>" + skills.map(function (s) {{
      return '<th title="' + esc(s) + '">' + esc(shortLabel(s)) + "</th>";
    }}).join("") + "</tr></thead>";

    var tbodyRows = skills.map(function (rowSkill, r) {{
      var cells = skills.map(function (colSkill, c) {{
        var val = (counts[r] && counts[r][c]) || 0;
        var lift = (lifts[r] && lifts[r][c]) || 0;
        if (r === c) {{
          return '<td class="diag" title="' + esc(rowSkill) + ': ' + fmtInt(val) + ' postings">' + fmtInt(val) + "</td>";
        }}
        var alpha = Math.min(0.45, Math.max(0.03, (lift / 4.2) * 0.42));
        var bg = "rgba(154, 74, 34, " + alpha.toFixed(2) + ")";
        var textColor = alpha >= 0.28 ? "#1f1b18" : "#574e46";
        return (
          '<td style="background:' + bg + ";color:" + textColor + '" ' +
            'title="' + esc(rowSkill) + " + " + esc(colSkill) + ": " + fmtInt(val) +
            " shared (" + Number(lift).toFixed(2) + 'x lift)">' + fmtInt(val) + "</td>"
        );
      }}).join("");
      return '<tr><th title="' + esc(rowSkill) + '">' + esc(shortLabel(rowSkill)) + "</th>" + cells + "</tr>";
    }}).join("");

    matrixEl.innerHTML = thead + "<tbody>" + tbodyRows + "</tbody>";
  }}

  if (trackSelect) {{
    trackSelect.addEventListener("change", function () {{
      state.track = trackSelect.value || "All";
      renderSkillsTable();
    }});
  }}

  if (sortSelect) {{
    sortSelect.addEventListener("change", function () {{
      state.sort = sortSelect.value || "freq";
      renderSkillsTable();
    }});
  }}

  if (searchInput) {{
    searchInput.addEventListener("input", function () {{
      state.query = searchInput.value || "";
      renderSkillsTable();
    }});
  }}

  catButtons.forEach(function (btn) {{
    btn.addEventListener("click", function () {{
      state.category = btn.getAttribute("data-cat") || "All";
      catButtons.forEach(function (b) {{
        b.classList.toggle("active", b === btn);
      }});
      renderSkillsTable();
    }});
  }});

  if (resetBtn) {{
    resetBtn.addEventListener("click", function () {{
      state.track = "All";
      state.category = "All";
      state.sort = "freq";
      state.query = "";
      if (trackSelect) trackSelect.value = "All";
      if (sortSelect) sortSelect.value = "freq";
      if (searchInput) searchInput.value = "";
      catButtons.forEach(function (b) {{
        b.classList.toggle("active", b.getAttribute("data-cat") === "All");
      }});
      renderSkillsTable();
    }});
  }}

  if (printBtn) {{
    printBtn.addEventListener("click", function () {{
      window.print();
    }});
  }}

  renderSkillsTable();
  renderCooccurrence();
}})();
</script>
</body>
</html>
"""


def build_skills_page(
    db_path: Path = DEFAULT_DB,
    cooc_path: Path = DEFAULT_COOC,
    analytics_path: Path = DEFAULT_ANALYTICS,
    out_path: Path = DEFAULT_OUT,
) -> Path:
    """Build and write docs/skills.html with LF line endings."""
    payload = build_skills_payload(db_path=db_path, cooc_path=cooc_path, analytics_path=analytics_path)
    html_text = render_skills_html(payload)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_text, encoding="utf-8", newline="\n")
    print(
        f"[OK] Wrote {out_path} ({len(html_text):,} bytes, "
        f"{payload['skill_count_total']} skills across {payload['total_postings']:,} postings, "
        f"{payload['full_jd_postings']:,} full JDs, {payload['usd_postings']:,} USD bands)"
    )
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build zero-CDN Signal Desk Skills & Co-Occurrence Matrix page.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to SQLite database.")
    parser.add_argument("--cooc", type=Path, default=DEFAULT_COOC, help="Path to stack_cooccurrence.json.")
    parser.add_argument("--analytics", type=Path, default=DEFAULT_ANALYTICS, help="Path to all_market_analytics.json.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output HTML path.")
    args = parser.parse_args()
    build_skills_page(db_path=args.db, cooc_path=args.cooc, analytics_path=args.analytics, out_path=args.out)


if __name__ == "__main__":
    main()
