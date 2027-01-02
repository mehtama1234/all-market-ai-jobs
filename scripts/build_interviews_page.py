"""Build zero-CDN Signal Desk interactive 12-Track 5-Round Interview Simulator HTML page."""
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

from all_market_ai_jobs.interviews import TECHNICAL_FAMILY_IDS, generate_interview_pack

DEFAULT_DB = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
DEFAULT_ANALYTICS = REPO_ROOT / "data" / "all_market_analytics.json"
DEFAULT_OUT = REPO_ROOT / "docs" / "interviews.html"
DEFAULT_SENIORITY = "Senior"

PDF_TRACK_LINKS: dict[str, str] = {
    track_id: f"interview-pdfs/{track_id}_interview_pack_2027.pdf"
    for track_id in ("JF02", "JF04", "JF05", "JF06", "JF08", "JF09")
}


def _load_postings_from_sqlite(db_path: Path) -> list[dict[str, Any]]:
    """Load job postings from the SQLite corpus using the same schema as generate_interview_pack.py."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT
                posting_hash, source_name, company_name, title, location,
                region, work_mode, vertical, job_family, seniority,
                salary_min, salary_max, salary_currency, posted_at, url,
                description_text
            FROM job_postings
            ORDER BY company_name COLLATE NOCASE ASC, title COLLATE NOCASE ASC
            """
        ).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def build_all_interview_packs(
    postings: list[dict[str, Any]],
    analytics: dict[str, Any],
    seniority: str = DEFAULT_SENIORITY,
) -> list[dict[str, Any]]:
    """Generate structured interview packs for all 12 technical families (JF01-JF12)."""
    packs: list[dict[str, Any]] = []
    for family_id in TECHNICAL_FAMILY_IDS:
        pack = generate_interview_pack(
            job_family=family_id,
            seniority=seniority,
            postings=postings,
            analytics=analytics,
        )
        packs.append(pack)
    return packs


def _safe_json_for_html(payload: Any) -> str:
    """Serialize JSON safely for embedding inside an HTML <script type='application/json'> block."""
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_interviews_html(
    packs: list[dict[str, Any]],
    total_postings: int,
    analytics: dict[str, Any],
) -> str:
    """Render the self-contained, zero-CDN Signal Desk Ink-and-Paper Interview Simulator HTML."""
    cov = analytics.get("coverage") or {}
    unique_companies = int(cov.get("unique_companies_hiring_ai", 0))
    generated_at = str(analytics.get("generated_at_utc") or "").strip()
    snapshot_date = generated_at[:10] if len(generated_at) >= 10 else "current snapshot"
    seniority_label = packs[0]["seniority"] if packs else DEFAULT_SENIORITY
    total_rounds = sum(len(p.get("rounds", [])) for p in packs)

    payload = {
        "schema": "all_market_ai_jobs.interview_simulator.v1",
        "snapshot_date": snapshot_date,
        "total_postings": total_postings,
        "unique_companies": unique_companies,
        "seniority": seniority_label,
        "tracks": packs,
        "pdf_links": PDF_TRACK_LINKS,
    }
    embedded_json = _safe_json_for_html(payload)

    # Pre-render static track summary list inside <noscript> for graceful non-JS fallback.
    noscript_items = []
    for p in packs:
        ctx = p["corpus_context"]
        noscript_items.append(
            f"<li><strong>{html.escape(p['job_family'])}</strong> &mdash; "
            f"{ctx['observed_postings_count']:,} live postings &middot; "
            f"{p['total_duration_minutes']} min (5 rounds)</li>"
        )
    noscript_html = "\n".join(noscript_items)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Signal Desk &middot; 12-Track 5-Round AI Interview Simulator</title>
<meta name="description" content="Zero-CDN Signal Desk interactive 12-Track 5-Round AI Interview Simulator calibrated against {total_postings:,} live AI job postings (JF01-JF12).">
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

/* Editorial Masthead */
.masthead {{
  padding: 28px 0 20px;
  border-bottom: 2px solid var(--ink);
}}

.eyebrow {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.11em;
  color: var(--rust);
  margin-bottom: 6px;
}}

h1 {{
  margin: 0 0 10px;
  font-family: var(--font-serif);
  font-size: clamp(25px, 3.6vw, 38px);
  line-height: 1.12;
  letter-spacing: -0.02em;
  color: var(--ink);
}}

.deck {{
  margin: 0 0 14px;
  max-width: 78ch;
  color: var(--ink-muted);
  font-size: 15px;
}}

.meta-strip {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}}

.meta-pill {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: 999px;
  padding: 4px 11px;
}}

.meta-pill strong {{
  color: var(--ink);
}}

/* Section Headings */
.section-block {{
  margin-top: 22px;
}}

.section-head {{
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}}

.section-title {{
  margin: 0;
  font-family: var(--font-serif);
  font-size: 19px;
  font-weight: 700;
  color: var(--ink);
}}

.section-sub {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}}

/* 12-Track Selector Grid */
.track-grid {{
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}}

