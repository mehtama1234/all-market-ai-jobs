"""Build zero-CDN Signal Desk interactive Compensation & Offer Benchmark Calculator HTML page."""
from __future__ import annotations

import argparse
import html
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.comp import (
    FAMILY_CANONICAL,
    FORTUNE_1000_REFERENCE,
    NEGOTIATION_LEVERS_BY_FAMILY,
    OPEN_MARKET_FAMILY_CALIBRATION,
    SENIORITY_MULTIPLIERS,
    normalize_job_family,
    normalize_seniority,
)

DEFAULT_DB = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
DEFAULT_ANALYTICS = REPO_ROOT / "data" / "all_market_analytics.json"
DEFAULT_OUT = REPO_ROOT / "docs" / "comp-benchmark.html"

TECHNICAL_TRACK_IDS = [f"JF{i:02d}" for i in range(1, 13)]

SENIORITY_OPTIONS = [
    ("All", "All Seniority"),
    ("Intern / Entry", "Intern"),
    ("Mid / IC", "Mid"),
    ("Senior", "Senior"),
    ("Staff / Principal / Lead", "Staff"),
    ("Exec / VP / Director", "Exec"),
]

WORK_MODE_OPTIONS = [
    ("All", "All Work Modes"),
    ("Remote", "Remote"),
    ("Hybrid", "Hybrid"),
    ("Onsite", "Onsite"),
]

ALL_TRACKS_LEVERS = [
    {
        "title": "Quantified Production Reliability & Cost Savings",
        "signal": "Latency / GPU Spend / Eval Pass-Rate",
        "rationale": "Anchoring negotiation around measurable production outcomes (inference cost reduction, p95 latency wins, or eval regression gates) moves offers from median toward P75+.",
    },
    {
        "title": "Cross-Stack Ownership (Model + Infra + Product)",
        "signal": "Python + Cloud/K8s + Evaluation",
        "rationale": "Candidates who bridge model behavior, deployment infrastructure, and auditability reduce headcount risk and qualify for top-quartile base bands.",
    },
    {
        "title": "Competing Written Bands & Level Calibration",
        "signal": "Level Scope + Competing Benchmarks",
        "rationale": "Base salary ceilings are tightly bound to level; demonstrating Staff-level architectural ownership or a competing written band is the cleanest lever to lift base.",
    },
]


def _normalize_work_mode(raw: str | None) -> str:
    val = (raw or "").strip().lower()
    if val == "remote":
        return "Remote"
    if val == "hybrid":
        return "Hybrid"
    if val in ("onsite", "on-site", "in-person", "in person"):
        return "Onsite"
    return "Unspecified"


