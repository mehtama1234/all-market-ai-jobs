"""Build zero-CDN Signal Desk interactive Multi-Offer Total-Comp & Counter-Offer Negotiation Planner.

Reads all live USD-disclosed salary bands from data/all_market_ai_jobs.sqlite,
computes exact P25, Median (P50), P75, P90, and N per job family (JF01-JF12)
and overall, and emits a self-contained docs/negotiation.html page.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import sqlite3
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.comp import (
    FAMILY_CANONICAL,
    NEGOTIATION_LEVERS_BY_FAMILY,
    OPEN_MARKET_FAMILY_CALIBRATION,
    normalize_job_family,
)

DEFAULT_DB = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
DEFAULT_ANALYTICS = REPO_ROOT / "data" / "all_market_analytics.json"
DEFAULT_OUT = REPO_ROOT / "docs" / "negotiation.html"

TECHNICAL_TRACK_IDS: tuple[str, ...] = tuple(f"JF{i:02d}" for i in range(1, 13))


def linear_quantile(sorted_vals: list[int], q: float) -> int:
    """Compute linear-interpolated quantile on a non-empty sorted list of ints."""
    n = len(sorted_vals)
    if n == 0:
        return 0
    if n == 1:
        return int(sorted_vals[0])
    pos = (n - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return int(sorted_vals[lo])
    frac = pos - lo
    return int(round(sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])))


def summarize_distribution(mids: list[int]) -> dict[str, Any]:
    """Compute exact P25, Median (P50), P75, P90, Min, Max, and N for sorted midpoints."""
    ordered = sorted(int(v) for v in mids)
    n = len(ordered)
    if n == 0:
        return {
            "n": 0,
            "min": None,
            "p25": None,
            "median": None,
            "p75": None,
            "p90": None,
            "max": None,
            "mids": [],
        }
    return {
        "n": n,
        "min": ordered[0],
        "p25": linear_quantile(ordered, 0.25),
        "median": linear_quantile(ordered, 0.50),
        "p75": linear_quantile(ordered, 0.75),
        "p90": linear_quantile(ordered, 0.90),
        "max": ordered[-1],
        "mids": ordered,
    }


def load_usd_distributions_from_sqlite(db_path: Path) -> dict[str, Any]:
    """Load all valid USD salary midpoints by JF01-JF12 and overall from SQLite."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        total_postings = int(conn.execute("SELECT COUNT(*) FROM job_postings").fetchone()[0])
        rows = conn.execute(
            """
            SELECT
                company_name, job_family, salary_min, salary_max, salary_currency
            FROM job_postings
            WHERE UPPER(COALESCE(salary_currency, '')) = 'USD'
              AND (salary_min IS NOT NULL OR salary_max IS NOT NULL)
            """
        ).fetchall()
    finally:
        conn.close()

    by_track: dict[str, list[int]] = {fid: [] for fid in TECHNICAL_TRACK_IDS}
    all_mids: list[int] = []
    usd_companies: set[str] = set()

    for row in rows:
        sal_min = row["salary_min"]
        sal_max = row["salary_max"]
        lo = int(sal_min if sal_min is not None else sal_max)
        hi = int(sal_max if sal_max is not None else sal_min)
        if lo > hi:
            lo, hi = hi, lo
        if not (25_000 <= lo <= hi <= 950_000):
            continue
        mid = (lo + hi) // 2
        fid, _ = normalize_job_family(str(row["job_family"] or ""))
        all_mids.append(mid)
        comp_name = str(row["company_name"] or "").strip()
        if comp_name:
            usd_companies.add(comp_name)
        if fid in by_track:
            by_track[fid].append(mid)

    overall = summarize_distribution(all_mids)
    tracks: list[dict[str, Any]] = []
    for fid in TECHNICAL_TRACK_IDS:
        stats = summarize_distribution(by_track[fid])
        levers = NEGOTIATION_LEVERS_BY_FAMILY.get(fid, [])
        tracks.append(
            {
                "id": fid,
                "label": FAMILY_CANONICAL[fid],
                "short_label": FAMILY_CANONICAL[fid].split(" · ", 1)[1],
                "n": stats["n"],
                "min": stats["min"],
                "p25": stats["p25"],
                "median": stats["median"],
                "p75": stats["p75"],
                "p90": stats["p90"],
                "max": stats["max"],
                "mids": stats["mids"],
                "calibrated_senior_median": int(OPEN_MARKET_FAMILY_CALIBRATION.get(fid, 195_000)),
                "top_lever": levers[0]["title"] if levers else "Quantified production reliability & scope ownership",
            }
        )

    return {
        "total_postings": total_postings,
        "usd_bands_count": len(all_mids),
        "usd_companies_count": len(usd_companies),
        "overall": overall,
        "tracks": tracks,
    }


def _safe_json_for_html(payload: Any) -> str:
    """Serialize JSON safely for embedding inside a <script type='application/json'> tag."""
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _fmt_usd(val: int | None) -> str:
    if val is None:
        return "—"
    return f"${val:,}"


def render_negotiation_html(
    dist: dict[str, Any],
    analytics: dict[str, Any],
) -> str:
    """Render the self-contained, zero-CDN Signal Desk Multi-Offer Negotiation Planner."""
    generated_at = str(analytics.get("generated_at_utc") or "").strip()
    snapshot_date = generated_at[:10] if len(generated_at) >= 10 else "current snapshot"
    overall = dist["overall"]
    tracks = dist["tracks"]
    usd_n = int(dist["usd_bands_count"])
    total_postings = int(dist["total_postings"])
    usd_companies = int(dist["usd_companies_count"])

    payload = {
        "schema": "all_market_ai_jobs.negotiation_planner.v1",
        "snapshot_date": snapshot_date,
        "total_postings": total_postings,
        "usd_bands_count": usd_n,
        "usd_companies_count": usd_companies,
        "overall": overall,
        "tracks": tracks,
    }
    embedded_json = _safe_json_for_html(payload)

    # Pre-render static reference table rows for instant paint and no-JS readability.
    table_rows_html: list[str] = []
    for t in tracks:
        if t["n"] > 0:
            n_cell = f'<strong>{t["n"]}</strong>'
            p25_cell = _fmt_usd(t["p25"])
            med_cell = f'<strong>{_fmt_usd(t["median"])}</strong>'
            p75_cell = _fmt_usd(t["p75"])
            p90_cell = _fmt_usd(t["p90"])
            basis_cell = '<span class="pill">Live SQLite</span>'
        else:
            n_cell = "0"
            p25_cell = "—"
            med_cell = "—"
            p75_cell = "—"
            p90_cell = "—"
            basis_cell = '<span class="pill pill-muted">Overall Fallback</span>'
        table_rows_html.append(
            f"<tr>"
            f'<td class="mono">{html.escape(t["id"])}</td>'
            f'<td>{html.escape(t["short_label"])}</td>'
            f'<td class="num mono">{n_cell}</td>'
            f'<td class="num mono">{p25_cell}</td>'
            f'<td class="num mono">{med_cell}</td>'
            f'<td class="num mono">{p75_cell}</td>'
            f'<td class="num mono">{p90_cell}</td>'
            f"<td>{basis_cell}</td>"
            f"</tr>"
        )
    table_rows_html.append(
        f'<tr class="row-overall">'
        f'<td class="mono">ALL</td>'
        f"<td><strong>All Tracks Combined (JF01&ndash;JF12)</strong></td>"
        f'<td class="num mono"><strong>{overall["n"]}</strong></td>'
        f'<td class="num mono"><strong>{_fmt_usd(overall["p25"])}</strong></td>'
        f'<td class="num mono"><strong>{_fmt_usd(overall["median"])}</strong></td>'
        f'<td class="num mono"><strong>{_fmt_usd(overall["p75"])}</strong></td>'
        f'<td class="num mono"><strong>{_fmt_usd(overall["p90"])}</strong></td>'
        f'<td><span class="pill pill-rust">Corpus Baseline</span></td>'
        f"</tr>"
    )
    ref_table_body = "\n".join(table_rows_html)

    track_select_options = "\n".join(
        f'<option value="{html.escape(t["id"])}">{html.escape(t["label"])} (n={t["n"]})</option>'
        for t in tracks
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Signal Desk &middot; Multi-Offer Total-Comp &amp; Counter-Offer Negotiation Planner</title>
<meta name="description" content="Zero-CDN Signal Desk interactive Multi-Offer Total-Comp Comparator and Data-Backed Counter-Offer Email Generator calibrated against {usd_n:,} live USD salary bands across {total_postings:,} AI job postings.">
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
  max-width: 1220px;
  margin: 0 auto;
  padding: 0 22px;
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
  gap: 16px;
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
  font-size: 12px;
  color: var(--ink-muted);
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
  border-radius: 5px;
  border: 1px solid transparent;
  transition: background 0.12s ease, color 0.12s ease, border-color 0.12s ease;
}}