@media (max-width: 980px) {{
  .track-grid {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
}}

@media (max-width: 720px) {{
  .track-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}

@media (max-width: 460px) {{
  .track-grid {{ grid-template-columns: 1fr; }}
}}

.track-btn {{
  text-align: left;
  background: var(--card);
  border: 1px solid var(--rule);
  border-left: 3px solid var(--rule-strong);
  border-radius: var(--radius);
  padding: 11px 12px;
  cursor: pointer;
  color: var(--ink);
  font-family: var(--font-sans);
  transition: border-color 0.12s ease, background-color 0.12s ease, transform 0.1s ease;
  display: flex;
  flex-direction: column;
  gap: 5px;
}}

.track-btn:hover {{
  border-color: var(--rust);
  border-left-color: var(--rust);
  background: #fdfaf4;
}}

.track-btn.active {{
  background: var(--card);
  border-color: var(--ink);
  border-left: 4px solid var(--rust);
  box-shadow: var(--shadow);
}}

.track-btn-top {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  font-family: var(--font-mono);
  font-size: 11px;
}}

.track-id {{
  font-weight: 700;
  color: var(--rust);
  letter-spacing: 0.04em;
}}

.track-btn.active .track-id {{
  background: var(--rust);
  color: var(--card);
  padding: 1px 6px;
  border-radius: 4px;
}}

.track-count {{
  color: var(--ink-muted);
  font-variant-numeric: tabular-nums;
}}

.track-name {{
  font-size: 13px;
  font-weight: 700;
  line-height: 1.3;
  color: var(--ink);
}}

.track-progress-mini {{
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--ink-faint);
  margin-top: auto;
}}

.track-progress-mini.has-checks {{
  color: var(--rust);
  font-weight: 700;
}}

/* Active Track Dossier */
.dossier {{
  margin-top: 20px;
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-top: 3px solid var(--ink);
  border-radius: var(--radius);
  padding: 18px 20px;
  box-shadow: var(--shadow);
}}

.dossier-head {{
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--rule);
}}

.dossier-eyebrow {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--rust);
  font-weight: 700;
}}

.dossier-title {{
  margin: 4px 0 6px;
  font-family: var(--font-serif);
  font-size: clamp(20px, 2.5vw, 26px);
  line-height: 1.18;
  color: var(--ink);
}}

.dossier-scope {{
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-muted);
  max-width: 72ch;
}}

.rubric-summary-box {{
  background: var(--card-alt);
  border: 1px solid var(--rule);
  border-radius: 7px;
  padding: 10px 14px;
  min-width: 220px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}}

.rubric-summary-row {{
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 10px;
  font-family: var(--font-mono);
  font-size: 11.5px;
}}

.rubric-score {{
  font-size: 16px;
  font-weight: 700;
  color: var(--ink);
  font-variant-numeric: tabular-nums;
}}

.progress-track {{
  height: 6px;
  border-radius: 999px;
  background: var(--rule);
  overflow: hidden;
}}

.progress-fill {{
  height: 100%;
  background: var(--rust);
  border-radius: 999px;
  transition: width 0.18s ease;
}}

.btn-subtle {{
  align-self: flex-start;
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-radius: 5px;
  padding: 4px 9px;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-muted);
  cursor: pointer;
}}

.btn-subtle:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

.dossier-actions {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
}}

.btn-pdf-download {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 6px;
  border: 1px solid var(--rust);
  background: var(--rust);
  color: var(--card);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.03em;
  text-decoration: none;
  cursor: pointer;
  transition: background-color 0.12s ease, border-color 0.12s ease;
}}

.btn-pdf-download:hover {{
  background: var(--rust-dark);
  border-color: var(--rust-dark);
  color: var(--card);
  text-decoration: none;
}}

.dossier-grid {{
  display: grid;
  grid-template-columns: 0.9fr 1.15fr 1fr;
  gap: 12px;
  margin-top: 14px;
}}

@media (max-width: 820px) {{
  .dossier-grid {{ grid-template-columns: 1fr; }}
}}

.ctx-card {{
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 7px;
  padding: 12px 14px;
}}

.ctx-label {{
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  font-weight: 700;
  margin-bottom: 6px;
}}

.ctx-big {{
  font-family: var(--font-mono);
  font-size: 24px;
  font-weight: 700;
  color: var(--ink);
  font-variant-numeric: tabular-nums;
  line-height: 1.15;
}}

.ctx-note {{
  font-size: 12px;
  color: var(--ink-faint);
  margin-top: 3px;
}}

.chip-list {{
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}}

.stack-chip {{
  display: inline-flex;
  align-items: center;
  gap: 5px;
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-radius: 5px;
  padding: 3px 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink);
}}

.stack-chip .chip-num {{
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--rust);
}}

.company-list {{
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
}}

.company-item {{
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  font-size: 13px;
  border-bottom: 1px dashed var(--rule);
  padding-bottom: 4px;
}}

.company-item:last-child {{
  border-bottom: none;
  padding-bottom: 0;
}}

.company-name {{
  font-weight: 600;
  color: var(--ink);
}}