def load_usd_postings_from_sqlite(db_path: Path) -> tuple[list[dict[str, Any]], int]:
    """Load all USD-disclosed job postings and total corpus count from SQLite."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        total_postings = int(conn.execute("SELECT COUNT(*) FROM job_postings").fetchone()[0])
        rows = conn.execute(
            """
            SELECT
                posting_hash, source_name, company_name, title, location,
                region, work_mode, vertical, job_family, seniority,
                salary_min, salary_max, salary_currency, posted_at, url
            FROM job_postings
            WHERE UPPER(COALESCE(salary_currency, '')) = 'USD'
              AND (salary_min IS NOT NULL OR salary_max IS NOT NULL)
            ORDER BY
                ((COALESCE(salary_min, salary_max) + COALESCE(salary_max, salary_min)) / 2) DESC,
                company_name COLLATE NOCASE ASC,
                title COLLATE NOCASE ASC
            """
        ).fetchall()
    finally:
        conn.close()

    records: list[dict[str, Any]] = []
    for row in rows:
        sal_min = row["salary_min"]
        sal_max = row["salary_max"]
        lo = int(sal_min if sal_min is not None else sal_max)
        hi = int(sal_max if sal_max is not None else sal_min)
        if lo > hi:
            lo, hi = hi, lo
        if not (25_000 <= lo <= hi <= 950_000):
            continue
        fam_id, fam_label = normalize_job_family(str(row["job_family"] or ""))
        sen = normalize_seniority(str(row["seniority"] or "Mid / IC"))
        wm = _normalize_work_mode(row["work_mode"])
        records.append(
            {
                "c": str(row["company_name"] or "").strip(),
                "t": str(row["title"] or "").strip(),
                "f": fam_id,
                "fl": fam_label,
                "s": sen,
                "w": wm,
                "l": str(row["location"] or "").strip(),
                "r": str(row["region"] or "").strip(),
                "mn": lo,
                "mx": hi,
                "md": (lo + hi) // 2,
                "u": str(row["url"] or "").strip(),
                "d": str(row["posted_at"] or "")[:10],
            }
        )
    return records, total_postings


def _safe_json_for_html(payload: Any) -> str:
    """Serialize JSON safely for embedding inside an HTML <script type='application/json'> block."""
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_comp_benchmark_html(
    postings: list[dict[str, Any]],
    total_postings: int,
    analytics: dict[str, Any],
) -> str:
    """Render the self-contained, zero-CDN Signal Desk Compensation & Offer Benchmark Calculator."""
    cov = analytics.get("coverage") or {}
    unique_companies = int(cov.get("unique_companies_hiring_ai", 0))
    usd_companies = len({p["c"] for p in postings if p["c"]})
    generated_at = str(analytics.get("generated_at_utc") or "").strip()
    snapshot_date = generated_at[:10] if len(generated_at) >= 10 else "current snapshot"

    track_counts: dict[str, int] = {fid: 0 for fid in TECHNICAL_TRACK_IDS}
    for rec in postings:
        if rec["f"] in track_counts:
            track_counts[rec["f"]] += 1

    tracks_meta = [
        {
            "id": fid,
            "label": FAMILY_CANONICAL[fid],
            "count": track_counts.get(fid, 0),
            "calibrated_senior_median": OPEN_MARKET_FAMILY_CALIBRATION.get(fid, 195_000),
            "levers": NEGOTIATION_LEVERS_BY_FAMILY.get(fid, ALL_TRACKS_LEVERS),
        }
        for fid in TECHNICAL_TRACK_IDS
    ]

    sal_summary = analytics.get("salary_summary") or {}
    overall_median = int(sal_summary.get("median_midpoint_usd") or 195_000)

    payload = {
        "schema": "all_market_ai_jobs.comp_benchmark.v1",
        "snapshot_date": snapshot_date,
        "total_postings": total_postings,
        "usd_postings_count": len(postings),
        "usd_companies_count": usd_companies,
        "unique_companies": unique_companies,
        "overall_median_usd": overall_median,
        "fortune_1000_median_usd": int(FORTUNE_1000_REFERENCE["median_midpoint_usd"]),
        "seniority_multipliers": SENIORITY_MULTIPLIERS,
        "all_tracks_levers": ALL_TRACKS_LEVERS,
        "tracks": tracks_meta,
        "postings": postings,
    }
    embedded_json = _safe_json_for_html(payload)

    track_options_html = ['<option value="All">All Tracks (JF01–JF12 · ' + str(len(postings)) + ' bands)</option>']
    for tm in tracks_meta:
        track_options_html.append(
            f'<option value="{html.escape(tm["id"])}">{html.escape(tm["label"])} ({tm["count"]})</option>'
        )

    seniority_options_html = [
        f'<option value="{html.escape(val)}">{html.escape(label)}</option>'
        for val, label in SENIORITY_OPTIONS
    ]

    work_mode_options_html = [
        f'<option value="{html.escape(val)}">{html.escape(label)}</option>'
        for val, label in WORK_MODE_OPTIONS
    ]

    noscript_rows = []
    for rec in postings[:15]:
        noscript_rows.append(
            f"<li><strong>{html.escape(rec['c'])}</strong> &mdash; {html.escape(rec['t'])} "
            f"({html.escape(rec['f'])} &middot; ${rec['mn']:,}&ndash;${rec['mx']:,})</li>"
        )
    noscript_html = "\n".join(noscript_rows)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Signal Desk &middot; AI Compensation &amp; Offer Benchmark Calculator</title>
<meta name="description" content="Zero-CDN Signal Desk interactive AI Compensation and Offer Benchmark Calculator backed by {len(postings):,} live USD-disclosed salary bands from {total_postings:,} AI job postings.">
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
  text-decoration: underline;
  color: var(--rust-dark);
}}

.wrap {{
  max-width: 1140px;
  margin: 0 auto;
  padding: 0 20px;
}}

/* Sticky Navigation Bar */
.topbar {{
  position: sticky;
  top: 0;
  z-index: 40;
  background: rgba(243, 237, 226, 0.95);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--rule);
}}

.topbar-inner {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  min-height: 58px;
  padding: 8px 0;
  flex-wrap: wrap;
}}

.brand {{
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 700;
  color: var(--ink);
}}

.brand-mark {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 5px;
  background: var(--ink);
  color: var(--card);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
}}

.brand-name {{
  font-family: var(--font-serif);
  font-size: 16px;
  font-weight: 700;
}}

.brand-sub {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  border-left: 1px solid var(--rule-strong);
  padding-left: 10px;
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
  gap: 5px;
  padding: 6px 11px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  font-family: var(--font-sans);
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
  padding: 30px 0 22px;
  border-bottom: 1px solid var(--rule);
}}

.eyebrow {{
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: var(--rust);
  font-weight: 700;
  margin-bottom: 8px;
}}

.eyebrow::before {{
  content: "";
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--rust);
}}

h1 {{
  margin: 0 0 10px;
  font-family: var(--font-serif);
  font-size: clamp(26px, 3.6vw, 38px);
  line-height: 1.15;
  letter-spacing: -0.015em;
  color: var(--ink);
}}

.deck {{
  margin: 0 0 16px;
  max-width: 76ch;
  color: var(--ink-muted);
  font-size: 15px;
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
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--rule);
  background: var(--card);
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}}

.meta-pill strong {{
  color: var(--ink);
  font-weight: 700;
}}

/* Panels & Sections */
.panel {{
  margin-top: 22px;
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 20px;
}}

.panel-head {{
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--rule);
}}

.panel-title {{
  margin: 0;
  font-family: var(--font-serif);
  font-size: 19px;
  color: var(--ink);
}}

.panel-sub {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}}

/* Controls Grid */
.controls-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 14px;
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
  letter-spacing: 0.07em;
  font-weight: 700;
  color: var(--ink-muted);
}}

.field select,
.field input[type="number"],
.field input[type="text"] {{
  width: 100%;
  padding: 9px 11px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 14px;
  font-weight: 600;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}}

.field select:focus,
.field input:focus {{
  outline: 2px solid var(--rust-soft);
  border-color: var(--rust);
  background: var(--card);
}}

.offer-input-wrap {{
  position: relative;
  display: flex;
  align-items: center;
}}

.offer-prefix {{
  position: absolute;
  left: 11px;
  font-family: var(--font-mono);
  font-weight: 700;
  color: var(--rust);
  pointer-events: none;
}}

.offer-input-wrap input {{
  padding-left: 26px !important;
  font-family: var(--font-mono) !important;
}}

.quick-bar {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed var(--rule);
}}

.preset-group {{
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}}

.preset-label {{
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
  text-transform: uppercase;
  letter-spacing: 0.06em;
  margin-right: 4px;
}}

.chip-btn {{
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}}

.chip-btn:hover,
.chip-btn.active {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

.reset-btn {{
  padding: 5px 11px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink-muted);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}}

.reset-btn:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

/* Basis Notice */
.basis-note {{
  margin-top: 14px;
  padding: 10px 13px;
  border-radius: 6px;
  border-left: 3px solid var(--rust);
  background: var(--paper);
  font-size: 13px;
  color: var(--ink-muted);
}}

.basis-note strong {{
  color: var(--ink);
}}

/* KPI Readout Grid */
.kpi-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 12px;
  margin-top: 16px;
}}

.kpi-card {{
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 7px;
  padding: 13px 14px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}}

.kpi-card.highlight {{
  background: var(--rust-soft);
  border-color: var(--rust-border);
}}

.kpi-label {{
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  font-weight: 700;
}}

.kpi-value {{
  font-family: var(--font-mono);
  font-size: 22px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.2;
}}

.kpi-card.highlight .kpi-value {{
  color: var(--rust-dark);
}}

.kpi-sub {{
  font-size: 12px;
  color: var(--ink-muted);
}}

/* Pure-CSS Distribution Bar */
.dist-section {{
  margin-top: 20px;
  padding-top: 18px;
  border-top: 1px solid var(--rule);
}}

.dist-head {{
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}}

.dist-title {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  font-weight: 700;
  color: var(--ink);
}}

.dist-scale-note {{
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}}

.bar-stage {{
  position: relative;
  padding: 36px 0 42px;
}}

.bar-track {{
  position: relative;
  height: 18px;
  border-radius: 999px;
  background: var(--card-alt);
  border: 1px solid var(--rule-strong);
}}

.bar-iqr {{
  position: absolute;
  top: -1px;
  bottom: -1px;
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  border-radius: 999px;
}}

.bar-upper {{
  position: absolute;
  top: 2px;
  bottom: 2px;
  background: rgba(154, 74, 34, 0.24);
  border-radius: 0 999px 999px 0;
}}

.bar-tick {{
  position: absolute;
  top: -4px;
  width: 2px;
  height: 26px;
  background: var(--ink-muted);
  transform: translateX(-50%);
}}

.bar-tick.median {{
  width: 3px;
  background: var(--ink);
}}

.bar-tick-label {{
  position: absolute;
  top: 28px;
  left: 50%;
  transform: translateX(-50%);
  white-space: nowrap;
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--ink-muted);
  text-align: center;
  line-height: 1.25;
}}

.bar-tick.median .bar-tick-label {{
  color: var(--ink);
  font-weight: 700;
}}

.offer-pin {{
  position: absolute;
  top: -8px;
  transform: translateX(-50%);
  z-index: 5;
  display: flex;
  flex-direction: column;
  align-items: center;
}}

.offer-pin-tag {{
  position: absolute;
  bottom: 34px;
  white-space: nowrap;
  background: var(--rust);
  color: var(--card);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  padding: 3px 8px;
  border-radius: 4px;
  box-shadow: 0 2px 6px rgba(31, 27, 24, 0.18);
}}

.offer-pin-stem {{
  width: 3px;
  height: 34px;
  background: var(--rust);
  border-radius: 2px;
}}

.offer-pin-dot {{
  position: absolute;
  top: 11px;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: var(--rust);
  border: 2px solid var(--card);
}}

/* Pure-CSS Binned Histogram */
.hist-wrap {{
  margin-top: 16px;
  padding: 14px;
  border-radius: 7px;
  background: var(--paper);
  border: 1px solid var(--rule);
}}

.hist-title {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--ink-muted);
  font-weight: 700;
  margin-bottom: 10px;
}}

.hist-rows {{
  display: flex;
  flex-direction: column;
  gap: 6px;
}}

.hist-row {{
  display: grid;
  grid-template-columns: 128px 1fr 48px;
  gap: 10px;
  align-items: center;
}}

.hist-label {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
  text-align: right;
}}

.hist-bar-bg {{
  height: 14px;
  background: var(--card-alt);
  border-radius: 3px;
  overflow: hidden;
}}

.hist-bar-fill {{
  height: 100%;
  background: var(--ink-faint);
  border-radius: 3px;
  transition: width 0.2s ease;
}}

.hist-row.has-offer .hist-bar-fill {{
  background: var(--rust);
}}

.hist-row.has-offer .hist-label,
.hist-row.has-offer .hist-count {{
  color: var(--rust-dark);
  font-weight: 700;
}}

.hist-count {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}}

/* Negotiation Counter-Band & Levers */
.counter-box {{
  margin-top: 18px;
  padding: 16px 18px;
  border-radius: 7px;
  border: 1px solid var(--rust-border);
  background: var(--rust-soft);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}}

.counter-left {{
  max-width: 68ch;
}}

.counter-eyebrow {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  font-weight: 700;
  color: var(--rust-dark);
  margin-bottom: 4px;
}}

.counter-band {{
  font-family: var(--font-mono);
  font-size: 22px;
  font-weight: 700;
  color: var(--ink);
}}

.counter-rationale {{
  margin: 4px 0 0;
  font-size: 13.5px;
  color: var(--ink-muted);
}}

.verdict-badge {{
  display: inline-flex;
  align-items: center;
  padding: 6px 12px;
  border-radius: 999px;
  background: var(--ink);
  color: var(--card);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
}}

.levers-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 12px;
  margin-top: 14px;
}}

.lever-card {{
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 7px;
  padding: 13px 14px;
}}

.lever-signal {{
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--rust);
  font-weight: 700;
  margin-bottom: 4px;
}}

.lever-title {{
  margin: 0 0 6px;
  font-size: 14px;
  font-weight: 700;
  color: var(--ink);
}}

.lever-body {{
  margin: 0;
  font-size: 13px;
  color: var(--ink-muted);
  line-height: 1.48;
}}

/* Sortable Table */
.table-toolbar {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}}

.search-box {{
  flex: 1 1 260px;
  max-width: 380px;
  padding: 8px 11px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  font-size: 13.5px;
}}

.search-box:focus {{
  outline: 2px solid var(--rust-soft);
  border-color: var(--rust);
  background: var(--card);
}}

.table-scroll {{
  overflow-x: auto;
  border: 1px solid var(--rule);
  border-radius: 7px;
  background: var(--card);
}}

table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}}

thead {{
  background: var(--card-alt);
  border-bottom: 1px solid var(--rule-strong);
}}

th {{
  text-align: left;
  padding: 10px 11px;
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink);
  white-space: nowrap;
  cursor: pointer;
  user-select: none;
}}

th:hover {{
  color: var(--rust);
}}

th.num, td.num {{
  text-align: right;
  font-family: var(--font-mono);
  white-space: nowrap;
}}

td {{
  padding: 9px 11px;
  border-bottom: 1px solid var(--rule);
  vertical-align: top;
}}

tbody tr:hover {{
  background: var(--paper);
}}

.track-tag {{
  display: inline-block;
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--card-alt);
  border: 1px solid var(--rule);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  color: var(--ink);
}}

.mode-tag {{
  display: inline-block;
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--paper);
  border: 1px solid var(--rule);
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-muted);
}}

.ext-link {{
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  color: var(--rust);
  white-space: nowrap;
}}

.empty-state {{
  padding: 28px 16px;
  text-align: center;
  color: var(--ink-muted);
  font-size: 13.5px;
}}

/* Boundary Panel & Footer */
.boundary-panel {{
  margin-top: 26px;
  background: var(--card-alt);
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius);
  padding: 18px 20px;
}}

.boundary-title {{
  margin: 0 0 10px;
  font-family: var(--font-mono);
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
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

@media (max-width: 680px) {{
  .hist-row {{
    grid-template-columns: 96px 1fr 38px;
  }}
  .bar-tick-label {{
    font-size: 9.5px;
  }}
}}

@media print {{
  .topbar, .quick-bar, .table-toolbar {{ display: none !important; }}
  body {{ background: #ffffff; }}
  .panel {{ box-shadow: none; break-inside: avoid; }}
}}
</style>
</head>
<body>

<header class="topbar">
  <div class="wrap topbar-inner">
    <div class="brand">
      <span class="brand-mark">SD</span>
      <span class="brand-name">Signal Desk</span>
      <span class="brand-sub">Compensation &amp; Offer Benchmark</span>
    </div>
    <nav class="top-nav" aria-label="Primary Navigation">
      <a class="nav-link" href="index.html">3-Way Web Atlas</a>
      <a class="nav-link" href="digest.html">Market Pulse Digest</a>
      <a class="nav-link" href="interviews.html">12-Track Interviews</a>
      <button type="button" class="nav-link primary" id="printBtn">Print / PDF</button>
    </nav>
  </div>
</header>

<main class="wrap">
  <section class="masthead">
    <div class="eyebrow">Signal Desk &middot; Live USD Salary Band Telemetry</div>
    <h1>AI Compensation &amp; Offer Benchmark Calculator</h1>
    <p class="deck">
      Benchmark a USD base salary offer against <strong>{len(postings):,} live USD-disclosed salary bands</strong>
      spanning {usd_companies:,} employers inside the {total_postings:,}-posting All-Market AI Jobs SQLite corpus.
      Filter by technical track (<code>JF01</code>&ndash;<code>JF12</code>), seniority, and work mode for instant
      percentile rank, P25/Median/P75/P90 base midpoints, and a data-backed counter-band.
    </p>
    <div class="meta-strip">
      <span class="meta-pill">USD Bands: <strong>{len(postings):,} live postings</strong></span>
      <span class="meta-pill">Disclosing Employers: <strong>{usd_companies:,}</strong></span>
      <span class="meta-pill">Full Corpus: <strong>{total_postings:,} postings &middot; {unique_companies:,} companies</strong></span>
      <span class="meta-pill">Snapshot: <strong>{html.escape(snapshot_date)}</strong></span>
    </div>
  </section>

  <section class="panel" aria-label="Offer Benchmark Controls">
    <div class="panel-head">
      <h2 class="panel-title">Benchmark Parameters</h2>
      <span class="panel-sub" id="sliceSummary">Loading live USD bands...</span>
    </div>

    <div class="controls-grid">
      <div class="field">
        <label for="trackSelect">Track (JF01&ndash;JF12)</label>
        <select id="trackSelect">
          {"".join(track_options_html)}
        </select>
      </div>

      <div class="field">
        <label for="senioritySelect">Seniority</label>
        <select id="senioritySelect">
          {"".join(seniority_options_html)}
        </select>
      </div>

      <div class="field">
        <label for="workModeSelect">Work Mode</label>
        <select id="workModeSelect">
          {"".join(work_mode_options_html)}
        </select>
      </div>

      <div class="field">
        <label for="offerInput">Base Offer ($ USD / yr)</label>
        <div class="offer-input-wrap">
          <span class="offer-prefix">$</span>
          <input id="offerInput" type="number" min="25000" max="1500000" step="5000" value="200000" aria-label="Base salary offer in USD">
        </div>
      </div>
    </div>

    <div class="quick-bar">
      <div class="preset-group" aria-label="Quick offer presets">
        <span class="preset-label">Quick Offer:</span>
        <button type="button" class="chip-btn" data-offer="150000">$150k</button>
        <button type="button" class="chip-btn" data-offer="185000">$185k</button>
        <button type="button" class="chip-btn active" data-offer="200000">$200k</button>
        <button type="button" class="chip-btn" data-offer="240000">$240k</button>
        <button type="button" class="chip-btn" data-offer="300000">$300k</button>
      </div>
      <button type="button" class="reset-btn" id="resetBtn">Reset Filters</button>
    </div>

    <div class="basis-note" id="basisNote"></div>

    <div class="kpi-grid" id="kpiGrid" aria-live="polite"></div>

    <div class="dist-section" aria-label="Base Salary Distribution">
      <div class="dist-head">
        <span class="dist-title">Base Midpoint Distribution &amp; Offer Marker</span>
        <span class="dist-scale-note" id="distScaleNote"></span>
      </div>
      <div class="bar-stage" id="distBarStage"></div>
      <div class="hist-wrap" id="histWrap"></div>
    </div>

    <div class="counter-box" id="counterBox" aria-live="polite"></div>

    <div class="levers-grid" id="leversGrid"></div>
  </section>

  <section class="panel" aria-label="Matching Live USD Postings">
    <div class="panel-head">
      <h2 class="panel-title">Matching Live USD-Disclosed Postings</h2>
      <span class="panel-sub" id="tableCountLabel">0 postings</span>
    </div>

    <div class="table-toolbar">
      <input type="text" id="tableSearch" class="search-box" placeholder="Filter by company, role title, or location..." aria-label="Filter matching postings">
      <span class="panel-sub">Click any column header to sort</span>
    </div>

    <div class="table-scroll">
      <table>
        <thead>
          <tr>
            <th data-sort="c">Company <span class="sort-ind"></span></th>
            <th data-sort="t">Role Title <span class="sort-ind"></span></th>
            <th data-sort="f">Track <span class="sort-ind"></span></th>
            <th data-sort="s">Seniority <span class="sort-ind"></span></th>
            <th data-sort="w">Mode <span class="sort-ind"></span></th>
            <th data-sort="mn" class="num">Disclosed Band <span class="sort-ind"></span></th>
            <th data-sort="md" class="num">Midpoint <span class="sort-ind"></span></th>
            <th>Link</th>
          </tr>
        </thead>
        <tbody id="postingsTbody"></tbody>
      </table>
    </div>

    <noscript>
      <div class="empty-state">
        <p>JavaScript is required for interactive filtering and percentile calculation. Top USD-disclosed postings in this snapshot:</p>
        <ul style="text-align:left;max-width:720px;margin:10px auto;">{noscript_html}</ul>
      </div>
    </noscript>
  </section>

  <section class="boundary-panel" aria-label="What This Does Not Show">
    <h2 class="boundary-title">What This Does Not Show</h2>
    <ul class="boundary-list">
      <li><strong>Base salary only &mdash; no equity, RSUs, or bonus:</strong> Every range in this calculator reflects disclosed annual base salary in USD. Stock grants, RSUs, startup options, sign-on cash, performance bonuses, and carry are excluded and frequently represent 20%&ndash;60%+ of total compensation at frontier labs and public tech employers.</li>
      <li><strong>Public USD-disclosed postings only:</strong> Only the {len(postings):,} deduplicated open-market postings in the current SQLite snapshot that publish explicit USD base ranges are included. Employers that omit pay ranges, non-USD international roles, and referral-only or confidential executive searches are not represented.</li>
      <li><strong>Posted ranges vs. signed offers:</strong> Employer-posted statutory pay bands (e.g., California, New York, Colorado, Washington pay-transparency laws) often span wide ranges; actual signed offers depend on interview calibration, leveling, and geographic tier.</li>
      <li><strong>Small-sample calibration fallback:</strong> When a narrow Track &times; Seniority &times; Work Mode filter matches fewer than 4 live postings, percentile anchors fall back to corpus-calibrated seniority multipliers rather than overfitting to 1&ndash;3 rows.</li>
    </ul>
  </section>

  <footer class="page-footer">
    <div>Signal Desk &middot; All-Market AI Jobs Census &middot; Zero-CDN Static Artifact</div>
    <div class="footer-links">
      <a class="footer-pill" href="index.html">3-Way Web Atlas</a>
      <a class="footer-pill" href="digest.html">Market Pulse Digest</a>
      <a class="footer-pill" href="interviews.html">12-Track Interviews</a>
      <a class="footer-pill" href="exports/all_market_summary.json">JSON Summary</a>
    </div>
  </footer>
</main>

<script type="application/json" id="comp-benchmark-data">{embedded_json}</script>
<script>
(function () {{
  "use strict";

  const dataEl = document.getElementById("comp-benchmark-data");
  if (!dataEl) return;
  const DATA = JSON.parse(dataEl.textContent || "{{}}");
  const ALL_POSTINGS = Array.isArray(DATA.postings) ? DATA.postings : [];
  const TRACKS = Array.isArray(DATA.tracks) ? DATA.tracks : [];
  const TRACK_BY_ID = Object.create(null);
  TRACKS.forEach(function (t) {{ TRACK_BY_ID[t.id] = t; }});

  const trackSelect = document.getElementById("trackSelect");
  const senioritySelect = document.getElementById("senioritySelect");
  const workModeSelect = document.getElementById("workModeSelect");
  const offerInput = document.getElementById("offerInput");
  const resetBtn = document.getElementById("resetBtn");
  const printBtn = document.getElementById("printBtn");
  const tableSearch = document.getElementById("tableSearch");

  const sliceSummary = document.getElementById("sliceSummary");
  const basisNote = document.getElementById("basisNote");
  const kpiGrid = document.getElementById("kpiGrid");
  const distScaleNote = document.getElementById("distScaleNote");
  const distBarStage = document.getElementById("distBarStage");
  const histWrap = document.getElementById("histWrap");
  const counterBox = document.getElementById("counterBox");
  const leversGrid = document.getElementById("leversGrid");
  const tableCountLabel = document.getElementById("tableCountLabel");
  const postingsTbody = document.getElementById("postingsTbody");

  let sortKey = "md";
  let sortDir = "desc";

  function escapeHtml(str) {{
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function fmtUsd(val) {{
    if (val == null || !isFinite(val)) return "N/A";
    return "$" + Math.round(val).toLocaleString("en-US");
  }}

  function fmtK(val) {{
    if (val == null || !isFinite(val)) return "N/A";
    const k = val / 1000;
    return "$" + (Math.abs(k - Math.round(k)) < 0.05 ? Math.round(k) : k.toFixed(1)) + "k";
  }}

  function roundTo1000(val) {{
    return Math.round(val / 1000) * 1000;
  }}

  function roundTo500(val) {{
    return Math.round(val / 500) * 500;
  }}

  function quantile(sortedArr, p) {{
    const n = sortedArr.length;
    if (!n) return 0;
    if (n === 1) return sortedArr[0];
    const idx = (n - 1) * p;
    const lo = Math.floor(idx);
    const hi = Math.ceil(idx);
    if (lo === hi) return sortedArr[lo];
    const frac = idx - lo;
    return Math.round(sortedArr[lo] + (sortedArr[hi] - sortedArr[lo]) * frac);
  }}

  function piecewisePercentile(offer, p25, median, p75) {{
    const loSpan = Math.max(median - p25, 5000);
    const hiSpan = Math.max(p75 - median, 5000);
    const p05 = Math.max(25000, p25 - Math.round(loSpan * 1.25));
    const p95 = p75 + Math.round(hiSpan * 1.25);
    let pct = 50;
    if (offer <= p05) {{
      const floor = Math.max(15000, Math.floor(p05 * 0.65));
      if (offer <= floor) return 0;
      pct = 5.0 * (offer - floor) / Math.max(p05 - floor, 1);
    }} else if (offer <= p25) {{
      pct = 5.0 + 20.0 * (offer - p05) / Math.max(p25 - p05, 1);
    }} else if (offer <= median) {{
      pct = 25.0 + 25.0 * (offer - p25) / Math.max(median - p25, 1);
    }} else if (offer <= p75) {{
      pct = 50.0 + 25.0 * (offer - median) / Math.max(p75 - median, 1);
    }} else if (offer <= p95) {{
      pct = 75.0 + 20.0 * (offer - p75) / Math.max(p95 - p75, 1);
    }} else {{
      const ceil = p95 + hiSpan;
      if (offer >= ceil) return 100;
      pct = 95.0 + 5.0 * (offer - p95) / Math.max(ceil - p95, 1);
    }}
    return Math.max(0, Math.min(100, Math.round(pct)));
  }}

  function empiricalPercentile(offer, sortedMids) {{
    const n = sortedMids.length;
    if (!n) return 50;
    let below = 0;
    let equal = 0;
    for (let i = 0; i < n; i++) {{
      if (sortedMids[i] < offer) below += 1;
      else if (sortedMids[i] === offer) equal += 1;
    }}
    const raw = ((below + 0.5 * equal) / n) * 100;
    return Math.max(0, Math.min(100, Math.round(raw)));
  }}

  function classifyVerdict(offer, p25, median, p75, p90) {{
    if (offer < p25) return "Below P25";
    if (offer < median) return "P25–Median";
    if (offer <= p75) return "Median–P75";
    if (offer <= p90) return "Top Quartile (P75–P90)";
    return "Top Decile (Above P90)";
  }}

  function computeCounterBand(offer, p25, median, p75, p90) {{
    let lo, hi, rationale;
    if (offer < p25) {{
      lo = roundTo1000(p25);
      hi = roundTo1000(median);
      rationale = "Offer sits below P25 for this slice. Anchor counter-offer inside the P25–Median market band using comparable disclosed ranges below.";
    }} else if (offer < median) {{
      lo = roundTo1000(median);
      hi = roundTo1000(Math.max(median + 10000, p75));
      rationale = "Offer is inside the lower half of the IQR. Counter toward Median–P75 by citing verified production ownership and track-specific levers.";
    }} else if (offer < p75) {{
      lo = roundTo1000(Math.max(offer * 1.05, median + 8000));
      hi = roundTo1000(Math.max(p75, lo + 10000));
      rationale = "Offer is above Median. A targeted 5%–10% base lift toward P75 (or sign-on cash if base band is capped) is supported by upper-quartile postings.";
    }} else {{
      lo = roundTo1000(Math.max(offer * 1.04, p75));
      hi = roundTo1000(Math.max(p90, offer * 1.09));
      if (hi <= lo) hi = lo + 10000;
      rationale = "Offer is already top-quartile (at or above P75). Focus negotiation on P90 base ceiling, sign-on bonus, or RSU/equity refreshers.";
    }}
    return {{ lo: lo, hi: hi, rationale: rationale }};
  }}

  function getFilteredPostings() {{
    const track = trackSelect.value;
    const sen = senioritySelect.value;
    const wm = workModeSelect.value;
    return ALL_POSTINGS.filter(function (p) {{
      if (track !== "All" && p.f !== track) return false;
      if (sen !== "All" && p.s !== sen) return false;
      if (wm !== "All" && p.w !== wm) return false;
      return true;
    }});
  }}

  function computeBenchmark(filtered) {{
    const track = trackSelect.value;
    const sen = senioritySelect.value;
    const wm = workModeSelect.value;
    const n = filtered.length;

    if (n >= 4) {{
      const mids = filtered.map(function (p) {{ return p.md; }}).sort(function (a, b) {{ return a - b; }});
      const p25 = quantile(mids, 0.25);
      const median = quantile(mids, 0.50);
      const p75 = quantile(mids, 0.75);
      const p90 = quantile(mids, 0.90);
      return {{
        basis: "observed",
        n: n,
        mids: mids,
        min: mids[0],
        max: mids[mids.length - 1],
        p25: p25,
        median: median,
        p75: p75,
        p90: p90,
        note: "Observed directly from " + n + " live USD-disclosed postings matching your selected filters."
      }};
    }}

    // Calibrated fallback when N < 4 (mirrors src/all_market_ai_jobs/comp.py)
    const multMap = DATA.seniority_multipliers || {{}};
    const mult = sen !== "All" && multMap[sen] ? multMap[sen] : 1.0;
    const trackObj = track !== "All" ? TRACK_BY_ID[track] : null;
    const baseRef = trackObj ? trackObj.calibrated_senior_median : (DATA.overall_median_usd || 195000);
    const median = roundTo500(baseRef * mult);
    const p25 = roundTo500(median * 0.82);
    const p75 = roundTo500(median * 1.18);
    const p90 = roundTo500(median * 1.34);
    const mids = filtered.map(function (p) {{ return p.md; }}).sort(function (a, b) {{ return a - b; }});
    const filterDesc = [
      track === "All" ? "All Tracks" : track,
      sen === "All" ? "All Seniority" : sen,
      wm === "All" ? "All Work Modes" : wm
    ].join(" · ");

    return {{
      basis: "calibrated",
      n: n,
      mids: mids,
      min: Math.min(p25 - 25000, mids.length ? mids[0] : p25 - 25000),
      max: Math.max(p90 + 25000, mids.length ? mids[mids.length - 1] : p90 + 25000),
      p25: p25,
      median: median,
      p75: p75,
      p90: p90,
      note: "Small-sample fallback: " + n + " live USD posting" + (n === 1 ? "" : "s") +
        " matched (" + filterDesc + "). Showing corpus-calibrated anchors (" + mult.toFixed(2) + "x seniority factor) to avoid small-sample noise."
    }};
  }}

  function renderDistributionBar(bench, offer, pct) {{
    const scaleMin = Math.max(25000, Math.min(bench.min, bench.p25 - 15000, offer ? offer - 10000 : bench.min));
    const scaleMax = Math.max(bench.max, bench.p90 + 15000, offer ? offer + 10000 : bench.max);
    const span = Math.max(scaleMax - scaleMin, 10000);

    function pos(val) {{
      const pctPos = ((val - scaleMin) / span) * 100;
      return Math.max(1, Math.min(99, pctPos)).toFixed(2) + "%";
    }}

    const iqrLeft = ((bench.p25 - scaleMin) / span) * 100;
    const iqrWidth = Math.max(2, ((bench.p75 - bench.p25) / span) * 100);
    const upperLeft = ((bench.p75 - scaleMin) / span) * 100;
    const upperWidth = Math.max(1.5, ((bench.p90 - bench.p75) / span) * 100);

    distScaleNote.textContent = "Scale: " + fmtK(scaleMin) + " – " + fmtK(scaleMax) + " base midpoint";

    let pinHtml = "";
    if (offer && isFinite(offer)) {{
      pinHtml =
        '<div class="offer-pin" style="left:' + pos(offer) + ';">' +
          '<div class="offer-pin-tag">Offer ' + fmtK(offer) + ' &middot; P' + pct + '</div>' +
          '<div class="offer-pin-stem"></div>' +
          '<div class="offer-pin-dot"></div>' +
        '</div>';
    }}

    distBarStage.innerHTML =
      '<div class="bar-track">' +
        '<div class="bar-iqr" style="left:' + Math.max(0, iqrLeft).toFixed(2) + '%;width:' + Math.min(100, iqrWidth).toFixed(2) + '%;"></div>' +
        '<div class="bar-upper" style="left:' + Math.max(0, upperLeft).toFixed(2) + '%;width:' + Math.min(100, upperWidth).toFixed(2) + '%;"></div>' +
        '<div class="bar-tick" style="left:' + pos(bench.p25) + ';"><div class="bar-tick-label">P25<br>' + fmtK(bench.p25) + '</div></div>' +
        '<div class="bar-tick median" style="left:' + pos(bench.median) + ';"><div class="bar-tick-label">Median<br>' + fmtK(bench.median) + '</div></div>' +
        '<div class="bar-tick" style="left:' + pos(bench.p75) + ';"><div class="bar-tick-label">P75<br>' + fmtK(bench.p75) + '</div></div>' +
        '<div class="bar-tick" style="left:' + pos(bench.p90) + ';"><div class="bar-tick-label">P90<br>' + fmtK(bench.p90) + '</div></div>' +
        pinHtml +
      '</div>';
  }}

  function renderHistogram(bench, offer) {{
    if (!bench.mids.length) {{
      histWrap.innerHTML =
        '<div class="hist-title">Observed Posting Distribution</div>' +
        '<div class="panel-sub">No live USD postings match this exact filter combination. Broaden Seniority or Work Mode to inspect live salary clusters.</div>';
      return;
    }}

    const lo = Math.floor(bench.mids[0] / 25000) * 25000;
    const hi = Math.ceil(bench.mids[bench.mids.length - 1] / 25000) * 25000;
    const range = Math.max(hi - lo, 25000);
    const binSize = range > 300000 ? 75000 : (range > 175000 ? 50000 : 25000);
    const bins = [];
    for (let start = lo; start < hi; start += binSize) {{
      bins.push({{ start: start, end: start + binSize, count: 0 }});
    }}
    if (!bins.length) {{
      bins.push({{ start: lo, end: lo + binSize, count: 0 }});
    }}

    bench.mids.forEach(function (m) {{
      let idx = Math.floor((m - lo) / binSize);
      if (idx < 0) idx = 0;
      if (idx >= bins.length) idx = bins.length - 1;
      bins[idx].count += 1;
    }});

    let maxCount = 1;
    bins.forEach(function (b) {{ if (b.count > maxCount) maxCount = b.count; }});

    const rowsHtml = bins.map(function (b, idx) {{
      const widthPct = Math.round((b.count / maxCount) * 100);
      const inBin = offer && isFinite(offer) && (
        (offer >= b.start && offer < b.end) ||
        (idx === bins.length - 1 && offer >= b.start && offer <= b.end)
      );
      return (
        '<div class="hist-row' + (inBin ? ' has-offer' : '') + '">' +
          '<div class="hist-label">' + fmtK(b.start) + '–' + fmtK(b.end) + '</div>' +
          '<div class="hist-bar-bg"><div class="hist-bar-fill" style="width:' + widthPct + '%;"></div></div>' +
          '<div class="hist-count">' + b.count + '</div>' +
        '</div>'
      );
    }}).join("");

    histWrap.innerHTML =
      '<div class="hist-title">Live Posting Midpoint Clusters (N = ' + bench.mids.length + ') &middot; Rust Bar = Your Offer Bin</div>' +
      '<div class="hist-rows">' + rowsHtml + '</div>';
  }}

  function renderTable(filtered) {{
    const q = (tableSearch.value || "").trim().toLowerCase();
    let rows = filtered;
    if (q) {{
      rows = filtered.filter(function (p) {{
        return (
          p.c.toLowerCase().indexOf(q) !== -1 ||
          p.t.toLowerCase().indexOf(q) !== -1 ||
          p.l.toLowerCase().indexOf(q) !== -1 ||
          p.f.toLowerCase().indexOf(q) !== -1
        );
      }});
    }}

    const sorted = rows.slice().sort(function (a, b) {{
      const av = a[sortKey];
      const bv = b[sortKey];
      let cmp = 0;
      if (typeof av === "number" && typeof bv === "number") {{
        cmp = av - bv;
      }} else {{
        cmp = String(av || "").localeCompare(String(bv || ""), undefined, {{ sensitivity: "base" }});
      }}
      return sortDir === "asc" ? cmp : -cmp;
    }});

    tableCountLabel.textContent = sorted.length + " posting" + (sorted.length === 1 ? "" : "s") +
      (q ? " matching search" : " in active slice");

    // Update sort indicators
    document.querySelectorAll("th[data-sort]").forEach(function (th) {{
      const ind = th.querySelector(".sort-ind");
      if (!ind) return;
      if (th.getAttribute("data-sort") === sortKey) {{
        ind.textContent = sortDir === "asc" ? "▲" : "▼";
      }} else {{
        ind.textContent = "";
      }}
    }});

    if (!sorted.length) {{
      postingsTbody.innerHTML =
        '<tr><td colspan="8" class="empty-state">No live USD-disclosed postings match the current filters.</td></tr>';
      return;
    }}

    postingsTbody.innerHTML = sorted.map(function (p) {{
      const bandText = p.mn === p.mx ? fmtUsd(p.mn) : (fmtUsd(p.mn) + " – " + fmtUsd(p.mx));
      const linkCell = p.u
        ? '<a class="ext-link" href="' + escapeHtml(p.u) + '" target="_blank" rel="noopener noreferrer">View &nearr;</a>'
        : '<span class="panel-sub">&mdash;</span>';
      return (
        '<tr>' +
          '<td><strong>' + escapeHtml(p.c) + '</strong></td>' +
          '<td>' + escapeHtml(p.t) + (p.l ? '<div class="panel-sub">' + escapeHtml(p.l) + '</div>' : '') + '</td>' +
          '<td><span class="track-tag">' + escapeHtml(p.f) + '</span></td>' +
          '<td>' + escapeHtml(p.s) + '</td>' +
          '<td><span class="mode-tag">' + escapeHtml(p.w) + '</span></td>' +
          '<td class="num">' + bandText + '</td>' +
          '<td class="num"><strong>' + fmtUsd(p.md) + '</strong></td>' +
          '<td>' + linkCell + '</td>' +
        '</tr>'
      );
    }}).join("");
  }}

  function renderAll() {{
    const filtered = getFilteredPostings();
    const bench = computeBenchmark(filtered);
    const rawOffer = parseInt(offerInput.value, 10);
    const offer = isFinite(rawOffer) && rawOffer > 0 ? rawOffer : null;

    const pct = offer !== null
      ? (bench.basis === "observed"
          ? empiricalPercentile(offer, bench.mids)
          : piecewisePercentile(offer, bench.p25, bench.median, bench.p75))
      : null;

    const deltaUsd = offer !== null ? offer - bench.median : null;
    const deltaPct = offer !== null ? ((deltaUsd / Math.max(bench.median, 1)) * 100) : null;
    const verdict = offer !== null ? classifyVerdict(offer, bench.p25, bench.median, bench.p75, bench.p90) : "Enter Base Offer";

    sliceSummary.textContent = "N = " + bench.n + " live USD postings (" +
      (bench.basis === "observed" ? "observed slice" : "calibrated fallback") + ")";

    basisNote.innerHTML = "<strong>Basis:</strong> " + escapeHtml(bench.note);

    const deltaStr = deltaUsd !== null
      ? ((deltaUsd >= 0 ? "+" : "-") + fmtUsd(Math.abs(deltaUsd)) + " (" + (deltaPct >= 0 ? "+" : "") + deltaPct.toFixed(1) + "% vs. Median)")
      : "Enter a USD base offer above";

    kpiGrid.innerHTML =
      '<div class="kpi-card highlight">' +
        '<div class="kpi-label">Offer Percentile</div>' +
        '<div class="kpi-value">' + (pct !== null ? "P" + pct : "&mdash;") + '</div>' +
        '<div class="kpi-sub">' + escapeHtml(deltaStr) + '</div>' +
      '</div>' +
      '<div class="kpi-card">' +
        '<div class="kpi-label">Sample Size (N)</div>' +
        '<div class="kpi-value">' + bench.n + '</div>' +
        '<div class="kpi-sub">of ' + ALL_POSTINGS.length + ' live USD bands</div>' +
      '</div>' +
      '<div class="kpi-card">' +
        '<div class="kpi-label">P25 Base Midpoint</div>' +
        '<div class="kpi-value">' + fmtUsd(bench.p25) + '</div>' +
        '<div class="kpi-sub">25th percentile</div>' +
      '</div>' +
      '<div class="kpi-card">' +
        '<div class="kpi-label">Median (P50)</div>' +
        '<div class="kpi-value">' + fmtUsd(bench.median) + '</div>' +
        '<div class="kpi-sub">50th percentile</div>' +
      '</div>' +
      '<div class="kpi-card">' +
        '<div class="kpi-label">P75 Base Midpoint</div>' +
        '<div class="kpi-value">' + fmtUsd(bench.p75) + '</div>' +
        '<div class="kpi-sub">75th percentile</div>' +
      '</div>' +
      '<div class="kpi-card">' +
        '<div class="kpi-label">P90 Base Midpoint</div>' +
        '<div class="kpi-value">' + fmtUsd(bench.p90) + '</div>' +
        '<div class="kpi-sub">90th percentile</div>' +
      '</div>';

    renderDistributionBar(bench, offer, pct);
    renderHistogram(bench, offer);

    if (offer !== null) {{
      const counter = computeCounterBand(offer, bench.p25, bench.median, bench.p75, bench.p90);
      counterBox.innerHTML =
        '<div class="counter-left">' +
          '<div class="counter-eyebrow">Suggested Negotiation Counter-Band (Base USD)</div>' +
          '<div class="counter-band">' + fmtUsd(counter.lo) + ' &ndash; ' + fmtUsd(counter.hi) + '</div>' +
          '<p class="counter-rationale">' + escapeHtml(counter.rationale) + '</p>' +
        '</div>' +
        '<span class="verdict-badge">' + escapeHtml(verdict) + '</span>';
    }} else {{
      counterBox.innerHTML =
        '<div class="counter-left">' +
          '<div class="counter-eyebrow">Suggested Negotiation Counter-Band</div>' +
          '<div class="counter-band">' + fmtUsd(bench.median) + ' &ndash; ' + fmtUsd(bench.p75) + '</div>' +
          '<p class="counter-rationale">Enter your base salary offer above to compute a tailored percentile rank and counter-band.</p>' +
        '</div>' +
        '<span class="verdict-badge">Target IQR</span>';
    }}

    const track = trackSelect.value;
    const levers = (track !== "All" && TRACK_BY_ID[track] && TRACK_BY_ID[track].levers)
      ? TRACK_BY_ID[track].levers
      : (DATA.all_tracks_levers || []);

    leversGrid.innerHTML = levers.map(function (lv) {{
      return (
        '<div class="lever-card">' +
          '<span class="lever-signal">' + escapeHtml(lv.signal) + '</span>' +
          '<h3 class="lever-title">' + escapeHtml(lv.title) + '</h3>' +
          '<p class="lever-body">' + escapeHtml(lv.rationale) + '</p>' +
        '</div>'
      );
    }}).join("");

    // Update active quick-offer chip
    document.querySelectorAll(".chip-btn[data-offer]").forEach(function (btn) {{
      const val = parseInt(btn.getAttribute("data-offer"), 10);
      btn.classList.toggle("active", offer === val);
    }});

    renderTable(filtered);
  }}

  trackSelect.addEventListener("change", renderAll);
  senioritySelect.addEventListener("change", renderAll);
  workModeSelect.addEventListener("change", renderAll);
  offerInput.addEventListener("input", renderAll);
  tableSearch.addEventListener("input", function () {{ renderTable(getFilteredPostings()); }});

  document.querySelectorAll(".chip-btn[data-offer]").forEach(function (btn) {{
    btn.addEventListener("click", function () {{
      offerInput.value = btn.getAttribute("data-offer");
      renderAll();
    }});
  }});

  resetBtn.addEventListener("click", function () {{
    trackSelect.value = "All";
    senioritySelect.value = "All";
    workModeSelect.value = "All";
    offerInput.value = "200000";
    tableSearch.value = "";
    sortKey = "md";
    sortDir = "desc";
    renderAll();
  }});

  document.querySelectorAll("th[data-sort]").forEach(function (th) {{
    th.addEventListener("click", function () {{
      const key = th.getAttribute("data-sort");
      if (sortKey === key) {{
        sortDir = sortDir === "asc" ? "desc" : "asc";
      }} else {{
        sortKey = key;
        sortDir = (key === "md" || key === "mn") ? "desc" : "asc";
      }}
      renderTable(getFilteredPostings());
    }});
  }});

  if (printBtn) {{
    printBtn.addEventListener("click", function () {{ window.print(); }});
  }}

  // Support optional URL hash like #JF05
  const hashTrack = (window.location.hash || "").replace(/^#/, "").toUpperCase();
  if (hashTrack && TRACK_BY_ID[hashTrack]) {{
    trackSelect.value = hashTrack;
  }}

  renderAll();
}})();
</script>
</body>
</html>
"""


def build_comp_benchmark_page(
    db_path: Path = DEFAULT_DB,
    analytics_path: Path = DEFAULT_ANALYTICS,
    out_path: Path = DEFAULT_OUT,
) -> Path:
    postings, total_postings = load_usd_postings_from_sqlite(db_path)
    analytics = (
        json.loads(analytics_path.read_text(encoding="utf-8"))
        if analytics_path.is_file()
        else {}
    )
    html_text = render_comp_benchmark_html(postings, total_postings, analytics)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(html_text)
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build zero-CDN Signal Desk Compensation & Offer Benchmark Calculator HTML."
    )
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to SQLite database")
    parser.add_argument("--analytics", type=Path, default=DEFAULT_ANALYTICS, help="Path to analytics JSON")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output HTML path")
    args = parser.parse_args(argv)

    if not args.db.is_file():
        print(f"Error: SQLite database not found: {args.db}", file=sys.stderr)
        return 2

    out = build_comp_benchmark_page(args.db, args.analytics, args.out)
    print(f"Wrote {out} ({out.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
