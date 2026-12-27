"""Generate deterministic Market Pulse & Delta Digest (Markdown + print-ready zero-CDN HTML)."""
from __future__ import annotations

import html
import json
import sqlite3
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
ANALYTICS_PATH = REPO_ROOT / "data" / "all_market_analytics.json"
TRENDS_PATH = REPO_ROOT / "data" / "trend_deltas.json"
DB_PATH = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
OUT_MD = REPO_ROOT / "reports" / "MARKET_PULSE_DIGEST.md"
OUT_HTML = REPO_ROOT / "docs" / "digest.html"


def _fmt_int(value: int | float | None) -> str:
    if value is None:
        return "n/a"
    return f"{int(round(value)):,}"


def _fmt_usd(value: int | float | None) -> str:
    if value is None:
        return "n/a"
    return f"${int(round(value)):,}"


def _fmt_signed_int(value: int | None) -> str:
    if value is None:
        return "n/a"
    if value > 0:
        return f"+{value:,}"
    return f"{value:,}"


def _fmt_signed_pct(value: float | None) -> str:
    if value is None:
        return ""
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.1f}%"


def _fmt_signed_usd(value: int | None) -> str:
    if value is None:
        return "n/a"
    if value > 0:
        return f"+${value:,}"
    if value < 0:
        return f"-${abs(value):,}"
    return "$0"


def _short_family(family: str) -> str:
    parts = (family or "").split("·", 1)
    return parts[0].strip() if parts else (family or "Unclassified")


def _safe_url(raw: str | None) -> str:
    url = (raw or "").strip()
    if url.startswith("http://") or url.startswith("https://"):
        return url
    return ""