.company-roles {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--rust);
  white-space: nowrap;
}}

/* 5-Round Simulator Cards */
.rounds-stack {{
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 18px;
}}

.round-card {{
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  overflow: hidden;
}}

.round-head {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  padding: 14px 18px 12px;
  background: var(--card-alt);
  border-bottom: 1px solid var(--rule);
}}

.round-meta {{
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  flex: 1 1 320px;
}}

.round-kicker {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}}

.round-num-badge {{
  background: var(--ink);
  color: var(--card);
  padding: 2px 7px;
  border-radius: 4px;
}}

.round-type-label {{
  color: var(--rust);
}}

.round-title {{
  margin: 2px 0 0;
  font-family: var(--font-serif);
  font-size: 18px;
  line-height: 1.25;
  color: var(--ink);
}}

/* Per-Round Countdown Timer */
.timer-box {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-radius: 7px;
  padding: 7px 10px;
}}

.timer-readout {{
  font-family: var(--font-mono);
  font-size: 18px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--ink);
  min-width: 60px;
  text-align: center;
}}

.timer-readout.running {{
  color: var(--rust);
}}

.timer-readout.done {{
  color: var(--rust-dark);
}}

.timer-state {{
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--card-alt);
  color: var(--ink-muted);
}}

.timer-state.running {{
  background: var(--rust-soft);
  color: var(--rust);
}}

.timer-state.done {{
  background: var(--ink);
  color: var(--card);
}}

.timer-btn {{
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  border-radius: 5px;
  padding: 5px 10px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  cursor: pointer;
}}

.timer-btn:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

.timer-btn.start {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

.timer-btn.start:hover {{
  background: var(--rust-dark);
  border-color: var(--rust-dark);
  color: var(--card);
}}

.timer-btn:disabled {{
  opacity: 0.45;
  cursor: default;
}}

.timer-bar {{
  height: 3px;
  background: var(--rule);
  width: 100%;
}}

.timer-bar-fill {{
  height: 100%;
  background: var(--rust);
  width: 0%;
  transition: width 0.25s linear;
}}

.round-body {{
  padding: 16px 18px 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}}

.prompt-box {{
  background: var(--paper);
  border-left: 3px solid var(--rust);
  border-radius: 0 6px 6px 0;
  padding: 12px 15px;
}}

.prompt-label {{
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--rust);
  margin-bottom: 5px;
}}

.prompt-text {{
  margin: 0;
  font-size: 14.5px;
  color: var(--ink);
  line-height: 1.58;
}}

/* Strong-Hire Signal Rubric Checkboxes */
.rubric-block {{
  border: 1px solid var(--rule);
  border-radius: 7px;
  padding: 12px 14px;
  background: var(--card);
}}

.rubric-head {{
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 9px;
  padding-bottom: 6px;
  border-bottom: 1px solid var(--rule);
}}

.rubric-title {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--ink);
}}

.rubric-count {{
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--rust);
  font-weight: 700;
}}

.signal-list {{
  display: flex;
  flex-direction: column;
  gap: 8px;
}}

.signal-item {{
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 7px 9px;
  border-radius: 6px;
  border: 1px solid transparent;
  cursor: pointer;
  transition: background-color 0.12s ease, border-color 0.12s ease;
}}

.signal-item:hover {{
  background: var(--paper);
}}

.signal-item.checked {{
  background: var(--rust-soft);
  border-color: var(--rust-border);
}}

.signal-item input[type="checkbox"] {{
  margin-top: 3px;
  width: 16px;
  height: 16px;
  accent-color: var(--rust);
  cursor: pointer;
  flex-shrink: 0;
}}

.signal-text {{
  font-size: 13.5px;
  color: var(--ink);
  line-height: 1.48;
}}

/* Expandable Common Red Flag Callout */
.red-flag-box {{
  border: 1px solid var(--rust-border);
  border-radius: 7px;
  background: var(--rust-soft);
  overflow: hidden;
}}

.red-flag-box summary {{
  list-style: none;
  cursor: pointer;
  padding: 10px 14px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--rust-dark);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  user-select: none;
}}

.red-flag-box summary::-webkit-details-marker {{
  display: none;
}}

.red-flag-box summary::after {{
  content: "+ Expand";
  font-size: 11px;
  font-weight: 700;
  color: var(--rust);
}}

.red-flag-box[open] summary::after {{
  content: "- Hide";
}}

.red-flag-body {{
  padding: 0 14px 12px;
  font-size: 13.5px;
  color: var(--ink);
  border-top: 1px dashed var(--rust-border);
  padding-top: 10px;
}}

/* Explicit "What This Does Not Show" Boundary Footer */
.boundary-panel {{
  margin-top: 28px;
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-left: 4px solid var(--rust);
  border-radius: var(--radius);
  padding: 18px 20px;
}}

.boundary-title {{
  margin: 0 0 8px;
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 700;
  color: var(--ink);
}}

.boundary-list {{
  margin: 0;
  padding-left: 18px;
  color: var(--ink-muted);
  font-size: 13.5px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}}