.nav-link:hover {{
  color: var(--ink);
  background: var(--card);
  border-color: var(--rule);
  text-decoration: none;
}}

.nav-link.active {{
  background: var(--ink);
  color: var(--paper);
  border-color: var(--ink);
}}

/* Masthead */
.masthead {{
  padding: 30px 0 20px;
  border-bottom: 1px solid var(--rule);
}}

.eyebrow {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--rust);
  margin-bottom: 8px;
}}

.masthead h1 {{
  font-family: var(--font-serif);
  font-size: clamp(26px, 3.6vw, 38px);
  line-height: 1.15;
  margin: 0 0 10px;
  color: var(--ink);
  letter-spacing: -0.01em;
}}

.lede {{
  max-width: 860px;
  margin: 0;
  color: var(--ink-muted);
  font-size: 15.5px;
}}

.kpi-strip {{
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-top: 20px;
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
  margin-bottom: 4px;
}}

.kpi-value {{
  font-family: var(--font-serif);
  font-size: 24px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.2;
}}

.kpi-value.accent {{
  color: var(--rust);
}}

.kpi-sub {{
  font-size: 12px;
  color: var(--ink-muted);
  margin-top: 3px;
}}

/* Section headers */
.section {{
  padding: 26px 0 8px;
}}

.section-head {{
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--rule);
  padding-bottom: 8px;
}}

.section-head h2 {{
  font-family: var(--font-serif);
  font-size: 22px;
  margin: 0;
  color: var(--ink);
}}

.section-meta {{
  font-size: 12.5px;
  color: var(--ink-muted);
}}

.toolbar {{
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
  font-family: var(--font-sans);
  font-size: 12.5px;
  font-weight: 600;
  padding: 7px 12px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink);
  cursor: pointer;
  transition: background 0.12s ease, border-color 0.12s ease, color 0.12s ease;
}}

.btn:hover {{
  background: var(--card-alt);
  border-color: var(--ink-muted);
}}

.btn-primary {{
  background: var(--rust);
  border-color: var(--rust);
  color: #faf6ee;
}}

.btn-primary:hover {{
  background: var(--rust-dark);
  border-color: var(--rust-dark);
}}

.btn-seg {{
  padding: 5px 10px;
  font-size: 12px;
}}

.btn-seg.active {{
  background: var(--ink);
  border-color: var(--ink);
  color: var(--paper);
}}

/* Offer cards grid */
.offers-grid {{
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}}

.offer-card {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 16px;
  box-shadow: var(--shadow);
  display: flex;
  flex-direction: column;
  gap: 12px;
  position: relative;
}}

.offer-card.is-leader {{
  border-color: var(--rust);
  box-shadow: 0 0 0 1px var(--rust-border), var(--shadow);
}}

.offer-card-head {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  border-bottom: 1px solid var(--rule);
  padding-bottom: 10px;
}}

.offer-slot {{
  display: inline-flex;
  align-items: center;
  gap: 8px;
}}

.slot-badge {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  padding: 3px 7px;
  border-radius: 4px;
  background: var(--ink);
  color: var(--paper);
  letter-spacing: 0.04em;
}}

.offer-card.is-leader .slot-badge {{
  background: var(--rust);
}}

.leader-tag {{
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--rust);
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  padding: 2px 7px;
  border-radius: 999px;
}}

.field-grid {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}}

.field {{
  display: flex;
  flex-direction: column;
  gap: 4px;
}}

.field.full {{
  grid-column: 1 / -1;
}}

.field label {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--ink-muted);
}}

.field input,
.field select {{
  width: 100%;
  padding: 8px 10px;
  border: 1px solid var(--rule-strong);
  border-radius: 6px;
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 13.5px;
}}

.field input[type="number"] {{
  font-family: var(--font-mono);
}}

.field input:focus,
.field select:focus {{
  outline: 2px solid var(--rust-border);
  border-color: var(--rust);
  background: #fffdf9;
}}

.offer-metrics {{
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 6px;
  padding: 12px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}}

.metric-box {{
  display: flex;
  flex-direction: column;
}}

.metric-label {{
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-faint);
}}

.metric-val {{
  font-family: var(--font-mono);
  font-size: 17px;
  font-weight: 700;
  color: var(--ink);
}}

.metric-val.rust {{
  color: var(--rust);
}}

.metric-sub {{
  font-size: 11.5px;
  color: var(--ink-muted);
}}

.pct-panel {{
  border-top: 1px dashed var(--rule-strong);
  padding-top: 10px;
}}

.pct-row {{
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}}

.pct-title {{
  font-size: 12px;
  font-weight: 600;
  color: var(--ink);
}}

.pct-badge {{
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--rust);
}}

.mini-dist-track {{
  position: relative;
  height: 10px;
  background: var(--card-alt);
  border: 1px solid var(--rule);
  border-radius: 999px;
  margin: 8px 0 6px;
}}

.mini-dist-iqr {{
  position: absolute;
  top: 0;
  bottom: 0;
  background: var(--stone-soft);
  border-left: 1px solid var(--ink-muted);
  border-right: 1px solid var(--ink-muted);
}}

.mini-dist-pin {{
  position: absolute;
  top: -3px;
  width: 6px;
  height: 14px;
  background: var(--rust);
  border-radius: 2px;
  transform: translateX(-50%);
}}

.pct-anchors {{
  display: flex;
  justify-content: space-between;
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--ink-faint);
}}

/* Stacked Horizontal Bar Chart */
.panel {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 18px 20px;
  box-shadow: var(--shadow);
}}

.legend {{
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
  font-size: 12.5px;
  color: var(--ink-muted);
  margin-bottom: 14px;
}}

.legend-item {{
  display: inline-flex;
  align-items: center;
  gap: 7px;
}}

.swatch {{
  width: 13px;
  height: 13px;
  border-radius: 3px;
  display: inline-block;
}}

.swatch-base {{ background: var(--ink); }}
.swatch-bonus {{ background: var(--stone); }}
.swatch-equity {{ background: var(--rust); }}

.bars-list {{
  display: flex;
  flex-direction: column;
  gap: 16px;
}}

.bar-row {{
  display: flex;
  flex-direction: column;
  gap: 6px;
}}

.bar-head {{
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}}

.bar-title {{
  font-weight: 700;
  color: var(--ink);
  font-size: 14px;
}}

.bar-meta {{
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-muted);
}}

.bar-total {{
  font-family: var(--font-mono);
  font-size: 15px;
  font-weight: 700;
  color: var(--ink);
}}