def _md_escape(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ").replace("\r", " ").strip()


def load_top_usd_openings(db_path: Path, limit: int = 15) -> list[dict[str, Any]]:
    """Query top disclosed-USD AI job openings ordered deterministically by midpoint descending."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT
                company_name,
                title,
                job_family,
                region,
                work_mode,
                salary_min,
                salary_max,
                salary_currency,
                url
            FROM job_postings
            WHERE UPPER(COALESCE(salary_currency, '')) = 'USD'
              AND salary_min IS NOT NULL
              AND salary_max IS NOT NULL
            ORDER BY
                ((salary_min + salary_max) / 2.0) DESC,
                salary_max DESC,
                company_name COLLATE NOCASE ASC,
                title COLLATE NOCASE ASC,
                posting_hash ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    finally:
        conn.close()

    openings: list[dict[str, Any]] = []
    for row in rows:
        sal_min = int(row["salary_min"])
        sal_max = int(row["salary_max"])
        openings.append(
            {
                "company": (row["company_name"] or "").strip() or "Unknown",
                "title": (row["title"] or "").strip() or "AI Role",
                "job_family": (row["job_family"] or "").strip() or "Unclassified",
                "region": (row["region"] or "").strip() or "Unspecified",
                "work_mode": (row["work_mode"] or "").strip() or "Unspecified",
                "salary_min": sal_min,
                "salary_max": sal_max,
                "salary_midpoint": (sal_min + sal_max) // 2,
                "url": _safe_url(row["url"]),
            }
        )
    return openings


def _resolve_longitudinal(
    trends: dict[str, Any] | None,
    analytics: dict[str, Any],
) -> dict[str, Any]:
    generated = str(analytics.get("generated_at_utc") or "").strip()
    fallback_date = generated[:10] if len(generated) >= 10 else "unknown"
    if not trends:
        return {
            "snapshot_date": fallback_date,
            "previous_date": None,
            "snapshot_count": 1,
            "mode": "baseline_established",
            "cron_schedule": "Every Monday at 14:00 UTC (cron: 0 14 * * 1)",
            "deltas": {
                "postings_delta": 0,
                "postings_delta_pct": 0.0,
                "companies_delta": 0,
                "companies_delta_pct": 0.0,
                "median_usd_delta": 0,
                "fastest_rising_stacks": [],
                "fastest_rising_families": [],
                "new_top_companies": [],
            },
        }

    snap_count = int(trends.get("snapshot_count") or 0)
    raw_mode = str(trends.get("mode") or "baseline_established")
    is_delta = snap_count >= 2 or raw_mode in {"delta_computed", "delta_active"}
    mode = "delta_active" if is_delta else "baseline_established"
    deltas = dict(trends.get("deltas") or {})
    return {
        "snapshot_date": str(trends.get("latest_date") or fallback_date),
        "previous_date": trends.get("previous_date"),
        "snapshot_count": max(snap_count, 1),
        "mode": mode,
        "cron_schedule": str(trends.get("cron_schedule") or "Every Monday at 14:00 UTC (cron: 0 14 * * 1)"),
        "deltas": {
            "postings_delta": deltas.get("postings_delta", 0),
            "postings_delta_pct": deltas.get("postings_delta_pct"),
            "companies_delta": deltas.get("companies_delta", 0),
            "companies_delta_pct": deltas.get("companies_delta_pct"),
            "median_usd_delta": deltas.get("median_usd_delta"),
            "fastest_rising_stacks": list(deltas.get("fastest_rising_stacks") or []),
            "fastest_rising_families": list(deltas.get("fastest_rising_families") or []),
            "new_top_companies": list(deltas.get("new_top_companies") or []),
        },
    }


def _sorted_top(mapping: dict[str, Any], limit: int) -> list[tuple[str, int]]:
    items = [(str(k), int(v)) for k, v in (mapping or {}).items()]
    items.sort(key=lambda kv: (-kv[1], kv[0]))
    return items[:limit]


def render_digest_markdown(
    analytics: dict[str, Any],
    trends: dict[str, Any] | None,
    top_openings: list[dict[str, Any]],
) -> str:
    """Render concise, executive-ready Market Pulse Digest markdown."""
    cov = analytics.get("coverage") or {}
    sal = analytics.get("salary_summary") or {}
    longi = _resolve_longitudinal(trends, analytics)
    deltas = longi["deltas"]

    raw_scanned = int(cov.get("raw_items_scanned", 0))
    dedup_postings = int(cov.get("deduplicated_ai_postings", 0))
    unique_companies = int(cov.get("unique_companies_hiring_ai", 0))
    long_tail_pct = float(cov.get("long_tail_company_share_pct", 0.0))
    sources_ok = int(cov.get("sources_ok", 0))
    sources_audited = int(cov.get("sources_audited", 0))
    median_usd = sal.get("median_midpoint_usd")
    p25_usd = sal.get("p25_midpoint_usd")
    p75_usd = sal.get("p75_midpoint_usd")
    usd_count = int(sal.get("usd_postings_with_salary", 0))

    denom = max(dedup_postings, 1)
    top_families = _sorted_top(analytics.get("by_job_family") or {}, 6)
    top_stacks = _sorted_top(analytics.get("cloud_ai_stack_mentions") or {}, 8)
    top_verticals = _sorted_top(analytics.get("by_vertical") or {}, 5)

    lines: list[str] = [
        "# Signal Desk · All-Market AI Jobs — Market Pulse & Delta Digest",
        "",
        f"- **Snapshot Date:** `{longi['snapshot_date']}`",
        f"- **Longitudinal Mode:** `{longi['mode']}` ({longi['snapshot_count']} snapshot{'s' if longi['snapshot_count'] != 1 else ''} archived)",
        f"- **Source Coverage:** {sources_ok}/{sources_audited} open public job APIs healthy",
        f"- **Refresh Schedule:** {longi['cron_schedule']}",
        "",
        "## Longitudinal Velocity",
        "",
    ]

    if longi["mode"] == "delta_active":
        p_delta = deltas["postings_delta"]
        p_pct = _fmt_signed_pct(deltas["postings_delta_pct"])
        c_delta = deltas["companies_delta"]
        c_pct = _fmt_signed_pct(deltas["companies_delta_pct"])
        m_delta = deltas["median_usd_delta"]
        lines.extend(
            [
                f"Comparing `{longi['previous_date']}` to `{longi['snapshot_date']}` (`delta_active`):",
                "",
                "| Metric | Period Delta |",
                "| --- | ---: |",
                f"| Deduplicated AI Postings (`postings_delta`) | {_fmt_signed_int(p_delta)}{f' ({p_pct})' if p_pct else ''} |",
                f"| Unique Companies Hiring AI (`companies_delta`) | {_fmt_signed_int(c_delta)}{f' ({c_pct})' if c_pct else ''} |",
                f"| Median Disclosed Base USD (`median_usd_delta`) | {_fmt_signed_usd(m_delta)} |",
                "",
            ]
        )
        rising_stacks = deltas.get("fastest_rising_stacks") or []
        if rising_stacks:
            lines.extend(
                [
                    "### Fastest-Rising Stacks (`fastest_rising_stacks`)",
                    "",
                    "| Stack | Previous | Current | Delta | % Change |",
                    "| --- | ---: | ---: | ---: | ---: |",
                ]
            )
            for item in rising_stacks[:6]:
                pct_str = _fmt_signed_pct(item.get("delta_pct")) or "new"
                lines.append(
                    f"| {_md_escape(str(item.get('name', '')))} | {int(item.get('previous', 0)):,} | "
                    f"{int(item.get('current', 0)):,} | {_fmt_signed_int(int(item.get('delta', 0)))} | {pct_str} |"
                )
            lines.append("")
    else:
        lines.extend(
            [
                f"Baseline snapshot established on `{longi['snapshot_date']}` (`baseline_established`). "
                "Week-over-week deltas (`postings_delta`, `companies_delta`, `median_usd_delta`, and "
                "`fastest_rising_stacks`) activate automatically once at least 2 dated snapshots are archived.",
                "",
            ]
        )

    lines.extend(
        [
            "## Headline KPIs",
            "",
            "| Metric | Value | Notes |",
            "| --- | ---: | --- |",
            f"| Raw Items Scanned | {_fmt_int(raw_scanned)} | Total listings fetched across audited public feeds |",
            f"| Deduplicated AI Postings | {_fmt_int(dedup_postings)} | Cross-source deduplicated AI roles with full JD text |",
            f"| Unique Companies Hiring AI | {_fmt_int(unique_companies)} | Normalized employer entities |",
            f"| Long-Tail Company Share | {long_tail_pct:.1f}% | Employers with exactly 1 open AI role |",
            f"| Median Disclosed Base (USD) | {_fmt_usd(median_usd)} | P25 {_fmt_usd(p25_usd)} – P75 {_fmt_usd(p75_usd)} (n={usd_count} USD roles) |",
            "",
            "## Top 6 AI Job Families",
            "",
            "| # | Job Family | Postings | Share |",
            "| ---: | --- | ---: | ---: |",
        ]
    )
    for idx, (name, count) in enumerate(top_families, start=1):
        lines.append(f"| {idx} | {_md_escape(name)} | {count:,} | {100.0 * count / denom:.1f}% |")

    lines.extend(
        [
            "",
            "## Top 8 Cloud, AI & Agent Stacks",
            "",
            "| # | Stack / Capability | Mentions | Corpus Share |",
            "| ---: | --- | ---: | ---: |",
        ]
    )
    for idx, (name, count) in enumerate(top_stacks, start=1):
        lines.append(f"| {idx} | {_md_escape(name)} | {count:,} | {100.0 * count / denom:.1f}% |")

    lines.extend(
        [
            "",
            "## Top 5 Hiring Verticals",
            "",
            "| # | Vertical | Postings | Share |",
            "| ---: | --- | ---: | ---: |",
        ]
    )
    for idx, (name, count) in enumerate(top_verticals, start=1):
        lines.append(f"| {idx} | {_md_escape(name)} | {count:,} | {100.0 * count / denom:.1f}% |")

    lines.extend(
        [
            "",
            "## Top 15 Live Disclosed-Salary AI Openings",
            "",
            "| # | Company | Role Title | Family | Region | Disclosed USD Range |",
            "| ---: | --- | --- | --- | --- | ---: |",
        ]
    )
    for idx, job in enumerate(top_openings, start=1):
        title_esc = _md_escape(job["title"])
        title_cell = f"[{title_esc}]({job['url']})" if job["url"] else title_esc
        fam_short = _short_family(job["job_family"])
        sal_range = f"{_fmt_usd(job['salary_min'])}–{_fmt_usd(job['salary_max'])}"
        lines.append(
            f"| {idx} | {_md_escape(job['company'])} | {title_cell} | "
            f"`{fam_short}` | {_md_escape(job['region'])} | {sal_range} |"
        )

    lines.extend(
        [
            "",
            "## Open Data Feeds & Companion Views",
            "",
            "- **Full Deduplicated CSV:** [`docs/exports/all_market_ai_jobs.csv`](../docs/exports/all_market_ai_jobs.csv)",
            "- **Compact JSON Summary API:** [`docs/exports/all_market_summary.json`](../docs/exports/all_market_summary.json)",
            "- **Atom 1.0 Live Job Feed:** [`docs/exports/ai_jobs_feed.xml`](../docs/exports/ai_jobs_feed.xml)",
            "- **SHA-256 Feed Manifest:** [`docs/exports/feed_manifest.json`](../docs/exports/feed_manifest.json)",
            "- **Print-Ready HTML Digest:** [`docs/digest.html`](../docs/digest.html)",
            "- **Interactive 3-Way Web Atlas:** [`docs/index.html`](../docs/index.html)",
            "",
        ]
    )
    return "\n".join(lines)


def _render_bars_html(items: list[tuple[str, int]], denom: int, bar_class: str = "") -> str:
    max_val = max((cnt for _, cnt in items), default=1)
    rows: list[str] = []
    for name, count in items:
        width_pct = max(4.0, (100.0 * count / max(max_val, 1)))
        share_pct = 100.0 * count / max(denom, 1)
        rows.append(
            '<div class="bar-row">'
            '<div class="bar-label">'
            f'<span class="bar-name">{html.escape(name)}</span>'
            f'<span class="bar-val">{count:,} <span class="bar-pct">({share_pct:.1f}%)</span></span>'
            "</div>"
            '<div class="bar-track">'
            f'<div class="bar-fill {bar_class}" style="width:{width_pct:.1f}%"></div>'
            "</div>"
            "</div>"
        )
    return "\n".join(rows)


def _render_velocity_html(longi: dict[str, Any]) -> str:
    deltas = longi["deltas"]
    if longi["mode"] == "delta_active":
        p_delta = deltas["postings_delta"]
        p_pct = _fmt_signed_pct(deltas["postings_delta_pct"])
        c_delta = deltas["companies_delta"]
        c_pct = _fmt_signed_pct(deltas["companies_delta_pct"])
        m_delta = deltas["median_usd_delta"]

        rising_chips = ""
        rising = deltas.get("fastest_rising_stacks") or []
        if rising:
            chip_parts: list[str] = []
            for item in rising[:6]:
                pct_val = item.get("delta_pct")
                pct_suffix = f" ({_fmt_signed_pct(pct_val)})" if pct_val is not None else ""
                chip_parts.append(
                    '<span class="delta-chip">'
                    f"<strong>{html.escape(str(item.get('name', '')))}</strong> "
                    f"{_fmt_signed_int(int(item.get('delta', 0)))}{pct_suffix}"
                    "</span>"
                )
            rising_chips = (
                '<div class="rising-strip">'
                '<span class="rising-label">Fastest-Rising Stacks:</span>'
                f'<div class="rising-chips">{"".join(chip_parts)}</div>'
                "</div>"
            )

        return (
            '<section class="velocity-banner delta-active" aria-label="Longitudinal Velocity">'
            '<div class="vel-head">'
            '<span class="vel-badge active">DELTA ACTIVE</span>'
            f'<span class="vel-sub">Period comparison: <code>{html.escape(str(longi["previous_date"]))}</code> '
            f'&rarr; <code>{html.escape(str(longi["snapshot_date"]))}</code> '
            f'({longi["snapshot_count"]} archived snapshots)</span>'
            "</div>"
            '<div class="vel-grid">'
            '<div class="vel-card">'
            '<div class="vel-k">Postings Delta</div>'
            f'<div class="vel-v">{_fmt_signed_int(p_delta)}<span class="vel-pct">{f" ({p_pct})" if p_pct else ""}</span></div>'
            "</div>"
            '<div class="vel-card">'
            '<div class="vel-k">Companies Delta</div>'
            f'<div class="vel-v">{_fmt_signed_int(c_delta)}<span class="vel-pct">{f" ({c_pct})" if c_pct else ""}</span></div>'
            "</div>"
            '<div class="vel-card">'
            '<div class="vel-k">Median Base USD Delta</div>'
            f'<div class="vel-v">{_fmt_signed_usd(m_delta)}</div>'
            "</div>"
            "</div>"
            f"{rising_chips}"
            "</section>"
        )

    return (
        '<section class="velocity-banner baseline" aria-label="Longitudinal Velocity">'
        '<div class="vel-head">'
        '<span class="vel-badge">BASELINE ESTABLISHED</span>'
        f'<span class="vel-sub">Snapshot <code>{html.escape(str(longi["snapshot_date"]))}</code> archived '
        f'(1 snapshot on file) &middot; {html.escape(str(longi["cron_schedule"]))}</span>'
        "</div>"
        '<p class="vel-note">Longitudinal deltas (<code>postings_delta</code>, <code>companies_delta</code>, '
        "<code>median_usd_delta</code>, and <code>fastest_rising_stacks</code>) activate automatically on the "
        "next scheduled census snapshot.</p>"
        "</section>"
    )


def render_digest_html(
    analytics: dict[str, Any],
    trends: dict[str, Any] | None,
    top_openings: list[dict[str, Any]],
) -> str:
    """Render self-contained, zero-CDN, print-ready 2-page Signal Desk Market Pulse Digest HTML."""
    cov = analytics.get("coverage") or {}
    sal = analytics.get("salary_summary") or {}
    longi = _resolve_longitudinal(trends, analytics)

    raw_scanned = int(cov.get("raw_items_scanned", 0))
    dedup_postings = int(cov.get("deduplicated_ai_postings", 0))
    unique_companies = int(cov.get("unique_companies_hiring_ai", 0))
    long_tail_pct = float(cov.get("long_tail_company_share_pct", 0.0))
    sources_ok = int(cov.get("sources_ok", 0))
    sources_audited = int(cov.get("sources_audited", 0))
    median_usd = sal.get("median_midpoint_usd")
    p25_usd = sal.get("p25_midpoint_usd")
    p75_usd = sal.get("p75_midpoint_usd")
    usd_count = int(sal.get("usd_postings_with_salary", 0))

    denom = max(dedup_postings, 1)
    top_families = _sorted_top(analytics.get("by_job_family") or {}, 6)
    top_stacks = _sorted_top(analytics.get("cloud_ai_stack_mentions") or {}, 8)
    top_verticals = _sorted_top(analytics.get("by_vertical") or {}, 5)

    families_html = _render_bars_html(top_families, denom, "accent")
    stacks_html = _render_bars_html(top_stacks, denom, "accent-2")
    verticals_html = "\n".join(
        '<div class="vert-card">'
        f'<div class="vert-rank">#{idx}</div>'
        f'<div class="vert-name">{html.escape(name)}</div>'
        f'<div class="vert-num">{count:,} <span class="vert-pct">({100.0 * count / denom:.1f}%)</span></div>'
        "</div>"
        for idx, (name, count) in enumerate(top_verticals, start=1)
    )

    openings_rows: list[str] = []
    for idx, job in enumerate(top_openings, start=1):
        title_esc = html.escape(job["title"])
        if job["url"]:
            title_cell = (
                f'<a class="job-link" href="{html.escape(job["url"], quote=True)}" '
                f'target="_blank" rel="noopener noreferrer">{title_esc}</a>'
            )
        else:
            title_cell = f'<span class="job-link">{title_esc}</span>'
        fam_short = html.escape(_short_family(job["job_family"]))
        sal_range = f"{_fmt_usd(job['salary_min'])}&ndash;{_fmt_usd(job['salary_max'])}"
        openings_rows.append(
            "<tr>"
            f'<td class="num-cell">{idx}</td>'
            f'<td class="co-cell">{html.escape(job["company"])}</td>'
            f"<td>{title_cell}</td>"
            f'<td><span class="fam-pill">{fam_short}</span></td>'
            f'<td>{html.escape(job["region"])}</td>'
            f'<td class="sal-cell">{sal_range}</td>'
            "</tr>"
        )
    openings_tbody = "\n".join(openings_rows)
    velocity_html = _render_velocity_html(longi)

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Signal Desk · Market Pulse &amp; Delta Digest ({html.escape(longi["snapshot_date"])})</title>
<meta name="description" content="Print-ready Signal Desk Market Pulse and Longitudinal Delta Digest for the All-Market AI Jobs Census.">
<link rel="alternate" type="application/atom+xml" title="All-Market AI Jobs Live Feed (Atom 1.0)" href="exports/ai_jobs_feed.xml">
<style>
:root {{
  --bg: #f6f4ef;
  --surface: #ffffff;
  --surface-2: #efece4;
  --ink: #16181d;
  --ink-muted: #525966;
  --ink-faint: #78808f;
  --border: #dcd7cc;
  --border-strong: #bfb8a8;
  --accent: #0f4c5c;
  --accent-soft: #e3eff2;
  --accent-2: #b85028;
  --accent-2-soft: #f9eae3;
  --ok: #1f6f43;
  --ok-soft: #e4f3ea;
  --shadow: 0 1px 2px rgba(22, 24, 29, 0.05), 0 8px 24px rgba(22, 24, 29, 0.04);
  --radius: 10px;
  --font-serif: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "Times New Roman", serif;
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace;
}}

[data-theme="dark"] {{
  --bg: #0f1217;
  --surface: #171b22;
  --surface-2: #1f252f;
  --ink: #eceff4;
  --ink-muted: #a6b0bf;
  --ink-faint: #768193;
  --border: #2a313d;
  --border-strong: #3d4656;
  --accent: #56b4c9;
  --accent-soft: #162e36;
  --accent-2: #e3855d;
  --accent-2-soft: #332019;
  --ok: #5ec287;
  --ok-soft: #162d20;
  --shadow: 0 1px 2px rgba(0, 0, 0, 0.35), 0 10px 28px rgba(0, 0, 0, 0.25);
}}

*, *::before, *::after {{ box-sizing: border-box; }}
body {{
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 14.5px;
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
}}
a {{ color: var(--accent); text-decoration: none; }}
a:hover {{ text-decoration: underline; }}

.wrap {{ max-width: 1120px; margin: 0 auto; padding: 0 20px; }}

/* Top Action Bar */
.topbar {{
  position: sticky;
  top: 0;
  z-index: 40;
  background: color-mix(in srgb, var(--bg) 92%, transparent);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border);
}}
.topbar-inner {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  min-height: 56px;
  flex-wrap: wrap;
  padding: 8px 0;
}}
.brand {{
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 700;
}}
.brand-mark {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: var(--accent);
  color: #fff;
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
}}
[data-theme="dark"] .brand-mark {{ color: #0b1216; }}
.brand-sub {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  border-left: 1px solid var(--border-strong);
  padding-left: 10px;
}}
.top-actions {{
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}}
.back-link {{
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-muted);
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: var(--surface);
}}
.back-link:hover {{ color: var(--ink); border-color: var(--accent); text-decoration: none; }}
.btn-primary {{
  border: 1px solid var(--accent);
  background: var(--accent);
  color: #fff;
  border-radius: 8px;
  padding: 7px 14px;
  font-size: 12.5px;
  font-weight: 700;
  cursor: pointer;
  font-family: var(--font-sans);
}}
[data-theme="dark"] .btn-primary {{ color: #0b1216; }}
.btn-primary:hover {{ opacity: 0.92; }}
.theme-btn {{
  border: 1px solid var(--border-strong);
  background: var(--surface);
  color: var(--ink);
  border-radius: 999px;
  padding: 6px 12px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  font-family: var(--font-mono);
}}
.theme-btn:hover {{ border-color: var(--accent); }}

/* Masthead */
.digest-hero {{
  padding: 26px 0 18px;
  border-bottom: 2px solid var(--ink);
}}
.eyebrow {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: var(--accent);
  font-weight: 700;
  margin-bottom: 6px;
}}
h1 {{
  margin: 0 0 8px;
  font-family: var(--font-serif);
  font-size: clamp(24px, 3.4vw, 36px);
  line-height: 1.12;
  letter-spacing: -0.02em;
}}
.hero-meta {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}}
.meta-pill {{
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 3px 10px;
}}

/* Longitudinal Velocity Banner */
.velocity-banner {{
  margin-top: 16px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 4px solid var(--accent);
  border-radius: var(--radius);
  padding: 14px 16px;
  box-shadow: var(--shadow);
}}
.velocity-banner.delta-active {{ border-left-color: var(--ok); }}
.vel-head {{
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}}
.vel-badge {{
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  letter-spacing: 0.06em;
}}
.vel-badge.active {{ background: var(--ok-soft); color: var(--ok); }}
.vel-sub {{ font-size: 12.5px; color: var(--ink-muted); }}
.vel-note {{ margin: 0; font-size: 13px; color: var(--ink-muted); }}
.vel-grid {{
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-top: 10px;
}}
@media (max-width: 680px) {{ .vel-grid {{ grid-template-columns: 1fr; }} }}
.vel-card {{
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px;
}}
.vel-k {{
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
}}
.vel-v {{
  font-family: var(--font-mono);
  font-size: 19px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  margin-top: 2px;
}}
.vel-pct {{ font-size: 13px; color: var(--ink-muted); font-weight: 600; }}
.rising-strip {{
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--border);
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}}
.rising-label {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  color: var(--ink-muted);
}}
.rising-chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.delta-chip {{
  font-family: var(--font-mono);
  font-size: 11px;
  background: var(--ok-soft);
  color: var(--ok);
  border-radius: 999px;
  padding: 3px 9px;
}}

/* Headline KPI Strip */
.kpi-strip {{
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
  margin: 18px 0;
}}
@media (max-width: 900px) {{ .kpi-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
@media (max-width: 520px) {{ .kpi-strip {{ grid-template-columns: 1fr; }} }}
.kpi-box {{
  background: var(--surface);
  border: 1px solid var(--border);
  border-top: 3px solid var(--accent);
  border-radius: var(--radius);
  padding: 12px 14px;
  box-shadow: var(--shadow);
}}
.kpi-box.warm {{ border-top-color: var(--accent-2); }}
.kpi-label {{
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
}}
.kpi-val {{
  font-family: var(--font-mono);
  font-size: 22px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  margin: 4px 0 2px;
}}
.kpi-sub {{ font-size: 11.5px; color: var(--ink-faint); }}

/* Two-Column Panels */
.two-col {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 16px;
}}
@media (max-width: 820px) {{ .two-col {{ grid-template-columns: 1fr; }} }}

.panel {{
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
  box-shadow: var(--shadow);
}}
.panel-head {{
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--border);
  padding-bottom: 8px;
}}
.panel-title {{
  margin: 0;
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 700;
}}
.panel-sub {{
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-muted);
}}

/* Bars */
.bar-row {{ margin-bottom: 9px; }}
.bar-row:last-child {{ margin-bottom: 0; }}
.bar-label {{
  display: flex;
  justify-content: space-between;
  gap: 8px;
  font-size: 12.5px;
  margin-bottom: 3px;
}}
.bar-name {{ font-weight: 600; }}
.bar-val {{
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}}
.bar-pct {{ color: var(--ink-muted); font-weight: 400; }}
.bar-track {{
  height: 7px;
  background: var(--surface-2);
  border-radius: 999px;
  overflow: hidden;
}}
.bar-fill {{
  height: 100%;
  border-radius: 999px;
  background: var(--accent);
}}
.bar-fill.accent-2 {{ background: var(--accent-2); }}

/* Verticals Strip */
.vert-grid {{
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 10px;
}}
@media (max-width: 860px) {{ .vert-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
@media (max-width: 500px) {{ .vert-grid {{ grid-template-columns: 1fr; }} }}
.vert-card {{
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px;
}}
.vert-rank {{
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 700;
  color: var(--accent);
}}
.vert-name {{
  font-size: 12.5px;
  font-weight: 700;
  margin: 2px 0 4px;
}}
.vert-num {{
  font-family: var(--font-mono);
  font-size: 12.5px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}}
.vert-pct {{ color: var(--ink-muted); font-weight: 400; }}

/* Page 2: Top 15 Disclosed-Salary Table */
.page-two {{ margin-top: 20px; }}
.table-wrap {{
  overflow-x: auto;
  border: 1px solid var(--border);
  border-radius: 8px;
}}
table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 12.8px;
}}
th, td {{
  text-align: left;
  padding: 8px 10px;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
}}
th {{
  background: var(--surface-2);
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  white-space: nowrap;
}}
tbody tr:last-child td {{ border-bottom: none; }}
.num-cell {{
  font-family: var(--font-mono);
  color: var(--ink-faint);
  font-size: 11.5px;
  width: 28px;
}}
.co-cell {{ font-weight: 700; }}
.job-link {{ font-weight: 600; color: var(--accent); }}
.fam-pill {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  background: var(--accent-soft);
  color: var(--accent);
  padding: 2px 6px;
  border-radius: 4px;
  white-space: nowrap;
}}
.sal-cell {{
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
  text-align: right;
  font-variant-numeric: tabular-nums;
}}

/* Open Data Footer Strip */
.feeds-strip {{
  margin: 18px 0 32px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 14px 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}}
.feeds-title {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--ink-muted);
}}
.feeds-links {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-family: var(--font-mono);
  font-size: 12px;
}}
.feed-pill {{
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 4px 10px;
  font-weight: 600;
  color: var(--accent);
}}
.feed-pill:hover {{ border-color: var(--accent); text-decoration: none; }}

/* Print-Ready 2-Page PDF Stylesheet */
@page {{
  size: letter portrait;
  margin: 0.42in 0.45in;
}}
@media print {{
  :root, [data-theme="dark"] {{
    --bg: #ffffff;
    --surface: #ffffff;
    --surface-2: #f4f4f2;
    --ink: #111418;
    --ink-muted: #454c56;
    --ink-faint: #676f7a;
    --border: #d4d0c8;
    --border-strong: #b4afa4;
    --accent: #0f4c5c;
    --accent-soft: #e3eff2;
    --accent-2: #b85028;
    --ok: #1f6f43;
    --ok-soft: #e4f3ea;
    --shadow: none;
  }}
  body {{
    background: #ffffff !important;
    color: #111418 !important;
    font-size: 11px;
    line-height: 1.35;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}
  .no-print {{ display: none !important; }}
  .wrap {{ max-width: 100%; padding: 0; }}
  .digest-hero {{ padding: 0 0 10px; }}
  h1 {{ font-size: 22px; margin-bottom: 4px; }}
  .velocity-banner {{ margin-top: 10px; padding: 10px 12px; box-shadow: none; }}
  .kpi-strip {{ grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 8px; margin: 10px 0; }}
  .kpi-box {{ padding: 8px 10px; box-shadow: none; }}
  .kpi-val {{ font-size: 16px; }}
  .two-col {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 10px; }}
  .panel {{ padding: 10px 12px; box-shadow: none; break-inside: avoid; }}
  .panel-title {{ font-size: 13.5px; }}
  .bar-row {{ margin-bottom: 6px; }}
  .bar-label {{ font-size: 10.5px; }}
  .vert-grid {{ grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 6px; }}
  .vert-card {{ padding: 7px 8px; }}
  .page-two {{
    break-before: page;
    page-break-before: always;
    margin-top: 0;
  }}
  table {{ font-size: 10px; }}
  th, td {{ padding: 5px 7px; }}
  tr {{ break-inside: avoid; page-break-inside: avoid; }}
  .feeds-strip {{ margin: 12px 0 0; padding: 10px 12px; break-inside: avoid; }}
  a {{ color: #0f4c5c; text-decoration: none; }}
}}
</style>
</head>
<body>

<header class="topbar no-print">
  <div class="wrap topbar-inner">
    <div class="brand">
      <span class="brand-mark">SD</span>
      <span>Signal Desk</span>
      <span class="brand-sub">Market Pulse &amp; Delta Digest</span>
    </div>
    <div class="top-actions">
      <a class="back-link" href="index.html">&larr; Back to 3-Way Web Atlas</a>
      <button id="printBtn" class="btn-primary" type="button">Print / Save as PDF</button>
      <button id="themeToggle" class="theme-btn" type="button" aria-label="Toggle color theme">Theme: Light</button>
    </div>
  </div>
</header>

<main class="wrap">
  <section class="digest-hero">
    <div class="eyebrow">Signal Desk &middot; Executive Market Pulse &amp; Longitudinal Delta Digest</div>
    <h1>All-Market AI Jobs Census — Market Pulse</h1>
    <div class="hero-meta">
      <span class="meta-pill">Snapshot: {html.escape(longi["snapshot_date"])}</span>
      <span class="meta-pill">Mode: {html.escape(longi["mode"])}</span>
      <span class="meta-pill">Sources Audited: {sources_ok}/{sources_audited} OK</span>
      <span class="meta-pill">Zero External CDNs &middot; 2-Page Print Ready</span>
    </div>
  </section>

  {velocity_html}

  <section class="kpi-strip" aria-label="Headline KPIs">
    <div class="kpi-box">
      <div class="kpi-label">Raw Items Scanned</div>
      <div class="kpi-val">{_fmt_int(raw_scanned)}</div>
      <div class="kpi-sub">Public job API listings</div>
    </div>
    <div class="kpi-box">
      <div class="kpi-label">Deduplicated AI Roles</div>
      <div class="kpi-val">{_fmt_int(dedup_postings)}</div>
      <div class="kpi-sub">100% full JD text verified</div>
    </div>
    <div class="kpi-box">
      <div class="kpi-label">Unique Companies</div>
      <div class="kpi-val">{_fmt_int(unique_companies)}</div>
      <div class="kpi-sub">Normalized hiring employers</div>
    </div>
    <div class="kpi-box warm">
      <div class="kpi-label">Long-Tail Share</div>
      <div class="kpi-val">{long_tail_pct:.1f}%</div>
      <div class="kpi-sub">Employers with 1 open AI role</div>
    </div>
    <div class="kpi-box warm">
      <div class="kpi-label">Median Base (USD)</div>
      <div class="kpi-val">{_fmt_usd(median_usd)}</div>
      <div class="kpi-sub">P25 {_fmt_usd(p25_usd)} &ndash; P75 {_fmt_usd(p75_usd)} (n={usd_count})</div>
    </div>
  </section>

  <section class="two-col" aria-label="Job Families and Cloud AI Stacks">
    <div class="panel">
      <div class="panel-head">
        <h2 class="panel-title">Top 6 AI Job Families</h2>
        <span class="panel-sub">% of {dedup_postings:,} postings</span>
      </div>
      {families_html}
    </div>
    <div class="panel">
      <div class="panel-head">
        <h2 class="panel-title">Top 8 Cloud, AI &amp; Agent Stacks</h2>
        <span class="panel-sub">JD mention share</span>
      </div>
      {stacks_html}
    </div>
  </section>

  <section class="panel" aria-label="Top 5 Hiring Verticals">
    <div class="panel-head">
      <h2 class="panel-title">Top 5 Hiring Verticals</h2>
      <span class="panel-sub">Industry distribution across deduplicated AI roles</span>
    </div>
    <div class="vert-grid">
      {verticals_html}
    </div>
  </section>

  <section class="panel page-two" aria-label="Top 15 Live Disclosed-Salary AI Openings">
    <div class="panel-head">
      <h2 class="panel-title">Top 15 Live Disclosed-Salary AI Openings (USD)</h2>
      <span class="panel-sub">Sorted by disclosed USD midpoint descending</span>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th>Company</th>
            <th>Role Title</th>
            <th>Family</th>
            <th>Region</th>
            <th style="text-align:right">USD Range</th>
          </tr>
        </thead>
        <tbody>
          {openings_tbody}
        </tbody>
      </table>
    </div>
  </section>

  <footer class="feeds-strip" aria-label="Open Data Feeds">
    <div>
      <div class="feeds-title">Open Data Feeds &amp; Full Explorer</div>
      <div style="font-size:12px;color:var(--ink-muted)">Schema-versioned static endpoints &middot; {html.escape(longi["cron_schedule"])}</div>
    </div>
    <div class="feeds-links">
      <a class="feed-pill" href="exports/all_market_ai_jobs.csv" download>CSV Dataset</a>
      <a class="feed-pill" href="exports/all_market_summary.json">JSON Summary</a>
      <a class="feed-pill" href="exports/ai_jobs_feed.xml">Atom 1.0 RSS</a>
      <a class="feed-pill" href="exports/feed_manifest.json">SHA-256 Manifest</a>
      <a class="feed-pill" href="index.html">3-Way Web Atlas</a>
    </div>
  </footer>
</main>

<script>
(function () {{
  const root = document.documentElement;
  const btn = document.getElementById("themeToggle");
  const printBtn = document.getElementById("printBtn");
  const storageKey = "signal_desk_theme";

  function applyTheme(theme) {{
    const next = theme === "dark" ? "dark" : "light";
    root.setAttribute("data-theme", next);
    if (btn) btn.textContent = next === "dark" ? "Theme: Dark" : "Theme: Light";
  }}

  try {{
    const saved = localStorage.getItem(storageKey);
    if (saved) applyTheme(saved);
  }} catch (_err) {{}}

  if (btn) {{
    btn.addEventListener("click", function () {{
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
      try {{ localStorage.setItem(storageKey, next); }} catch (_err) {{}}
    }});
  }}

  if (printBtn) {{
    printBtn.addEventListener("click", function () {{
      window.print();
    }});
  }}
}})();
</script>
</body>
</html>
"""


def build_weekly_digest(
    analytics_path: Path = ANALYTICS_PATH,
    trends_path: Path = TRENDS_PATH,
    db_path: Path = DB_PATH,
    out_md: Path = OUT_MD,
    out_html: Path = OUT_HTML,
) -> tuple[Path, Path]:
    """Build both reports/MARKET_PULSE_DIGEST.md and docs/digest.html deterministically."""
    analytics = json.loads(analytics_path.read_text(encoding="utf-8"))
    trends = json.loads(trends_path.read_text(encoding="utf-8")) if trends_path.is_file() else None
    top_openings = load_top_usd_openings(db_path, limit=15)

    md_text = render_digest_markdown(analytics, trends, top_openings)
    html_text = render_digest_html(analytics, trends, top_openings)

    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(md_text, encoding="utf-8", newline="\n")

    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html_text, encoding="utf-8", newline="\n")

    print(
        f"[OK] Wrote {out_md} ({len(md_text):,} chars)\n"
        f"[OK] Wrote {out_html} ({len(html_text):,} chars, {len(top_openings)} top USD openings)"
    )
    return out_md, out_html


if __name__ == "__main__":
    build_weekly_digest()