.boundary-list strong {{
  color: var(--ink);
}}

.page-footer {{
  margin: 22px 0 36px;
  padding-top: 14px;
  border-top: 1px solid var(--rule-strong);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 12.5px;
  color: var(--ink-muted);
}}

.footer-links {{
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-family: var(--font-mono);
  font-size: 11.5px;
}}

.footer-pill {{
  padding: 4px 10px;
  border-radius: 5px;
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
  .topbar, .track-grid, .timer-btn, .btn-subtle, .dossier-actions {{ display: none !important; }}
  body {{ background: #ffffff; color: #1f1b18; }}
  .round-card, .dossier, .boundary-panel {{ box-shadow: none; break-inside: avoid; }}
}}
</style>
</head>
<body>
<header class="topbar">
  <div class="wrap topbar-inner">
    <div class="brand">
      <span class="brand-mark">SD</span>
      <span class="brand-name">Signal Desk</span>
      <span class="brand-sub">12-Track Interview Simulator</span>
    </div>
    <nav class="top-nav" aria-label="Primary navigation">
      <a class="nav-link" href="index.html">&larr; 3-Way Web Atlas</a>
      <a class="nav-link" href="digest.html">Market Pulse Digest</a>
      <button type="button" class="nav-link primary" id="printBtn">Print / PDF</button>
    </nav>
  </div>
</header>

<main class="wrap">
  <section class="masthead">
    <div class="eyebrow">Signal Desk &middot; Live JD-Backed Practice Loop</div>
    <h1>12-Track 5-Round AI Interview Simulator</h1>
    <p class="deck">
      Structured {html.escape(seniority_label)}-level interview loops across all 12 technical AI job families
      (<code>JF01</code>&ndash;<code>JF12</code>), anchored to live stack frequencies and hiring employers observed
      in the {total_postings:,}-posting All-Market SQLite corpus.
    </p>
    <div class="meta-strip">
      <span class="meta-pill">Corpus: <strong>{total_postings:,} live postings</strong></span>
      <span class="meta-pill">Employers: <strong>{unique_companies:,}</strong></span>
      <span class="meta-pill">Tracks: <strong>{len(packs)} families &middot; {total_rounds} rounds</strong></span>
      <span class="meta-pill">Calibration: <strong>{html.escape(seniority_label)}</strong></span>
      <span class="meta-pill">Snapshot: <strong>{html.escape(snapshot_date)}</strong></span>
    </div>
  </section>

  <section class="section-block" aria-label="Technical Track Selector">
    <div class="section-head">
      <h2 class="section-title">Select Technical Track (JF01&ndash;JF12)</h2>
      <span class="section-sub">Rubric progress saves automatically in localStorage</span>
    </div>
    <div class="track-grid" id="trackGrid" role="tablist" aria-label="AI Job Family Tracks"></div>
    <noscript>
      <div class="dossier">
        <p>JavaScript is required for interactive timers and rubric tracking. Available tracks:</p>
        <ul>{noscript_html}</ul>
      </div>
    </noscript>
  </section>

  <section class="dossier" id="trackDossier" aria-live="polite"></section>

  <section class="rounds-stack" id="roundsStack" aria-label="5-Round Interview Loop"></section>

  <section class="boundary-panel" aria-label="What This Does Not Show">
    <h2 class="boundary-title">What This Does Not Show</h2>
    <ul class="boundary-list">
      <li><strong>No leaked proprietary question banks:</strong> Prompts and Strong-Hire rubrics are deterministic engineering drills parameterized by observed public JD stacks and frequencies&mdash;not confidential interview scripts from any specific employer.</li>
      <li><strong>No automated grading or live code execution:</strong> Checkboxes and timers support structured self-assessment or peer mock interviews; they do not evaluate spoken clarity, whiteboard diagrams, or runtime code correctness.</li>
      <li><strong>Open-market posting visibility only:</strong> Posting counts, top stacks, and top hiring employers reflect deduplicated public postings captured in the current SQLite snapshot and exclude unlisted, referral-only, or internal requisitions.</li>
      <li><strong>No hiring or compensation guarantee:</strong> Checking all 15 signals on a track prepares a candidate for common evaluation axes, but real hiring committees weigh team-specific domain depth, level calibration, and headcount constraints.</li>
    </ul>
  </section>

  <footer class="page-footer">
    <div>Signal Desk &middot; All-Market AI Jobs Census &middot; Zero-CDN Static Artifact</div>
    <div class="footer-links">
      <a class="footer-pill" href="index.html">3-Way Web Atlas</a>
      <a class="footer-pill" href="digest.html">Market Pulse Digest</a>
      <a class="footer-pill" href="exports/all_market_summary.json">JSON Summary</a>
    </div>
  </footer>
</main>

<script type="application/json" id="interview-packs-data">{embedded_json}</script>
<script>
(function () {{
  "use strict";

  const STORAGE_KEY = "signal_desk_interview_rubric_v1";
  const dataEl = document.getElementById("interview-packs-data");
  const trackGrid = document.getElementById("trackGrid");
  const trackDossier = document.getElementById("trackDossier");
  const roundsStack = document.getElementById("roundsStack");
  const printBtn = document.getElementById("printBtn");

  if (!dataEl) return;
  const payload = JSON.parse(dataEl.textContent || "{{}}");
  const tracks = Array.isArray(payload.tracks) ? payload.tracks : [];
  const pdfLinks = payload.pdf_links && typeof payload.pdf_links === "object" ? payload.pdf_links : {{}};
  if (!tracks.length) return;

  const trackById = Object.create(null);
  tracks.forEach(function (t) {{ trackById[t.job_family_id] = t; }});

  let activeTrackId = tracks[0].job_family_id;
  const hashId = (window.location.hash || "").replace(/^#/, "").toUpperCase();
  if (hashId && trackById[hashId]) {{
    activeTrackId = hashId;
  }}

  // Timer state keyed by "<familyId>:r<roundNumber>"
  const timers = Object.create(null);
  let activeInterval = null;

  function loadRubricState() {{
    try {{
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return {{}};
      const parsed = JSON.parse(raw);
      return parsed && typeof parsed === "object" ? parsed : {{}};
    }} catch (_err) {{
      return {{}};
    }}
  }}

  function saveRubricState(state) {{
    try {{
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    }} catch (_err) {{}}
  }}

  let rubricState = loadRubricState();

  function signalKey(familyId, roundNumber, signalIdx) {{
    return familyId + ":r" + roundNumber + ":s" + signalIdx;
  }}

  function countTrackChecks(track) {{
    let checked = 0;
    let total = 0;
    track.rounds.forEach(function (rnd) {{
      rnd.strong_hire_signals.forEach(function (_sig, idx) {{
        total += 1;
        if (rubricState[signalKey(track.job_family_id, rnd.round_number, idx)]) {{
          checked += 1;
        }}
      }});
    }});
    return {{ checked: checked, total: total }};
  }}

  function countRoundChecks(familyId, rnd) {{
    let checked = 0;
    rnd.strong_hire_signals.forEach(function (_sig, idx) {{
      if (rubricState[signalKey(familyId, rnd.round_number, idx)]) {{
        checked += 1;
      }}
    }});
    return checked;
  }}

  function escapeHtml(str) {{
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function shortFamilyName(fullLabel) {{
    const parts = String(fullLabel || "").split("·");
    return parts.length > 1 ? parts[1].trim() : fullLabel;
  }}

  function formatMMSS(totalSeconds) {{
    const clamped = Math.max(0, Math.floor(totalSeconds));
    const mins = Math.floor(clamped / 60);
    const secs = clamped % 60;
    return String(mins).padStart(2, "0") + ":" + String(secs).padStart(2, "0");
  }}

  function timerKey(familyId, roundNumber) {{
    return familyId + ":r" + roundNumber;
  }}

  function getTimer(familyId, rnd) {{
    const key = timerKey(familyId, rnd.round_number);
    if (!timers[key]) {{
      const totalSec = Number(rnd.time_minutes || 45) * 60;
      timers[key] = {{
        totalSeconds: totalSec,
        remainingSeconds: totalSec,
        running: false,
      }};
    }}
    return timers[key];
  }}

  function stopAllTimers() {{
    Object.keys(timers).forEach(function (k) {{
      timers[k].running = false;
    }});
    if (activeInterval !== null) {{
      window.clearInterval(activeInterval);
      activeInterval = null;
    }}
  }}

  function ensureTicker() {{
    if (activeInterval !== null) return;
    activeInterval = window.setInterval(function () {{
      let anyRunning = false;
      Object.keys(timers).forEach(function (k) {{
        const t = timers[k];
        if (t.running) {{
          anyRunning = true;
          if (t.remainingSeconds > 0) {{
            t.remainingSeconds -= 1;
          }}
          if (t.remainingSeconds <= 0) {{
            t.remainingSeconds = 0;
            t.running = false;
          }}
          updateTimerDom(k, t);
        }}
      }});
      if (!anyRunning && activeInterval !== null) {{
        window.clearInterval(activeInterval);
        activeInterval = null;
      }}
    }}, 1000);
  }}

  function updateTimerDom(key, t) {{
    const card = roundsStack.querySelector('[data-timer-key="' + key + '"]');
    if (!card) return;
    const readout = card.querySelector(".timer-readout");
    const badge = card.querySelector(".timer-state");
    const fill = card.querySelector(".timer-bar-fill");
    const startBtn = card.querySelector('[data-timer-action="start"]');
    const pauseBtn = card.querySelector('[data-timer-action="pause"]');

    const isDone = t.remainingSeconds <= 0;
    const isFresh = t.remainingSeconds === t.totalSeconds;
    const pctElapsed = t.totalSeconds > 0
      ? Math.min(100, Math.max(0, ((t.totalSeconds - t.remainingSeconds) / t.totalSeconds) * 100))
      : 0;

    if (readout) {{
      readout.textContent = formatMMSS(t.remainingSeconds);
      readout.classList.toggle("running", t.running);
      readout.classList.toggle("done", isDone);
    }}
    if (badge) {{
      badge.classList.remove("running", "done");
      if (isDone) {{
        badge.textContent = "TIME UP";
        badge.classList.add("done");
      }} else if (t.running) {{
        badge.textContent = "RUNNING";
        badge.classList.add("running");
      }} else if (!isFresh) {{
        badge.textContent = "PAUSED";
      }} else {{
        badge.textContent = "READY";
      }}
    }}
    if (fill) {{
      fill.style.width = pctElapsed.toFixed(1) + "%";
    }}
    if (startBtn) {{
      startBtn.disabled = t.running || isDone;
    }}
    if (pauseBtn) {{
      pauseBtn.disabled = !t.running;
    }}
  }}

  function renderTrackSelector() {{
    const htmlParts = tracks.map(function (t) {{
      const isActive = t.job_family_id === activeTrackId;
      const obs = Number(t.corpus_context.observed_postings_count || 0);
      const prog = countTrackChecks(t);
      const progClass = prog.checked > 0 ? "track-progress-mini has-checks" : "track-progress-mini";
      return (
        '<button type="button" role="tab" aria-selected="' + (isActive ? "true" : "false") + '" ' +
        'class="track-btn' + (isActive ? " active" : "") + '" data-track-id="' + escapeHtml(t.job_family_id) + '">' +
          '<div class="track-btn-top">' +
            '<span class="track-id">' + escapeHtml(t.job_family_id) + '</span>' +
            '<span class="track-count">' + obs.toLocaleString() + ' live</span>' +
          '</div>' +
          '<div class="track-name">' + escapeHtml(shortFamilyName(t.job_family)) + '</div>' +
          '<div class="' + progClass + '">Rubric: ' + prog.checked + '/' + prog.total + ' signals</div>' +
        '</button>'
      );
    }});
    trackGrid.innerHTML = htmlParts.join("");
  }}

  function renderDossier(track) {{
    const ctx = track.corpus_context;
    const obsCount = Number(ctx.observed_postings_count || 0);
    const sharePct = payload.total_postings > 0
      ? ((obsCount / payload.total_postings) * 100).toFixed(1)
      : "0.0";
    const prog = countTrackChecks(track);
    const progPct = prog.total > 0 ? ((prog.checked / prog.total) * 100).toFixed(1) : "0.0";

    const stacksHtml = (ctx.top_stacks || []).map(function (s) {{
      const numText = Number(s.mentions || 0) > 0
        ? String(s.mentions) + " JDs"
        : "baseline";
      return (
        '<span class="stack-chip">' +
          '<span>' + escapeHtml(s.stack) + '</span>' +
          '<span class="chip-num">' + escapeHtml(numText) + '</span>' +
        '</span>'
      );
    }}).join("");

    let companiesHtml = "";
    if (ctx.top_companies && ctx.top_companies.length) {{
      companiesHtml = '<ul class="company-list">' + ctx.top_companies.map(function (c) {{
        const roleWord = Number(c.open_roles) === 1 ? "role" : "roles";
        return (
          '<li class="company-item">' +
            '<span class="company-name">' + escapeHtml(c.company) + '</span>' +
            '<span class="company-roles">' + Number(c.open_roles).toLocaleString() + ' ' + roleWord + '</span>' +
          '</li>'
        );
      }}).join("") + '</ul>';
    }} else {{
      companiesHtml = '<div class="ctx-note">No live postings observed in current snapshot; using canonical track rubric.</div>';
    }}

    const pdfHref = pdfLinks[track.job_family_id];
    const pdfBtnHtml = pdfHref
      ? '<div class="dossier-actions">' +
          '<a class="btn-pdf-download" id="downloadPrepPdfBtn" href="' + escapeHtml(pdfHref) + '" ' +
          'download="' + escapeHtml(track.job_family_id) + '_interview_pack_2027.pdf">Download Prep PDF</a>' +
        '</div>'
      : "";

    trackDossier.innerHTML =
      '<div class="dossier-head">' +
        '<div>' +
          '<div class="dossier-eyebrow">' +
            escapeHtml(track.job_family_id) + ' &middot; ' + escapeHtml(track.seniority) + ' Loop &middot; ' +
            Number(track.total_duration_minutes) + ' min (5 rounds)' +
          '</div>' +
          '<h2 class="dossier-title">' + escapeHtml(track.job_family) + '</h2>' +
          '<p class="dossier-scope"><strong>Scope:</strong> ' +
            escapeHtml(track.seniority_calibration.scope) + '. ' +
            escapeHtml(track.seniority_calibration.focus_note) +
          '</p>' +
          pdfBtnHtml +
        '</div>' +
        '<div class="rubric-summary-box">' +
          '<div class="rubric-summary-row">' +
            '<span>TRACK RUBRIC</span>' +
            '<span class="rubric-score" id="dossierRubricScore">' + prog.checked + ' / ' + prog.total + '</span>' +
          '</div>' +
          '<div class="progress-track"><div class="progress-fill" id="dossierRubricFill" style="width:' + progPct + '%"></div></div>' +
          '<button type="button" class="btn-subtle" id="resetTrackRubricBtn">Reset Track Rubric</button>' +
        '</div>' +
      '</div>' +
      '<div class="dossier-grid">' +
        '<div class="ctx-card">' +
          '<div class="ctx-label">Observed Live Postings</div>' +
          '<div class="ctx-big">' + obsCount.toLocaleString() + '</div>' +
          '<div class="ctx-note">' + sharePct + '% of ' + Number(payload.total_postings || 0).toLocaleString() + '-posting SQLite corpus</div>' +
        '</div>' +
        '<div class="ctx-card">' +
          '<div class="ctx-label">Top 4 Observed Stacks</div>' +
          '<div class="chip-list">' + stacksHtml + '</div>' +
        '</div>' +
        '<div class="ctx-card">' +
          '<div class="ctx-label">Top Hiring Companies</div>' +
          companiesHtml +
        '</div>' +
      '</div>';

    const resetBtn = document.getElementById("resetTrackRubricBtn");
    if (resetBtn) {{
      resetBtn.addEventListener("click", function () {{
        track.rounds.forEach(function (rnd) {{
          rnd.strong_hire_signals.forEach(function (_sig, idx) {{
            delete rubricState[signalKey(track.job_family_id, rnd.round_number, idx)];
          }});
        }});
        saveRubricState(rubricState);
        renderAll();
      }});
    }}
  }}

  function renderRounds(track) {{
    const cardsHtml = track.rounds.map(function (rnd) {{
      const tKey = timerKey(track.job_family_id, rnd.round_number);
      const t = getTimer(track.job_family_id, rnd);
      const roundChecked = countRoundChecks(track.job_family_id, rnd);
      const roundTotal = rnd.strong_hire_signals.length;

      const signalsHtml = rnd.strong_hire_signals.map(function (sig, idx) {{
        const sKey = signalKey(track.job_family_id, rnd.round_number, idx);
        const isChecked = Boolean(rubricState[sKey]);
        return (
          '<label class="signal-item' + (isChecked ? " checked" : "") + '">' +
            '<input type="checkbox" data-signal-key="' + escapeHtml(sKey) + '" data-round-num="' + rnd.round_number + '"' +
              (isChecked ? " checked" : "") + '>' +
            '<span class="signal-text">' + escapeHtml(sig) + '</span>' +
          '</label>'
        );
      }}).join("");

      return (
        '<article class="round-card" data-timer-key="' + escapeHtml(tKey) + '" data-round-num="' + rnd.round_number + '">' +
          '<div class="round-head">' +
            '<div class="round-meta">' +
              '<div class="round-kicker">' +
                '<span class="round-num-badge">Round ' + Number(rnd.round_number) + '</span>' +
                '<span class="round-type-label">' + escapeHtml(rnd.round_type) + '</span>' +
                '<span>&middot; ' + Number(rnd.time_minutes) + ' min</span>' +
              '</div>' +
              '<h3 class="round-title">' + escapeHtml(rnd.title) + '</h3>' +
            '</div>' +
            '<div class="timer-box" aria-label="Round ' + Number(rnd.round_number) + ' countdown timer">' +
              '<span class="timer-readout">' + formatMMSS(t.remainingSeconds) + '</span>' +
              '<span class="timer-state">READY</span>' +
              '<button type="button" class="timer-btn start" data-timer-action="start" data-timer-target="' + escapeHtml(tKey) + '">Start</button>' +
              '<button type="button" class="timer-btn" data-timer-action="pause" data-timer-target="' + escapeHtml(tKey) + '">Pause</button>' +
              '<button type="button" class="timer-btn" data-timer-action="reset" data-timer-target="' + escapeHtml(tKey) + '">Reset</button>' +
            '</div>' +
          '</div>' +
          '<div class="timer-bar"><div class="timer-bar-fill"></div></div>' +
          '<div class="round-body">' +
            '<div class="prompt-box">' +
              '<div class="prompt-label">Interview Prompt</div>' +
              '<p class="prompt-text">' + escapeHtml(rnd.question) + '</p>' +
            '</div>' +
            '<div class="rubric-block">' +
              '<div class="rubric-head">' +
                '<span class="rubric-title">Strong-Hire Signal Rubric</span>' +
                '<span class="rubric-count" data-round-count="' + rnd.round_number + '">' + roundChecked + ' / ' + roundTotal + ' checked</span>' +
              '</div>' +
              '<div class="signal-list">' + signalsHtml + '</div>' +
            '</div>' +
            '<details class="red-flag-box">' +
              '<summary>Common Red Flag</summary>' +
              '<div class="red-flag-body">' + escapeHtml(rnd.common_red_flag) + '</div>' +
            '</details>' +
          '</div>' +
        '</article>'
      );
    }}).join("");

    roundsStack.innerHTML = cardsHtml;

    track.rounds.forEach(function (rnd) {{
      const tKey = timerKey(track.job_family_id, rnd.round_number);
      updateTimerDom(tKey, getTimer(track.job_family_id, rnd));
    }});
  }}

  function renderAll() {{
    const track = trackById[activeTrackId] || tracks[0];
    renderTrackSelector();
    renderDossier(track);
    renderRounds(track);
  }}

  // Delegate track selection
  trackGrid.addEventListener("click", function (ev) {{
    const btn = ev.target.closest("[data-track-id]");
    if (!btn) return;
    const nextId = btn.getAttribute("data-track-id");
    if (!nextId || !trackById[nextId] || nextId === activeTrackId) return;
    stopAllTimers();
    activeTrackId = nextId;
    if (window.history && window.history.replaceState) {{
      window.history.replaceState(null, "", "#" + nextId);
    }}
    renderAll();
  }});

  // Delegate timer buttons
  roundsStack.addEventListener("click", function (ev) {{
    const btn = ev.target.closest("[data-timer-action]");
    if (!btn) return;
    const action = btn.getAttribute("data-timer-action");
    const targetKey = btn.getAttribute("data-timer-target");
    const t = timers[targetKey];
    if (!t) return;

    if (action === "start") {{
      if (t.remainingSeconds <= 0) {{
        t.remainingSeconds = t.totalSeconds;
      }}
      t.running = true;
      updateTimerDom(targetKey, t);
      ensureTicker();
    }} else if (action === "pause") {{
      t.running = false;
      updateTimerDom(targetKey, t);
    }} else if (action === "reset") {{
      t.running = false;
      t.remainingSeconds = t.totalSeconds;
      updateTimerDom(targetKey, t);
    }}
  }});

  // Delegate rubric checkbox persistence
  roundsStack.addEventListener("change", function (ev) {{
    const cb = ev.target;
    if (!cb || cb.type !== "checkbox" || !cb.hasAttribute("data-signal-key")) return;
    const sKey = cb.getAttribute("data-signal-key");
    if (cb.checked) {{
      rubricState[sKey] = true;
    }} else {{
      delete rubricState[sKey];
    }}
    saveRubricState(rubricState);

    const item = cb.closest(".signal-item");
    if (item) item.classList.toggle("checked", cb.checked);

    const track = trackById[activeTrackId];
    if (!track) return;

    const roundNum = Number(cb.getAttribute("data-round-num"));
    const rnd = track.rounds.find(function (r) {{ return r.round_number === roundNum; }});
    if (rnd) {{
      const rcEl = roundsStack.querySelector('[data-round-count="' + roundNum + '"]');
      if (rcEl) {{
        rcEl.textContent = countRoundChecks(track.job_family_id, rnd) + " / " + rnd.strong_hire_signals.length + " checked";
      }}
    }}

    const prog = countTrackChecks(track);
    const scoreEl = document.getElementById("dossierRubricScore");
    const fillEl = document.getElementById("dossierRubricFill");
    if (scoreEl) scoreEl.textContent = prog.checked + " / " + prog.total;
    if (fillEl) {{
      const pct = prog.total > 0 ? ((prog.checked / prog.total) * 100).toFixed(1) : "0.0";
      fillEl.style.width = pct + "%";
    }}
    renderTrackSelector();
  }});

  if (printBtn) {{
    printBtn.addEventListener("click", function () {{
      window.print();
    }});
  }}

  renderAll();
}})();
</script>
</body>
</html>
"""


def build_interviews_page(
    db_path: Path = DEFAULT_DB,
    analytics_path: Path = DEFAULT_ANALYTICS,
    out_html: Path = DEFAULT_OUT,
    seniority: str = DEFAULT_SENIORITY,
) -> Path:
    """Generate all 12 Senior interview packs from SQLite and write docs/interviews.html."""
    if not db_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")

    postings = _load_postings_from_sqlite(db_path)
    analytics = (
        json.loads(analytics_path.read_text(encoding="utf-8"))
        if analytics_path.is_file()
        else {}
    )
    packs = build_all_interview_packs(postings, analytics, seniority=seniority)
    html_text = render_interviews_html(packs, total_postings=len(postings), analytics=analytics)

    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html_text, encoding="utf-8", newline="\n")

    print(
        f"[OK] Wrote {out_html} ({len(html_text):,} chars, {len(packs)} tracks, "
        f"{len(postings):,} live postings)"
    )
    return out_html


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the zero-CDN Signal Desk 12-Track 5-Round Interview Simulator HTML page."
    )
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to all_market_ai_jobs.sqlite")
    parser.add_argument("--analytics", type=Path, default=DEFAULT_ANALYTICS, help="Path to all_market_analytics.json")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output HTML path (default: docs/interviews.html)")
    parser.add_argument("--seniority", default=DEFAULT_SENIORITY, help="Seniority calibration tier (default: Senior)")
    args = parser.parse_args(argv)

    build_interviews_page(
        db_path=args.db,
        analytics_path=args.analytics,
        out_html=args.out,
        seniority=args.seniority,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