.stack-track {{
  width: 100%;
  height: 28px;
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 5px;
  overflow: hidden;
  display: flex;
}}

.stack-seg {{
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  transition: width 0.22s ease;
}}

.seg-base {{
  background: var(--ink);
  color: var(--paper);
}}

.seg-bonus {{
  background: var(--stone);
  color: var(--ink);
}}

.seg-equity {{
  background: var(--rust);
  color: #faf6ee;
}}

.bar-breakdown {{
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}}

/* Comparison Matrix Table */
.table-wrap {{
  overflow-x: auto;
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
}}

table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
}}

th, td {{
  padding: 10px 12px;
  text-align: left;
  border-bottom: 1px solid var(--rule);
}}

th {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-muted);
  background: var(--card-alt);
}}

tbody tr:last-child td {{
  border-bottom: none;
}}

tr.row-overall td {{
  background: var(--paper);
  border-top: 2px solid var(--rule-strong);
}}

.num {{
  text-align: right;
}}

.mono {{
  font-family: var(--font-mono);
}}

.pill {{
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 2px 7px;
  border-radius: 999px;
  background: var(--paper);
  border: 1px solid var(--rule-strong);
  color: var(--ink);
}}

.pill-muted {{
  color: var(--ink-faint);
  border-color: var(--rule);
}}

.pill-rust {{
  background: var(--rust-soft);
  border-color: var(--rust-border);
  color: var(--rust-dark);
}}

/* Counter-Offer Email Generator */
.email-layout {{
  display: grid;
  grid-template-columns: 340px 1fr;
  gap: 18px;
  align-items: start;
}}

.email-controls {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 16px;
  box-shadow: var(--shadow);
  display: flex;
  flex-direction: column;
  gap: 12px;
}}

.checkbox-row {{
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--ink);
  cursor: pointer;
}}

.checkbox-row input {{
  width: auto;
  accent-color: var(--rust);
}}

.email-preview-card {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 18px 20px;
  box-shadow: var(--shadow);
  display: flex;
  flex-direction: column;
  gap: 12px;
}}

.email-preview-head {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  border-bottom: 1px solid var(--rule);
  padding-bottom: 10px;
}}

.email-subject {{
  font-family: var(--font-mono);
  font-size: 12.5px;
  color: var(--ink);
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 5px;
  padding: 8px 10px;
}}

.email-body {{
  width: 100%;
  min-height: 290px;
  padding: 14px;
  border: 1px solid var(--rule-strong);
  border-radius: 6px;
  background: #fffdf9;
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 12.8px;
  line-height: 1.6;
  resize: vertical;
}}

.copy-status {{
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--rust);
  min-height: 18px;
}}

.citation-box {{
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  border-radius: 6px;
  padding: 10px 12px;
  font-size: 12.5px;
  color: var(--ink);
}}

/* Boundary Footer */
.boundary {{
  margin: 34px 0 42px;
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-left: 4px solid var(--rust);
  border-radius: var(--radius);
  padding: 18px 20px;
  box-shadow: var(--shadow);
}}

.boundary h2 {{
  font-family: var(--font-serif);
  font-size: 19px;
  margin: 0 0 8px;
  color: var(--ink);
}}

.boundary ul {{
  margin: 0;
  padding-left: 20px;
  color: var(--ink-muted);
}}

.boundary li {{
  margin-bottom: 6px;
}}

.footer-meta {{
  margin-top: 12px;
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

@media (max-width: 1020px) {{
  .offers-grid {{ grid-template-columns: 1fr; }}
  .email-layout {{ grid-template-columns: 1fr; }}
  .kpi-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}

@media (max-width: 560px) {{
  .kpi-strip {{ grid-template-columns: 1fr; }}
  .field-grid {{ grid-template-columns: 1fr; }}
}}
</style>
</head>
<body>

<header class="topbar">
  <div class="wrap topbar-inner">
    <div class="brand">
      <span class="brand-mark">SD</span>
      <span class="brand-name">Signal Desk</span>
      <span class="brand-sub">Offer Negotiation Planner</span>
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
      <a class="nav-link active" href="negotiation.html" aria-current="page">Negotiation Planner</a>
    </nav>
  </div>
</header>

<main class="wrap">
  <section class="masthead">
    <div class="eyebrow">Signal Desk Interactive Tool &middot; Snapshot {html.escape(snapshot_date)} &middot; Zero External CDNs</div>
    <h1>Multi-Offer Total-Comp &amp; Counter-Offer Negotiation Planner</h1>
    <p class="lede">
      Compare up to three competing AI offers side by side across Year-1 and annualized 4-year total compensation,
      calibrate each base salary against <strong>{usd_n:,} live USD-disclosed salary bands</strong> from
      <strong>{total_postings:,} open-market AI postings</strong> ({usd_companies:,} employers), and draft a
      data-backed counter-offer note citing verified track percentiles.
    </p>

    <div class="kpi-strip" aria-label="Live Corpus Compensation Summary">
      <div class="kpi-card">
        <div class="kpi-label">Live USD Salary Bands</div>
        <div class="kpi-value">{usd_n:,}</div>
        <div class="kpi-sub">Across {usd_companies:,} employers in SQLite</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Corpus Base Median (P50)</div>
        <div class="kpi-value">{_fmt_usd(overall["median"])}</div>
        <div class="kpi-sub">IQR: {_fmt_usd(overall["p25"])} &ndash; {_fmt_usd(overall["p75"])}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Top-Decile Base (P90)</div>
        <div class="kpi-value accent">{_fmt_usd(overall["p90"])}</div>
        <div class="kpi-sub">Range: {_fmt_usd(overall["min"])} &ndash; {_fmt_usd(overall["max"])}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Leading Offer (Ann. 4-Yr TC)</div>
        <div class="kpi-value accent" id="kpiLeaderVal">—</div>
        <div class="kpi-sub" id="kpiLeaderSub">Enter offers below to compare</div>
      </div>
    </div>
  </section>

  <!-- Section 1: Side-by-Side Offer Comparator -->
  <section class="section" id="comparator">
    <div class="section-head">
      <div>
        <h2>1. Side-by-Side Offer Comparator (Offer A vs. Offer B vs. Offer C)</h2>
        <div class="section-meta">Edits persist automatically in your browser&rsquo;s <code>localStorage</code>. Nothing leaves your machine.</div>
      </div>
      <div class="toolbar">
        <button type="button" class="btn" id="btnResetDefaults">Load Sample Offers</button>
        <button type="button" class="btn" id="btnClearOffers">Clear All</button>
      </div>
    </div>

    <div class="offers-grid" id="offersGrid">
      <!-- Offer A -->
      <article class="offer-card" data-slot="A" id="cardA">
        <div class="offer-card-head">
          <div class="offer-slot">
            <span class="slot-badge">OFFER A</span>
            <strong id="cardTitleA">Frontier AI Lab</strong>
          </div>
          <span class="leader-tag" id="leaderTagA" hidden>Top Ann. TC</span>
        </div>
        <div class="field-grid">
          <div class="field full">
            <label for="companyA">Company</label>
            <input id="companyA" type="text" data-slot="A" data-field="company" placeholder="e.g. Frontier AI Lab">
          </div>
          <div class="field full">
            <label for="trackA">Career Track (JF01&ndash;JF12)</label>
            <select id="trackA" data-slot="A" data-field="track">
              {track_select_options}
            </select>
          </div>
          <div class="field">
            <label for="baseA">Base Salary ($)</label>
            <input id="baseA" type="number" min="0" step="1000" data-slot="A" data-field="base">
          </div>
          <div class="field">
            <label for="bonusPctA">Target Bonus (%)</label>
            <input id="bonusPctA" type="number" min="0" max="200" step="1" data-slot="A" data-field="bonusPct">
          </div>
          <div class="field">
            <label for="equity4yrA">4-Yr Equity / RSU ($)</label>
            <input id="equity4yrA" type="number" min="0" step="5000" data-slot="A" data-field="equity4yr">
          </div>
          <div class="field">
            <label for="signOnA">Sign-On Bonus ($)</label>
            <input id="signOnA" type="number" min="0" step="1000" data-slot="A" data-field="signOn">
          </div>
          <div class="field full">
            <label for="workModeA">Work Mode</label>
            <select id="workModeA" data-slot="A" data-field="workMode">
              <option value="Remote">Remote</option>
              <option value="Hybrid">Hybrid</option>
              <option value="Onsite">Onsite</option>
            </select>
          </div>
        </div>
        <div class="offer-metrics">
          <div class="metric-box">
            <span class="metric-label">Year-1 Total Comp</span>
            <span class="metric-val" id="yr1A">—</span>
            <span class="metric-sub" id="yr1SubA">Base + Bonus + Yr1 Eq + Sign-On</span>
          </div>
          <div class="metric-box">
            <span class="metric-label">Annualized 4-Yr TC</span>
            <span class="metric-val rust" id="ann4A">—</span>
            <span class="metric-sub" id="ann4SubA">4-Yr Total: —</span>
          </div>
        </div>
        <div class="pct-panel" id="pctPanelA"></div>
      </article>

      <!-- Offer B -->
      <article class="offer-card" data-slot="B" id="cardB">
        <div class="offer-card-head">
          <div class="offer-slot">
            <span class="slot-badge">OFFER B</span>
            <strong id="cardTitleB">Cloud AI Platform</strong>
          </div>
          <span class="leader-tag" id="leaderTagB" hidden>Top Ann. TC</span>
        </div>
        <div class="field-grid">
          <div class="field full">
            <label for="companyB">Company</label>
            <input id="companyB" type="text" data-slot="B" data-field="company" placeholder="e.g. Cloud AI Platform">
          </div>
          <div class="field full">
            <label for="trackB">Career Track (JF01&ndash;JF12)</label>
            <select id="trackB" data-slot="B" data-field="track">
              {track_select_options}
            </select>
          </div>
          <div class="field">
            <label for="baseB">Base Salary ($)</label>
            <input id="baseB" type="number" min="0" step="1000" data-slot="B" data-field="base">
          </div>
          <div class="field">
            <label for="bonusPctB">Target Bonus (%)</label>
            <input id="bonusPctB" type="number" min="0" max="200" step="1" data-slot="B" data-field="bonusPct">
          </div>
          <div class="field">
            <label for="equity4yrB">4-Yr Equity / RSU ($)</label>
            <input id="equity4yrB" type="number" min="0" step="5000" data-slot="B" data-field="equity4yr">
          </div>
          <div class="field">
            <label for="signOnB">Sign-On Bonus ($)</label>
            <input id="signOnB" type="number" min="0" step="1000" data-slot="B" data-field="signOn">
          </div>
          <div class="field full">
            <label for="workModeB">Work Mode</label>
            <select id="workModeB" data-slot="B" data-field="workMode">
              <option value="Remote">Remote</option>
              <option value="Hybrid">Hybrid</option>
              <option value="Onsite">Onsite</option>
            </select>
          </div>
        </div>
        <div class="offer-metrics">
          <div class="metric-box">
            <span class="metric-label">Year-1 Total Comp</span>
            <span class="metric-val" id="yr1B">—</span>
            <span class="metric-sub" id="yr1SubB">Base + Bonus + Yr1 Eq + Sign-On</span>
          </div>
          <div class="metric-box">
            <span class="metric-label">Annualized 4-Yr TC</span>
            <span class="metric-val rust" id="ann4B">—</span>
            <span class="metric-sub" id="ann4SubB">4-Yr Total: —</span>
          </div>
        </div>
        <div class="pct-panel" id="pctPanelB"></div>
      </article>

      <!-- Offer C -->
      <article class="offer-card" data-slot="C" id="cardC">
        <div class="offer-card-head">
          <div class="offer-slot">
            <span class="slot-badge">OFFER C</span>
            <strong id="cardTitleC">Applied AI Series B</strong>
          </div>
          <span class="leader-tag" id="leaderTagC" hidden>Top Ann. TC</span>
        </div>
        <div class="field-grid">
          <div class="field full">
            <label for="companyC">Company</label>
            <input id="companyC" type="text" data-slot="C" data-field="company" placeholder="e.g. Applied AI Series B">
          </div>
          <div class="field full">
            <label for="trackC">Career Track (JF01&ndash;JF12)</label>
            <select id="trackC" data-slot="C" data-field="track">
              {track_select_options}
            </select>
          </div>
          <div class="field">
            <label for="baseC">Base Salary ($)</label>
            <input id="baseC" type="number" min="0" step="1000" data-slot="C" data-field="base">
          </div>
          <div class="field">
            <label for="bonusPctC">Target Bonus (%)</label>
            <input id="bonusPctC" type="number" min="0" max="200" step="1" data-slot="C" data-field="bonusPct">
          </div>
          <div class="field">
            <label for="equity4yrC">4-Yr Equity / RSU ($)</label>
            <input id="equity4yrC" type="number" min="0" step="5000" data-slot="C" data-field="equity4yr">
          </div>
          <div class="field">
            <label for="signOnC">Sign-On Bonus ($)</label>
            <input id="signOnC" type="number" min="0" step="1000" data-slot="C" data-field="signOn">
          </div>
          <div class="field full">
            <label for="workModeC">Work Mode</label>
            <select id="workModeC" data-slot="C" data-field="workMode">
              <option value="Remote">Remote</option>
              <option value="Hybrid">Hybrid</option>
              <option value="Onsite">Onsite</option>
            </select>
          </div>
        </div>
        <div class="offer-metrics">
          <div class="metric-box">
            <span class="metric-label">Year-1 Total Comp</span>
            <span class="metric-val" id="yr1C">—</span>
            <span class="metric-sub" id="yr1SubC">Base + Bonus + Yr1 Eq + Sign-On</span>
          </div>
          <div class="metric-box">
            <span class="metric-label">Annualized 4-Yr TC</span>
            <span class="metric-val rust" id="ann4C">—</span>
            <span class="metric-sub" id="ann4SubC">4-Yr Total: —</span>
          </div>
        </div>
        <div class="pct-panel" id="pctPanelC"></div>
      </article>
    </div>
  </section>

  <!-- Section 2: Pure-CSS Stacked Total-Comp Bars -->
  <section class="section" id="comp-bars">
    <div class="section-head">
      <div>
        <h2>2. Total-Comp Structure (Pure-CSS Stacked Bars)</h2>
        <div class="section-meta">Normalized to the highest active offer so cash vs. equity mix is immediately comparable.</div>
      </div>
      <div class="toolbar" role="group" aria-label="Bar chart horizon">
        <button type="button" class="btn btn-seg active" id="modeAnn4" data-mode="ann4">Annualized 4-Yr TC</button>
        <button type="button" class="btn btn-seg" id="modeYr1" data-mode="yr1">Year-1 Total Comp</button>
      </div>
    </div>

    <div class="panel">
      <div class="legend" aria-label="Compensation component legend">
        <span class="legend-item"><span class="swatch swatch-base"></span> Base Salary (Ink)</span>
        <span class="legend-item"><span class="swatch swatch-bonus"></span> Target Bonus + Sign-On (Warm Stone)</span>
        <span class="legend-item"><span class="swatch swatch-equity"></span> Annualized Equity / RSU (Rust)</span>
      </div>
      <div class="bars-list" id="stackedBars"></div>
    </div>
  </section>

  <!-- Section 3: Data-Backed Counter-Offer Email Generator -->
  <section class="section" id="counter-email">
    <div class="section-head">
      <div>
        <h2>3. Live Data-Backed Counter-Offer Email Generator</h2>
        <div class="section-meta">Cites exact live SQLite P50 / P75 / P90 figures and sample size N for the selected offer&rsquo;s track.</div>
      </div>
    </div>

    <div class="email-layout">
      <div class="email-controls">
        <div class="field">
          <label for="emailOfferSlot">Offer to Counter</label>
          <select id="emailOfferSlot">
            <option value="A">Offer A</option>
            <option value="B">Offer B</option>
            <option value="C">Offer C</option>
          </select>
        </div>
        <div class="field">
          <label for="emailAnchor">Market Target Anchor</label>
          <select id="emailAnchor">
            <option value="p75">Track P75 (Upper Quartile)</option>
            <option value="p90">Track P90 (Top Decile)</option>
            <option value="p50">Track P50 (Market Median)</option>
            <option value="custom">Custom Base Target ($)</option>
          </select>
        </div>
        <div class="field" id="customTargetWrap" hidden>
          <label for="emailCustomTarget">Custom Target Base ($)</label>
          <input id="emailCustomTarget" type="number" min="50000" step="2500" value="230000">
        </div>
        <div class="field">
          <label for="emailRecruiter">Recruiter / Hiring Manager Name</label>
          <input id="emailRecruiter" type="text" value="Alex" placeholder="e.g. Alex">
        </div>
        <div class="field">
          <label for="emailCandidate">Your Name</label>
          <input id="emailCandidate" type="text" value="[Your Name]" placeholder="Your Name">
        </div>
        <label class="checkbox-row">
          <input type="checkbox" id="emailCiteCompeting" checked>
          <span>Reference highest competing offer TC (if entered)</span>
        </label>
        <div class="citation-box" id="emailCitationBox">
          Live market figures will appear here.
        </div>
      </div>

      <div class="email-preview-card">
        <div class="email-preview-head">
          <div>
            <strong>Draft Counter-Offer Note</strong>
            <div class="copy-status" id="copyStatus" aria-live="polite"></div>
          </div>
          <button type="button" class="btn btn-primary" id="btnCopyEmail">Copy Email</button>
        </div>
        <div class="email-subject" id="emailSubject">Subject: ...</div>
        <textarea class="email-body" id="emailBody" aria-label="Counter-offer email draft"></textarea>
      </div>
    </div>
  </section>

  <!-- Section 4: Live Track USD Distribution Reference Table -->
  <section class="section" id="track-reference">
    <div class="section-head">
      <div>
        <h2>4. Live SQLite USD Base Distribution by Career Track (JF01&ndash;JF12)</h2>
        <div class="section-meta">Exact linear-interpolated percentiles computed directly from <code>data/all_market_ai_jobs.sqlite</code> ({usd_n:,} USD bands).</div>
      </div>
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>Career Track</th>
            <th class="num">N</th>
            <th class="num">P25 Base</th>
            <th class="num">Median (P50)</th>
            <th class="num">P75 Base</th>
            <th class="num">P90 Base</th>
            <th>Basis</th>
          </tr>
        </thead>
        <tbody>
          {ref_table_body}
        </tbody>
      </table>
    </div>
  </section>

  <!-- Explicit Boundary Footer -->
  <footer class="boundary" id="boundaries">
    <h2>What This Does Not Show</h2>
    <ul>
      <li><strong>Disclosed base bands exclude equity &amp; bonus valuations:</strong> All {usd_n:,} SQLite benchmarks reflect disclosed USD annual base salary midpoints from public job postings. Private-company equity valuations, 409A strike prices, dilution, RSU refreshers, and discretionary bonus multipliers are not disclosed in ATS postings and are entered manually by the user.</li>
      <li><strong>Tax, benefits, and liquidity risk are not modeled:</strong> Federal/state/local income tax brackets, AMT/ISO exercise costs, 401(k) matching, healthcare premiums, and the illiquidity discount of private-company stock vs. public RSUs are outside this calculator&rsquo;s scope.</li>
      <li><strong>Small-sample and zero-disclosure tracks:</strong> Tracks with fewer than 10 live USD disclosures carry wider sampling variance, and any track with <code>N = 0</code> live USD bands (such as JF07 in the current snapshot) falls back to the overall corpus distribution (<code>N = {overall["n"]}</code>) rather than fabricating track-specific postings.</li>
      <li><strong>Offer-level confidentiality &amp; local storage:</strong> All offer inputs are stored locally in your browser&rsquo;s <code>localStorage</code> and are never transmitted to any server.</li>
    </ul>
    <div class="footer-meta">
      <span>Signal Desk &middot; All-Market AI Jobs Census ({total_postings:,} postings &middot; {usd_n:,} USD bands)</span>
      <span>Snapshot: {html.escape(snapshot_date)} &middot; Zero External CDNs</span>
    </div>
  </footer>
</main>

<script id="negotiationData" type="application/json">{embedded_json}</script>
<script>
(function () {{
  "use strict";

  const STORAGE_KEY = "signal_desk_multi_offer_planner_v1";
  const rawEl = document.getElementById("negotiationData");
  const DATA = JSON.parse(rawEl ? rawEl.textContent : "{{}}");
  const TRACKS = DATA.tracks || [];
  const OVERALL = DATA.overall || {{ n: 0, min: 100000, p25: 165000, median: 200000, p75: 235000, p90: 275000, max: 350000, mids: [] }};
  const TRACK_BY_ID = {{}};
  for (let i = 0; i < TRACKS.length; i += 1) {{
    TRACK_BY_ID[TRACKS[i].id] = TRACKS[i];
  }}

  const DEFAULT_OFFERS = {{
    A: {{
      company: "Frontier AI Lab",
      track: "JF02",
      base: 225000,
      bonusPct: 15,
      equity4yr: 400000,
      signOn: 30000,
      workMode: "Hybrid"
    }},
    B: {{
      company: "Cloud AI Platform",
      track: "JF05",
      base: 205000,
      bonusPct: 20,
      equity4yr: 320000,
      signOn: 25000,
      workMode: "Remote"
    }},
    C: {{
      company: "Applied AI Series B",
      track: "JF03",
      base: 190000,
      bonusPct: 10,
      equity4yr: 240000,
      signOn: 15000,
      workMode: "Remote"
    }}
  }};

  const EMPTY_OFFERS = {{
    A: {{ company: "", track: "JF03", base: 0, bonusPct: 0, equity4yr: 0, signOn: 0, workMode: "Remote" }},
    B: {{ company: "", track: "JF05", base: 0, bonusPct: 0, equity4yr: 0, signOn: 0, workMode: "Hybrid" }},
    C: {{ company: "", track: "JF01", base: 0, bonusPct: 0, equity4yr: 0, signOn: 0, workMode: "Onsite" }}
  }};

  let barMode = "ann4";
  let offers = loadOffers();

  function cloneDefaults(template) {{
    return JSON.parse(JSON.stringify(template));
  }}

  function loadOffers() {{
    try {{
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved) {{
        const parsed = JSON.parse(saved);
        if (parsed && parsed.A && parsed.B && parsed.C) {{
          return parsed;
        }}
      }}
    }} catch (_err) {{
      // Ignore storage errors in restricted browsing modes.
    }}
    return cloneDefaults(DEFAULT_OFFERS);
  }}

  function saveOffers() {{
    try {{
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(offers));
    }} catch (_err) {{
      // Ignore storage quota or privacy mode errors.
    }}
  }}

  function num(val) {{
    const n = Number(val);
    return isFinite(n) && n >= 0 ? n : 0;
  }}

  function fmtUsd(val) {{
    if (val === null || val === undefined || !isFinite(val)) {{
      return "—";
    }}
    return "$" + Math.round(val).toLocaleString("en-US");
  }}

  function fmtK(val) {{
    if (val === null || val === undefined || !isFinite(val)) {{
      return "—";
    }}
    return "$" + Math.round(val / 1000) + "k";
  }}

  function escHtml(str) {{
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }}

  function getTrackDist(trackId) {{
    const t = TRACK_BY_ID[trackId];
    if (t && t.n > 0) {{
      return {{
        id: t.id,
        label: t.label,
        shortLabel: t.short_label,
        n: t.n,
        min: t.min,
        p25: t.p25,
        median: t.median,
        p75: t.p75,
        p90: t.p90,
        max: t.max,
        mids: t.mids || [],
        topLever: t.top_lever || "",
        isFallback: false
      }};
    }}
    return {{
      id: t ? t.id : "ALL",
      label: t ? t.label : "All Tracks",
      shortLabel: t ? t.short_label : "All Tracks",
      n: OVERALL.n,
      trackN: t ? t.n : 0,
      min: OVERALL.min,
      p25: OVERALL.p25,
      median: OVERALL.median,
      p75: OVERALL.p75,
      p90: OVERALL.p90,
      max: OVERALL.max,
      mids: OVERALL.mids || [],
      topLever: t ? t.top_lever : "",
      isFallback: true
    }};
  }}

  function empiricalPercentile(base, mids) {{
    if (!mids || mids.length === 0 || base <= 0) {{
      return null;
    }}
    let below = 0;
    let equal = 0;
    for (let i = 0; i < mids.length; i += 1) {{
      if (mids[i] < base) {{
        below += 1;
      }} else if (mids[i] === base) {{
        equal += 1;
      }}
    }}
    const raw = ((below + 0.5 * equal) / mids.length) * 100;
    return Math.max(1, Math.min(99, Math.round(raw)));
  }}

  function computeOffer(offer) {{
    const base = num(offer.base);
    const bonusPct = num(offer.bonusPct);
    const equity4yr = num(offer.equity4yr);
    const signOn = num(offer.signOn);
    const annualBonus = Math.round(base * (bonusPct / 100));
    const annualEquity = Math.round(equity4yr / 4);
    const signOnAnn = Math.round(signOn / 4);
    const yr1Total = base + annualBonus + annualEquity + signOn;
    const ann4Total = base + annualBonus + annualEquity + signOnAnn;
    const cum4Total = base * 4 + annualBonus * 4 + equity4yr + signOn;
    const dist = getTrackDist(offer.track);
    const pct = empiricalPercentile(base, dist.mids);
    return {{
      base: base,
      bonusPct: bonusPct,
      annualBonus: annualBonus,
      equity4yr: equity4yr,
      annualEquity: annualEquity,
      signOn: signOn,
      signOnAnn: signOnAnn,
      yr1Total: yr1Total,
      ann4Total: ann4Total,
      cum4Total: cum4Total,
      dist: dist,
      pct: pct
    }};
  }}

  function syncInputsFromState() {{
    const slots = ["A", "B", "C"];
    for (let i = 0; i < slots.length; i += 1) {{
      const s = slots[i];
      const o = offers[s];
      document.getElementById("company" + s).value = o.company || "";
      document.getElementById("track" + s).value = o.track || "JF03";
      document.getElementById("base" + s).value = o.base ? String(o.base) : "";
      document.getElementById("bonusPct" + s).value = o.bonusPct ? String(o.bonusPct) : "";
      document.getElementById("equity4yr" + s).value = o.equity4yr ? String(o.equity4yr) : "";
      document.getElementById("signOn" + s).value = o.signOn ? String(o.signOn) : "";
      document.getElementById("workMode" + s).value = o.workMode || "Remote";
    }}
  }}

  function renderPercentilePanel(slot, calc) {{
    const el = document.getElementById("pctPanel" + slot);
    const d = calc.dist;
    if (calc.base <= 0) {{
      el.innerHTML =
        '<div class="pct-row"><span class="pct-title">Base Market Percentile</span><span class="pct-badge">—</span></div>' +
        '<div class="metric-sub">Enter a base salary to rank against ' + escHtml(d.id) + " (n=" + d.n + ").</div>";
      return;
    }}

    const lo = Math.min(d.min, d.p25, calc.base);
    const hi = Math.max(d.max, d.p90, calc.base);
    const span = Math.max(hi - lo, 10000);
    const iqrLeft = Math.max(0, Math.min(100, ((d.p25 - lo) / span) * 100));
    const iqrWidth = Math.max(2, Math.min(100 - iqrLeft, ((d.p75 - d.p25) / span) * 100));
    const pinPos = Math.max(2, Math.min(98, ((calc.base - lo) / span) * 100));

    const basisNote = d.isFallback
      ? escHtml(d.id) + " has 0 live USD bands; using overall corpus (n=" + d.n + ")"
      : escHtml(d.id) + " live USD bands (n=" + d.n + ")";

    let bandLabel = "Median Range";
    if (calc.base < d.p25) {{
      bandLabel = "Below P25";
    }} else if (calc.base < d.median) {{
      bandLabel = "P25–P50";
    }} else if (calc.base < d.p75) {{
      bandLabel = "P50–P75";
    }} else if (calc.base < d.p90) {{
      bandLabel = "P75–P90";
    }} else {{
      bandLabel = "Top Decile (P90+)";
    }}

    el.innerHTML =
      '<div class="pct-row">' +
        '<span class="pct-title">Base Percentile &middot; ' + bandLabel + "</span>" +
        '<span class="pct-badge">P' + calc.pct + "</span>" +
      "</div>" +
      '<div class="mini-dist-track" aria-label="Base salary position relative to track IQR">' +
        '<div class="mini-dist-iqr" style="left:' + iqrLeft.toFixed(1) + "%;width:" + iqrWidth.toFixed(1) + '%;"></div>' +
        '<div class="mini-dist-pin" style="left:' + pinPos.toFixed(1) + '%;"></div>' +
      "</div>" +
      '<div class="pct-anchors">' +
        "<span>P25 " + fmtK(d.p25) + "</span>" +
        "<span>P50 " + fmtK(d.median) + "</span>" +
        "<span>P75 " + fmtK(d.p75) + "</span>" +
        "<span>P90 " + fmtK(d.p90) + "</span>" +
      "</div>" +
      '<div class="metric-sub" style="margin-top:4px;">' + basisNote + "</div>";
  }}

  function renderStackedBars(calcs) {{
    const container = document.getElementById("stackedBars");
    const slots = ["A", "B", "C"];
    let maxVal = 0;
    for (let i = 0; i < slots.length; i += 1) {{
      const c = calcs[slots[i]];
      const total = barMode === "yr1" ? c.yr1Total : c.ann4Total;
      if (total > maxVal) {{
        maxVal = total;
      }}
    }}

    if (maxVal <= 0) {{
      container.innerHTML = '<div class="metric-sub">Enter base, bonus, equity, or sign-on figures above to visualize total compensation.</div>';
      return;
    }}

    const rows = [];
    for (let i = 0; i < slots.length; i += 1) {{
      const s = slots[i];
      const o = offers[s];
      const c = calcs[s];
      const bonusPart = barMode === "yr1" ? (c.annualBonus + c.signOn) : (c.annualBonus + c.signOnAnn);
      const equityPart = c.annualEquity;
      const total = barMode === "yr1" ? c.yr1Total : c.ann4Total;

      const basePct = (c.base / maxVal) * 100;
      const bonusPct = (bonusPart / maxVal) * 100;
      const equityPct = (equityPart / maxVal) * 100;

      const label = (o.company && o.company.trim()) ? o.company.trim() : ("Offer " + s);
      const pctTag = c.pct !== null ? ("Base P" + c.pct) : "No Base";

      rows.push(
        '<div class="bar-row">' +
          '<div class="bar-head">' +
            '<div><span class="bar-title">Offer ' + s + ": " + escHtml(label) + "</span> " +
            '<span class="bar-meta">(' + escHtml(o.track) + " &middot; " + escHtml(o.workMode) + " &middot; " + pctTag + ")</span></div>" +
            '<div class="bar-total">' + fmtUsd(total) + (barMode === "yr1" ? " / yr1" : " / yr (4-yr avg)") + "</div>" +
          "</div>" +
          '<div class="stack-track" role="img" aria-label="Offer ' + s + ' compensation breakdown">' +
            '<div class="stack-seg seg-base" style="width:' + basePct.toFixed(2) + '%;">' + (basePct > 14 ? fmtK(c.base) : "") + "</div>" +
            '<div class="stack-seg seg-bonus" style="width:' + bonusPct.toFixed(2) + '%;">' + (bonusPct > 10 ? fmtK(bonusPart) : "") + "</div>" +
            '<div class="stack-seg seg-equity" style="width:' + equityPct.toFixed(2) + '%;">' + (equityPct > 12 ? fmtK(equityPart) : "") + "</div>" +
          "</div>" +
          '<div class="bar-breakdown">' +
            "<span>Base: <strong>" + fmtUsd(c.base) + "</strong></span>" +
            "<span>Bonus" + (barMode === "yr1" ? " + Sign-On" : " + Sign-On/4") + ": <strong>" + fmtUsd(bonusPart) + "</strong></span>" +
            "<span>Annual Equity: <strong>" + fmtUsd(equityPart) + "</strong></span>" +
            "<span>Yr-1 TC: " + fmtUsd(c.yr1Total) + "</span>" +
            "<span>Ann. 4-Yr TC: " + fmtUsd(c.ann4Total) + "</span>" +
          "</div>" +
        "</div>"
      );
    }}
    container.innerHTML = rows.join("");
  }}

  function renderCounterEmail(calcs) {{
    const slot = document.getElementById("emailOfferSlot").value || "A";
    const anchor = document.getElementById("emailAnchor").value || "p75";
    const customWrap = document.getElementById("customTargetWrap");
    customWrap.hidden = anchor !== "custom";

    const offer = offers[slot];
    const calc = calcs[slot];
    const dist = calc.dist;
    const company = (offer.company && offer.company.trim()) ? offer.company.trim() : ("Offer " + slot + " Team");
    const recruiter = (document.getElementById("emailRecruiter").value || "").trim() || "Hiring Team";
    const candidate = (document.getElementById("emailCandidate").value || "").trim() || "[Your Name]";
    const citeCompeting = document.getElementById("emailCiteCompeting").checked;

    let targetBase = dist.p75;
    let anchorLabel = "P75 (upper quartile)";
    if (anchor === "p90") {{
      targetBase = dist.p90;
      anchorLabel = "P90 (top decile)";
    }} else if (anchor === "p50") {{
      targetBase = dist.median;
      anchorLabel = "P50 (market median)";
    }} else if (anchor === "custom") {{
      targetBase = num(document.getElementById("emailCustomTarget").value) || dist.p75;
      anchorLabel = "target market band";
    }}

    if (calc.base > 0 && targetBase <= calc.base && anchor !== "custom") {{
      targetBase = Math.round((calc.base * 1.08) / 1000) * 1000;
      anchorLabel = anchorLabel + " + 8% uplift above current offer";
    }}

    // Find highest competing offer if requested.
    let bestOtherSlot = null;
    let bestOtherAnn = 0;
    const slots = ["A", "B", "C"];
    for (let i = 0; i < slots.length; i += 1) {{
      const s = slots[i];
      if (s === slot) {{
        continue;
      }}
      if (calcs[s].ann4Total > bestOtherAnn) {{
        bestOtherAnn = calcs[s].ann4Total;
        bestOtherSlot = s;
      }}
    }}

    const citationBox = document.getElementById("emailCitationBox");
    const basisDesc = dist.isFallback
      ? dist.id + " has 0 live USD postings; citing overall corpus (N=" + dist.n + ")"
      : dist.label + " (N=" + dist.n + " live USD postings)";
    citationBox.innerHTML =
      "<strong>Live Corpus Citation:</strong> " + escHtml(basisDesc) + "<br>" +
      "P50: <strong>" + fmtUsd(dist.median) + "</strong> &middot; " +
      "P75: <strong>" + fmtUsd(dist.p75) + "</strong> &middot; " +
      "P90: <strong>" + fmtUsd(dist.p90) + "</strong>";

    const subject = "Compensation Discussion — " + company + " (" + offer.track + " Offer)";
    document.getElementById("emailSubject").textContent = "Subject: " + subject;

    const currentLine = calc.base > 0
      ? "The current package (" + fmtUsd(calc.base) + " base, " + offer.bonusPct + "% target bonus, " +
        fmtUsd(calc.equity4yr) + " 4-year equity, and " + fmtUsd(calc.signOn) + " sign-on; " +
        fmtUsd(calc.ann4Total) + " annualized 4-year total comp) is a strong foundation."
      : "Thank you again for sharing the offer details and walking me through the team's roadmap.";

    const marketLine = dist.isFallback
      ? "Across the current open-market AI corpus (N=" + dist.n + " live USD-disclosed bands; " + dist.id +
        " currently has 0 public USD disclosures), base compensation benchmarks sit at " +
        fmtUsd(dist.median) + " (P50), " + fmtUsd(dist.p75) + " (P75), and " + fmtUsd(dist.p90) + " (P90)."
      : "In current open-market USD compensation benchmarks for " + dist.label + " (N=" + dist.n +
        " verified live postings), base bands sit at " + fmtUsd(dist.median) + " (P50), " +
        fmtUsd(dist.p75) + " (P75), and " + fmtUsd(dist.p90) + " (P90).";

    let competingLine = "";
    if (citeCompeting && bestOtherSlot && bestOtherAnn > 0) {{
      const otherCalc = calcs[bestOtherSlot];
      const delta = otherCalc.ann4Total - calc.ann4Total;
      if (delta > 0) {{
        competingLine =
          "\\n\\nI am also evaluating a competing " + offers[bestOtherSlot].workMode.toLowerCase() +
          " offer at " + fmtUsd(otherCalc.ann4Total) + " annualized total compensation (" +
          fmtUsd(otherCalc.base) + " base), which is " + fmtUsd(delta) +
          "/year ahead of the current package. " + company + " remains my top choice given the technical scope.";
      }} else {{
        competingLine =
          "\\n\\nI am comparing this alongside another late-stage offer (" + fmtUsd(otherCalc.ann4Total) +
          " annualized total comp), and " + company + " remains my preferred team.";
      }}
    }}

    const askDelta = calc.base > 0 ? Math.max(0, targetBase - calc.base) : 0;
    const askLine = askDelta > 0
      ? "Given my track record in " + dist.topLever.toLowerCase() +
        ", could we move the base salary from " + fmtUsd(calc.base) + " to " + fmtUsd(targetBase) +
        " (+" + fmtUsd(askDelta) + ", aligned with " + anchorLabel + ")" +
        (calc.signOn > 0 ? "—or bridge the gap via additional sign-on/equity?" : ", or bridge the gap via sign-on or equity?")
      : "Given my track record in " + dist.topLever.toLowerCase() +
        ", I would love to align the base salary at " + fmtUsd(targetBase) + " (" + anchorLabel + ").";

    const body =
      "Hi " + recruiter + ",\\n\\n" +
      "Thank you again for the offer to join " + company + " (" + offer.workMode + "). " +
      "I enjoyed meeting the team and am excited about the technical roadmap.\\n\\n" +
      currentLine + " " + marketLine + competingLine + "\\n\\n" +
      askLine + " If we can get close to that mark, I am ready to sign promptly and get started.\\n\\n" +
      "Happy to jump on a quick call today or tomorrow to discuss.\\n\\n" +
      "Best regards,\\n" +
      candidate;

    document.getElementById("emailBody").value = body;
  }}

  function renderAll() {{
    const slots = ["A", "B", "C"];
    const calcs = {{}};
    let leaderSlot = null;
    let leaderAnn4 = 0;

    for (let i = 0; i < slots.length; i += 1) {{
      const s = slots[i];
      calcs[s] = computeOffer(offers[s]);
      if (calcs[s].ann4Total > leaderAnn4) {{
        leaderAnn4 = calcs[s].ann4Total;
        leaderSlot = s;
      }}
    }}

    for (let i = 0; i < slots.length; i += 1) {{
      const s = slots[i];
      const o = offers[s];
      const c = calcs[s];
      const isLeader = leaderSlot === s && leaderAnn4 > 0;
      const card = document.getElementById("card" + s);
      card.classList.toggle("is-leader", isLeader);
      document.getElementById("leaderTag" + s).hidden = !isLeader;
      document.getElementById("cardTitle" + s).textContent = (o.company && o.company.trim()) ? o.company.trim() : ("Offer " + s);
      document.getElementById("yr1" + s).textContent = c.yr1Total > 0 ? fmtUsd(c.yr1Total) : "—";
      document.getElementById("yr1Sub" + s).textContent =
        "Bonus " + fmtK(c.annualBonus) + " · Eq " + fmtK(c.annualEquity) + " · Sign " + fmtK(c.signOn);
      document.getElementById("ann4" + s).textContent = c.ann4Total > 0 ? fmtUsd(c.ann4Total) : "—";
      document.getElementById("ann4Sub" + s).textContent = "4-Yr Cumulative: " + (c.cum4Total > 0 ? fmtUsd(c.cum4Total) : "—");
      renderPercentilePanel(s, c);

      // Keep email dropdown labels synced with company names.
      const opt = document.querySelector('#emailOfferSlot option[value="' + s + '"]');
      if (opt) {{
        const cname = (o.company && o.company.trim()) ? o.company.trim() : ("Offer " + s);
        opt.textContent = "Offer " + s + " — " + cname + " (" + o.track + ")";
      }}
    }}

    const kpiLeaderVal = document.getElementById("kpiLeaderVal");
    const kpiLeaderSub = document.getElementById("kpiLeaderSub");
    if (leaderSlot && leaderAnn4 > 0) {{
      const lo = offers[leaderSlot];
      const lc = calcs[leaderSlot];
      kpiLeaderVal.textContent = fmtUsd(lc.ann4Total);
      kpiLeaderSub.textContent =
        "Offer " + leaderSlot + " (" + ((lo.company && lo.company.trim()) || ("Offer " + leaderSlot)) +
        ") · Yr-1 " + fmtUsd(lc.yr1Total);
    }} else {{
      kpiLeaderVal.textContent = "—";
      kpiLeaderSub.textContent = "Enter offers below to compare";
    }}

    renderStackedBars(calcs);
    renderCounterEmail(calcs);
  }}

  // Bind offer input listeners
  const offerInputs = document.querySelectorAll("[data-slot][data-field]");
  for (let i = 0; i < offerInputs.length; i += 1) {{
    const el = offerInputs[i];
    const evtName = el.tagName === "SELECT" ? "change" : "input";
    el.addEventListener(evtName, function () {{
      const s = el.getAttribute("data-slot");
      const f = el.getAttribute("data-field");
      if (el.type === "number") {{
        offers[s][f] = num(el.value);
      }} else {{
        offers[s][f] = el.value;
      }}
      saveOffers();
      renderAll();
    }});
  }}

  // Mode toggle for stacked bars
  function setBarMode(mode) {{
    barMode = mode;
    document.getElementById("modeAnn4").classList.toggle("active", mode === "ann4");
    document.getElementById("modeYr1").classList.toggle("active", mode === "yr1");
    renderAll();
  }}
  document.getElementById("modeAnn4").addEventListener("click", function () {{ setBarMode("ann4"); }});
  document.getElementById("modeYr1").addEventListener("click", function () {{ setBarMode("yr1"); }});

  // Reset / Clear buttons
  document.getElementById("btnResetDefaults").addEventListener("click", function () {{
    offers = cloneDefaults(DEFAULT_OFFERS);
    saveOffers();
    syncInputsFromState();
    renderAll();
  }});

  document.getElementById("btnClearOffers").addEventListener("click", function () {{
    offers = cloneDefaults(EMPTY_OFFERS);
    saveOffers();
    syncInputsFromState();
    renderAll();
  }});

  // Email generator controls
  const emailControlIds = ["emailOfferSlot", "emailAnchor", "emailCustomTarget", "emailRecruiter", "emailCandidate", "emailCiteCompeting"];
  for (let i = 0; i < emailControlIds.length; i += 1) {{
    const ctrl = document.getElementById(emailControlIds[i]);
    const evt = (ctrl.tagName === "SELECT" || ctrl.type === "checkbox") ? "change" : "input";
    ctrl.addEventListener(evt, renderAll);
  }}

  // 1-click Copy Email button
  document.getElementById("btnCopyEmail").addEventListener("click", function () {{
    const subjectText = document.getElementById("emailSubject").textContent || "";
    const bodyText = document.getElementById("emailBody").value || "";
    const fullText = subjectText + "\\n\\n" + bodyText;
    const statusEl = document.getElementById("copyStatus");

    function showCopied() {{
      statusEl.textContent = "Copied subject + email draft to clipboard.";
      window.setTimeout(function () {{
        statusEl.textContent = "";
      }}, 3200);
    }}

    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(fullText).then(showCopied, function () {{
        fallbackCopy(fullText);
        showCopied();
      }});
    }} else {{
      fallbackCopy(fullText);
      showCopied();
    }}
  }});

  function fallbackCopy(text) {{
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "absolute";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    try {{
      document.execCommand("copy");
    }} catch (_err) {{
      // Ignore fallback copy failure.
    }}
    document.body.removeChild(ta);
  }}

  // Initial render
  syncInputsFromState();
  renderAll();
}})();
</script>
</body>
</html>
"""


def build_negotiation_page(
    db_path: Path = DEFAULT_DB,
    analytics_path: Path = DEFAULT_ANALYTICS,
    out_path: Path = DEFAULT_OUT,
) -> Path:
    """Build docs/negotiation.html from live SQLite USD salary bands."""
    if not db_path.is_file():
        raise FileNotFoundError(f"Missing SQLite database: {db_path}")
    analytics: dict[str, Any] = {}
    if analytics_path.is_file():
        analytics = json.loads(analytics_path.read_text(encoding="utf-8"))

    dist = load_usd_distributions_from_sqlite(db_path)
    html_out = render_negotiation_html(dist, analytics)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_out, encoding="utf-8", newline="\n")
    print(
        f"[OK] Wrote {out_path} ({len(html_out):,} bytes, "
        f"{dist['usd_bands_count']} live USD bands across {dist['total_postings']} postings)"
    )
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build zero-CDN Signal Desk Multi-Offer Total-Comp & Counter-Offer Negotiation Planner."
    )
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to SQLite database.")
    parser.add_argument("--analytics", type=Path, default=DEFAULT_ANALYTICS, help="Path to analytics JSON.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output HTML path.")
    args = parser.parse_args()
    build_negotiation_page(db_path=args.db, analytics_path=args.analytics, out_path=args.out)


if __name__ == "__main__":
    main()
