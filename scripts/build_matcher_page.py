"""Build zero-CDN Signal Desk interactive Profile-to-Live-Job Matcher HTML page."""
from __future__ import annotations

import argparse
import html
import json
import sqlite3
import statistics
import sys
from collections import Counter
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
from all_market_ai_jobs.matcher import CATEGORY_WEIGHTS, SKILL_WEIGHTS

DEFAULT_DB = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
DEFAULT_ANALYTICS = REPO_ROOT / "data" / "all_market_analytics.json"
DEFAULT_OUT = REPO_ROOT / "docs" / "matcher.html"

TECHNICAL_TRACK_IDS = [f"JF{i:02d}" for i in range(1, 13)]

SENIORITY_ORDER = [
    "Intern / Entry",
    "Mid / IC",
    "Senior",
    "Staff / Principal / Lead",
    "Exec / VP / Director",
]

WORK_MODES = ["Remote", "Hybrid", "Onsite"]

CATEGORY_META: list[tuple[str, str, dict[str, Any]]] = [
    ("cloud_ai", "Cloud & AI", CLOUD_AI_PATTERNS),
    ("legacy", "Legacy Enterprise", LEGACY_ENTERPRISE_PATTERNS),
    ("compliance", "Compliance", COMPLIANCE_PATTERNS),
]

TRACK_PRESETS: list[dict[str, Any]] = [
    {
        "id": "ai-platform",
        "label": "AI Platform / Inference",
        "track": "JF05",
        "seniority": "All",
        "work_mode": "All",
        "min_salary": 0,
        "skills": [
            "Python",
            "Kubernetes / Docker",
            "vLLM / SGLang / TensorRT",
            "AWS / Bedrock",
            "PyTorch",
        ],
    },
    {
        "id": "ai-security",
        "label": "AI Security / Risk",
        "track": "JF09",
        "seniority": "All",
        "work_mode": "All",
        "min_salary": 0,
        "skills": [
            "Python",
            "GDPR / CCPA / Privacy",
            "EU AI Act / NIST AI RMF",
            "SOC 2 / ISO 27001 / ISO 42001",
            "SR 11-7 / PCI-DSS / SOX",
            "AWS / Bedrock",
        ],
    },
    {
        "id": "robotics",
        "label": "Robotics / Physical AI",
        "track": "JF08",
        "seniority": "All",
        "work_mode": "All",
        "min_salary": 0,
        "skills": [
            "Python",
            "PyTorch",
            "CUDA / Triton Kernels",
            "Kubernetes / Docker",
            "Hugging Face",
        ],
    },
    {
        "id": "gpu-kernels",
        "label": "GPU Kernels",
        "track": "JF06",
        "seniority": "All",
        "work_mode": "All",
        "min_salary": 0,
        "skills": [
            "CUDA / Triton Kernels",
            "PyTorch",
            "Python",
            "vLLM / SGLang / TensorRT",
            "Kubernetes / Docker",
        ],
    },
    {
        "id": "clinical-ai",
        "label": "Clinical AI",
        "track": "JF10",
        "seniority": "All",
        "work_mode": "All",
        "min_salary": 0,
        "skills": [
            "Python",
            "HIPAA / PHI",
            "Epic / HL7 / FHIR",
            "FDA / 21 CFR / GxP",
            "PyTorch",
            "RAG / Vector Search",
        ],
    },
    {
        "id": "applied-rag",
        "label": "Applied AI / RAG",
        "track": "JF03",
        "seniority": "All",
        "work_mode": "All",
        "min_salary": 0,
        "skills": [
            "Python",
            "RAG / Vector Search",
            "AWS / Bedrock",
            "Anthropic / Claude",
            "OpenAI / GPT",
            "LangChain / LangGraph / MCP",
        ],
    },
]


def _safe_json_for_html(payload: Any) -> str:
    """Serialize JSON safely for embedding inside an HTML <script type='application/json'> block."""
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def build_matcher_payload(
    db_path: Path = DEFAULT_DB,
    analytics_path: Path = DEFAULT_ANALYTICS,
) -> dict[str, Any]:
    """Read all postings from SQLite, extract canonical skill tags, and emit a compact JSON payload."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT
                posting_hash, company_name, title, job_family, seniority,
                work_mode, region, salary_min, salary_max, salary_currency,
                url, description_text
            FROM job_postings
            ORDER BY company_name COLLATE NOCASE ASC, title COLLATE NOCASE ASC, posting_hash ASC
            """
        ).fetchall()
    finally:
        conn.close()

    analytics_data: dict[str, Any] = {}
    if analytics_path.exists():
        analytics_data = json.loads(analytics_path.read_text(encoding="utf-8"))

    skill_cat_map: dict[str, tuple[str, str]] = {}
    for cat_key, cat_label, patterns in CATEGORY_META:
        for sname in patterns:
            skill_cat_map[sname] = (cat_key, cat_label)

    skill_counts: Counter[str] = Counter()
    track_counts: Counter[str] = Counter()
    seniority_counts: Counter[str] = Counter()
    work_mode_counts: Counter[str] = Counter()
    companies: set[str] = set()
    usd_mids: list[int] = []
    full_jd_count = 0
    usd_band_count = 0

    postings_out: list[dict[str, Any]] = []
    for row in rows:
        company = str(row["company_name"] or "").strip()
        title = str(row["title"] or "").strip()
        if company:
            companies.add(company)

        fam_id, _ = normalize_job_family(str(row["job_family"] or ""))
        if fam_id not in FAMILY_CANONICAL:
            fam_id = "JF03"
        track_counts[fam_id] += 1

        seniority = str(row["seniority"] or "Mid / IC").strip() or "Mid / IC"
        seniority_counts[seniority] += 1

        work_mode = str(row["work_mode"] or "Unspecified").strip() or "Unspecified"
        work_mode_counts[work_mode] += 1

        region = str(row["region"] or "Other / Regional").strip() or "Other / Regional"
        url = str(row["url"] or "").strip()
        desc = str(row["description_text"] or "")
        if desc.strip():
            full_jd_count += 1

        combined = f"{title}\n{desc}"
        matched_set: set[str] = set()
        matched_set.update(extract_tags(combined, CLOUD_AI_PATTERNS))
        matched_set.update(extract_tags(combined, LEGACY_ENTERPRISE_PATTERNS))
        matched_set.update(extract_tags(combined, COMPLIANCE_PATTERNS))
        skills_sorted = sorted(matched_set)
        for sname in skills_sorted:
            skill_counts[sname] += 1

        sal_min = row["salary_min"]
        sal_max = row["salary_max"]
        currency = str(row["salary_currency"] or "").strip().upper()
        lo_val: int | None = int(sal_min) if sal_min is not None else None
        hi_val: int | None = int(sal_max) if sal_max is not None else None
        if lo_val is not None and hi_val is not None and lo_val > hi_val:
            lo_val, hi_val = hi_val, lo_val

        if currency == "USD" and (lo_val is not None or hi_val is not None):
            usd_lo = lo_val if lo_val is not None else hi_val
            usd_hi = hi_val if hi_val is not None else lo_val
            if usd_lo is not None and usd_hi is not None and 25_000 <= usd_lo <= usd_hi <= 950_000:
                usd_band_count += 1
                usd_mids.append((usd_lo + usd_hi) // 2)

        postings_out.append(
            {
                "title": title,
                "company": company,
                "track": fam_id,
                "seniority": seniority,
                "work_mode": work_mode,
                "region": region,
                "salary_min": lo_val,
                "salary_max": hi_val,
                "currency": currency,
                "url": url,
                "skills": skills_sorted,
            }
        )

    all_skills_ranked = sorted(
        skill_cat_map.keys(),
        key=lambda s: (-skill_counts[s], s),
    )
    all_skills_meta = [
        {
            "name": sname,
            "cat": skill_cat_map[sname][0],
            "cat_label": skill_cat_map[sname][1],
            "count": skill_counts[sname],
            "weight": SKILL_WEIGHTS.get(sname, 1.0),
        }
        for sname in all_skills_ranked
    ]

    tracks_meta = [
        {
            "id": fid,
            "label": FAMILY_CANONICAL[fid],
            "short_label": FAMILY_CANONICAL[fid].split("·", 1)[-1].strip(),
            "count": track_counts[fid],
        }
        for fid in TECHNICAL_TRACK_IDS
    ]

    ordered_seniorities = [s for s in SENIORITY_ORDER if seniority_counts[s] > 0]
    for extra in sorted(seniority_counts.keys()):
        if extra not in ordered_seniorities:
            ordered_seniorities.append(extra)
    seniorities_meta = [
        {"name": s, "count": seniority_counts[s]} for s in ordered_seniorities
    ]

    generated_at = str(analytics_data.get("generated_at_utc") or "").strip()
    snapshot_date = generated_at[:10] if len(generated_at) >= 10 else "current snapshot"
    corpus_median_usd = int(round(statistics.median(usd_mids))) if usd_mids else None

    return {
        "schema": "all_market_ai_jobs.profile_matcher.v1",
        "snapshot_date": snapshot_date,
        "generated_at_utc": generated_at,
        "total_postings": len(postings_out),
        "full_jd_postings": full_jd_count,
        "usd_postings": usd_band_count,
        "unspecified_work_mode": work_mode_counts.get("Unspecified", 0),
        "unique_companies": len(companies),
        "corpus_median_usd": corpus_median_usd,
        "category_weights": CATEGORY_WEIGHTS,
        "skill_weights": SKILL_WEIGHTS,
        "tracks": tracks_meta,
        "seniorities": seniorities_meta,
        "work_modes": [
            {"name": wm, "count": work_mode_counts.get(wm, 0)} for wm in WORK_MODES
        ],
        "top_skills": all_skills_meta[:24],
        "all_skills": all_skills_meta,
        "presets": TRACK_PRESETS,
        "postings": postings_out,
    }


def render_matcher_html(payload: dict[str, Any]) -> str:
    """Render the self-contained, zero-CDN Signal Desk Profile-to-Live-Job Matcher page."""
    embedded_json = _safe_json_for_html(payload)
    total_postings = int(payload["total_postings"])
    full_jd_postings = int(payload["full_jd_postings"])
    usd_postings = int(payload["usd_postings"])
    unique_companies = int(payload["unique_companies"])
    unspec_wm = int(payload["unspecified_work_mode"])
    snapshot_date = str(payload["snapshot_date"])
    corpus_median = payload["corpus_median_usd"]
    corpus_median_fmt = f"${corpus_median:,}" if corpus_median else "N/A"

    track_options_html = [
        f'<option value="All">All Tracks (JF01&ndash;JF12 &middot; {total_postings:,} postings)</option>'
    ]
    for tm in payload["tracks"]:
        track_options_html.append(
            f'<option value="{html.escape(tm["id"])}">{html.escape(tm["label"])} ({tm["count"]:,})</option>'
        )

    seniority_options_html = [
        f'<option value="All">All Seniority Levels ({total_postings:,})</option>'
    ]
    for sm in payload["seniorities"]:
        seniority_options_html.append(
            f'<option value="{html.escape(sm["name"])}">{html.escape(sm["name"])} ({sm["count"]:,})</option>'
        )

    work_mode_options_html = [
        f'<option value="All">All Work Modes ({total_postings:,})</option>'
    ]
    for wm in payload["work_modes"]:
        work_mode_options_html.append(
            f'<option value="{html.escape(wm["name"])}">{html.escape(wm["name"])} ({wm["count"]:,})</option>'
        )

    preset_buttons_html = []
    for pr in payload["presets"]:
        preset_buttons_html.append(
            f'<button type="button" class="preset-btn" data-preset="{html.escape(pr["id"])}">'
            f'<span class="preset-track">{html.escape(pr["track"])}</span> '
            f'{html.escape(pr["label"])}</button>'
        )

    # Static noscript preview of sample postings
    noscript_rows = []
    for p in payload["postings"][:15]:
        sal_str = "Undisclosed"
        if p["salary_min"] and p["salary_max"] and p["currency"]:
            sal_str = f"{p['currency']} {p['salary_min']:,}&ndash;{p['salary_max']:,}"
        sk_preview = ", ".join(p["skills"][:5]) if p["skills"] else "No canonical tags"
        noscript_rows.append(
            f"<li><strong>{html.escape(p['title'])}</strong> &mdash; {html.escape(p['company'])} "
            f"[{html.escape(p['track'])} &middot; {html.escape(p['seniority'])} &middot; {html.escape(p['work_mode'])}] "
            f"&middot; {sal_str} &middot; Skills: {html.escape(sk_preview)}</li>"
        )
    noscript_html = "\n".join(noscript_rows)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Signal Desk &middot; Interactive Profile-to-Live-Job Matcher</title>
<meta name="description" content="Zero-CDN Signal Desk interactive Profile-to-Live-Job Matcher backed by {total_postings:,} live AI job postings ({full_jd_postings:,} full JDs, {usd_postings:,} disclosed USD salary bands).">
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

*, *::before, *::after {{
  box-sizing: border-box;
}}

html {{
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
}}

body {{
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  min-height: 100vh;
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
  padding: 0 20px;
}}

/* Topbar */
.topbar {{
  position: sticky;
  top: 0;
  z-index: 30;
  background: rgba(243, 237, 226, 0.95);
  border-bottom: 1px solid var(--rule);
  backdrop-filter: blur(6px);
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
  width: 28px;
  height: 28px;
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
  padding: 6px 11px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease;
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
  border-bottom: 1px solid var(--rule);
}}

.eyebrow {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.12em;
  color: var(--rust);
  margin-bottom: 8px;
}}

h1 {{
  margin: 0 0 10px;
  font-family: var(--font-serif);
  font-size: clamp(26px, 3.6vw, 38px);
  line-height: 1.15;
  color: var(--ink);
  letter-spacing: -0.015em;
}}

.deck {{
  margin: 0;
  max-width: 82ch;
  color: var(--ink-muted);
  font-size: 15.5px;
}}

.meta-strip {{
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 16px;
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
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin: 20px 0;
}}

@media (max-width: 900px) {{
  .kpi-grid {{
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }}
}}

@media (max-width: 520px) {{
  .kpi-grid {{
    grid-template-columns: 1fr;
  }}
}}

.kpi-card {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 15px 16px;
  box-shadow: var(--shadow);
}}

.kpi-label {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-faint);
  margin-bottom: 6px;
}}

.kpi-value {{
  font-family: var(--font-serif);
  font-size: 24px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.15;
}}

.kpi-value.accent {{
  color: var(--rust);
}}

.kpi-note {{
  margin-top: 5px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}}

.kpi-action-btn {{
  margin-top: 6px;
  padding: 3px 8px;
  border-radius: 5px;
  border: 1px solid var(--rust-border);
  background: var(--rust-soft);
  color: var(--rust-dark);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
}}

.kpi-action-btn:hover {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

/* Panels */
.panel {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 20px;
  margin-bottom: 20px;
  box-shadow: var(--shadow);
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
  font-size: 20px;
  font-weight: 700;
  color: var(--ink);
}}

.panel-sub {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-faint);
}}

/* Presets */
.presets-row {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 16px;
  padding: 12px 14px;
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 7px;
}}

.presets-label {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  margin-right: 4px;
}}

.preset-btn {{
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 11px;
  border-radius: 999px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease;
}}

.preset-btn:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

.preset-btn.active {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

.preset-btn.active .preset-track {{
  background: rgba(250, 246, 238, 0.22);
  color: var(--card);
}}

.preset-track {{
  display: inline-block;
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--card-alt);
  color: var(--rust-dark);
  font-size: 10.5px;
  font-weight: 700;
}}

/* Profile Controls */
.controls-grid {{
  display: grid;
  grid-template-columns: 1.35fr 1fr 0.9fr 1.25fr auto;
  gap: 12px;
  align-items: end;
}}

@media (max-width: 1020px) {{
  .controls-grid {{
    grid-template-columns: 1fr 1fr;
  }}
}}

@media (max-width: 560px) {{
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
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--ink-muted);
  display: flex;
  justify-content: space-between;
  align-items: center;
}}

.field select,
.field input[type="number"],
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
.field input:focus {{
  outline: 2px solid var(--rust);
  outline-offset: 1px;
  border-color: var(--rust);
}}

.salary-controls {{
  display: flex;
  align-items: center;
  gap: 8px;
}}

.salary-controls input[type="range"] {{
  flex: 1;
  accent-color: var(--rust);
  cursor: pointer;
}}

.salary-controls input[type="number"] {{
  width: 108px;
  font-family: var(--font-mono);
  font-size: 12.5px;
  padding: 8px 8px;
}}

.reset-btn {{
  padding: 9px 14px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card-alt);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
}}

.reset-btn:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

/* Skill Chips */
.skills-section {{
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--rule);
}}

.skills-header {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}}

.skills-title {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
}}

.skills-actions {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}}

.mini-btn {{
  padding: 4px 10px;
  border-radius: 5px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink-muted);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
}}

.mini-btn:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

.chips-wrap {{
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}}

.skill-chip {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  border-radius: 999px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.12s ease, border-color 0.12s ease, color 0.12s ease;
}}

.skill-chip:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

.skill-chip.selected {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

.skill-chip .chip-count {{
  font-size: 10.5px;
  padding: 1px 5px;
  border-radius: 999px;
  background: var(--card-alt);
  color: var(--ink-muted);
}}

.skill-chip.selected .chip-count {{
  background: rgba(250, 246, 238, 0.22);
  color: var(--card);
}}

/* Results Toolbar */
.results-toolbar {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}}

.search-inline {{
  min-width: 240px;
  max-width: 340px;
  flex: 1;
}}

.search-inline input {{
  width: 100%;
  padding: 8px 11px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 13px;
}}

/* Job Match Cards */
.matches-list {{
  display: flex;
  flex-direction: column;
  gap: 12px;
}}

.job-card {{
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 8px;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 11px;
  transition: border-color 0.15s ease;
}}

.job-card:hover {{
  border-color: var(--rust-border);
}}

.job-top {{
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}}

.job-id-col {{
  flex: 1;
  min-width: 260px;
}}

.job-rank-row {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 4px;
}}

.rank-badge {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  color: var(--rust-dark);
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  padding: 2px 7px;
  border-radius: 4px;
}}

.track-badge {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  color: var(--ink);
  background: var(--card-alt);
  border: 1px solid var(--rule-strong);
  padding: 2px 7px;
  border-radius: 4px;
}}

.meta-tag {{
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-muted);
  background: var(--card);
  border: 1px solid var(--rule);
  padding: 2px 7px;
  border-radius: 4px;
}}

.job-title {{
  margin: 4px 0 2px;
  font-family: var(--font-serif);
  font-size: 19px;
  font-weight: 700;
  line-height: 1.25;
  color: var(--ink);
}}

.job-company {{
  font-size: 14px;
  font-weight: 600;
  color: var(--ink-muted);
}}

.job-score-col {{
  min-width: 190px;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 5px;
}}

@media (max-width: 680px) {{
  .job-score-col {{
    width: 100%;
    align-items: flex-start;
  }}
}}

.score-row {{
  display: flex;
  align-items: baseline;
  gap: 8px;
}}

.score-num {{
  font-family: var(--font-serif);
  font-size: 24px;
  font-weight: 700;
  color: var(--rust);
  line-height: 1;
}}

.score-label {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-faint);
}}

.score-bar-track {{
  width: 185px;
  max-width: 100%;
  height: 9px;
  border-radius: 999px;
  background: var(--card-alt);
  border: 1px solid var(--rule);
  overflow: hidden;
}}

.score-bar-fill {{
  height: 100%;
  border-radius: 999px;
  background: var(--rust);
  transition: width 0.2s ease;
}}

.salary-badge {{
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--ink);
  background: var(--card);
  border: 1px solid var(--rule-strong);
  padding: 3px 9px;
  border-radius: 5px;
}}

.salary-badge.undisclosed {{
  color: var(--ink-faint);
  font-weight: 500;
  border-color: var(--rule);
}}

/* Skill Breakdown */
.skills-diff {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  padding-top: 8px;
  border-top: 1px dashed var(--rule);
}}

@media (max-width: 720px) {{
  .skills-diff {{
    grid-template-columns: 1fr;
  }}
}}

.diff-col {{
  display: flex;
  flex-direction: column;
  gap: 5px;
}}

.diff-label {{
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--ink-faint);
}}

.pill-list {{
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}}

.pill-matched {{
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  color: var(--rust-dark);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
}}

.pill-missing {{
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--card);
  border: 1px solid var(--rule-strong);
  color: var(--ink-muted);
  font-family: var(--font-mono);
  font-size: 11px;
}}

.pill-none {{
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
  font-style: italic;
}}

/* Card Actions */
.job-actions {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding-top: 8px;
  border-top: 1px solid var(--rule);
}}

.action-group {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}}

.btn-apply {{
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 7px 13px;
  border-radius: 6px;
  background: var(--rust);
  border: 1px solid var(--rust);
  color: var(--card);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
}}

.btn-apply:hover {{
  background: var(--rust-dark);
  border-color: var(--rust-dark);
  color: var(--card);
  text-decoration: none;
}}

.btn-pitch {{
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 7px 12px;
  border-radius: 6px;
  background: var(--card);
  border: 1px solid var(--rule-strong);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  cursor: pointer;
}}

.btn-pitch:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

.btn-pitch.copied {{
  background: var(--rust-soft);
  border-color: var(--rust);
  color: var(--rust-dark);
}}

.overlap-note {{
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}}

.pitch-drawer {{
  display: none;
  margin-top: 4px;
  padding: 12px 14px;
  border-radius: 6px;
  background: var(--card);
  border: 1px solid var(--rust-border);
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink);
  white-space: pre-wrap;
  line-height: 1.5;
}}

.pitch-drawer.open {{
  display: block;
}}

.empty-state {{
  padding: 32px 18px;
  text-align: center;
  background: var(--paper);
  border: 1px dashed var(--rule-strong);
  border-radius: 8px;
  color: var(--ink-muted);
  font-family: var(--font-mono);
  font-size: 12.5px;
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
  .topbar, .presets-row, .controls-grid, .skills-section, .results-toolbar, .btn-pitch {{ display: none !important; }}
  body {{ background: #ffffff; }}
  .panel, .kpi-card, .job-card {{ box-shadow: none; break-inside: avoid; }}
}}
</style>
</head>
<body>

<header class="topbar">
  <div class="wrap topbar-inner">
    <div class="brand">
      <span class="brand-mark">SD</span>
      <span class="brand-name">Signal Desk</span>
      <span class="brand-sub">Profile-to-Live-Job Matcher</span>
    </div>
    <nav class="top-nav" aria-label="Primary Navigation">
      <a class="nav-link" href="index.html">3-Way Web Atlas</a>
      <a class="nav-link" href="digest.html">Market Pulse Digest</a>
      <a class="nav-link" href="interviews.html">12-Track Interviews</a>
      <a class="nav-link" href="comp-benchmark.html">Comp Benchmark</a>
      <a class="nav-link" href="skills.html">Skills Matrix</a>
      <button type="button" class="nav-link primary" id="printBtn">Print / PDF</button>
    </nav>
  </div>
</header>

<main class="wrap">
  <section class="masthead">
    <div class="eyebrow">Signal Desk &middot; Live Role Ranking &amp; Skill-Gap Diagnostics</div>
    <h1>Interactive Profile-to-Live-Job Matcher</h1>
    <p class="deck">
      Score your technical stack, target track (<code>JF01</code>&ndash;<code>JF12</code>), seniority, work mode,
      and base-salary floor against all <strong>{total_postings:,} live AI job postings</strong>
      ({full_jd_postings:,} full JDs, {usd_postings:,} disclosed USD salary bands) across {unique_companies:,} hiring companies.
      Inspect matched skills vs. missing skill gaps, jump directly to live applications, and copy a tailored outreach pitch in one click.
    </p>
    <div class="meta-strip">
      <span class="meta-pill">Live Corpus: <strong>{total_postings:,} postings</strong></span>
      <span class="meta-pill">Full JDs: <strong>{full_jd_postings:,}</strong></span>
      <span class="meta-pill">Disclosed USD Bands: <strong>{usd_postings:,} (Median {corpus_median_fmt})</strong></span>
      <span class="meta-pill">Scoring Model: <strong>Weighted Skill Overlap (matcher.py)</strong></span>
      <span class="meta-pill">Snapshot: <strong>{html.escape(snapshot_date)}</strong></span>
    </div>
  </section>

  <section class="kpi-grid" aria-label="Live Match Summary">
    <div class="kpi-card">
      <div class="kpi-label">Filtered Live Pool</div>
      <div class="kpi-value" id="kpiPool">{total_postings:,}</div>
      <div class="kpi-note" id="kpiPoolNote">Showing Top 30 ranked matches</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Best Match Score</div>
      <div class="kpi-value accent" id="kpiTopScore">&mdash;</div>
      <div class="kpi-note" id="kpiTopRole">Select skills or a track preset</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Top-30 USD Base Median</div>
      <div class="kpi-value accent" id="kpiMedianUsd">&mdash;</div>
      <div class="kpi-note" id="kpiMedianNote">Across matched USD bands</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Top Missing Skill Gap</div>
      <div class="kpi-value" id="kpiTopGap">&mdash;</div>
      <div class="kpi-note" id="kpiTopGapNote">Most frequent gap in Top 30</div>
      <button type="button" class="kpi-action-btn" id="addGapBtn" style="display:none;">+ Add to Profile</button>
    </div>
  </section>

  <section class="panel" aria-label="Interactive Profile Builder">
    <div class="panel-head">
      <h2 class="panel-title">Profile Builder</h2>
      <span class="panel-sub" id="profileStatus">Weights: Cloud/AI 1.0x &middot; Legacy 1.15x &middot; Compliance 1.25x</span>
    </div>

    <div class="presets-row" role="group" aria-label="Quick Track Presets">
      <span class="presets-label">Track Presets:</span>
      {"".join(preset_buttons_html)}
    </div>

    <div class="controls-grid">
      <div class="field">
        <label for="trackSelect">Target Track (JF01&ndash;JF12)</label>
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
        <label for="salaryRange">
          <span>Min Base Salary (USD)</span>
          <span id="salaryReadout" style="color: var(--rust);">$0+</span>
        </label>
        <div class="salary-controls">
          <input id="salaryRange" type="range" min="0" max="350000" step="10000" value="0" aria-label="Minimum base salary USD slider">
          <input id="salaryInput" type="number" min="0" max="500000" step="5000" value="0" aria-label="Minimum base salary USD input">
        </div>
      </div>
      <button type="button" class="reset-btn" id="resetBtn">Reset</button>
    </div>

    <div class="skills-section">
      <div class="skills-header">
        <span class="skills-title" id="skillsHeading">Clickable Skill Chips (Top 24 Corpus Skills &middot; 0 selected)</span>
        <div class="skills-actions">
          <button type="button" class="mini-btn" id="toggleAllSkillsBtn">Show All 34 Tracked Skills</button>
          <button type="button" class="mini-btn" id="clearSkillsBtn">Clear Skills</button>
        </div>
      </div>
      <div class="chips-wrap" id="skillChips" role="group" aria-label="Skill Selection Chips"></div>
    </div>
  </section>

  <section class="panel" aria-label="Top 30 Best-Fit Live Openings">
    <div class="panel-head">
      <h2 class="panel-title">Top 30 Best-Fit Live Openings</h2>
      <span class="panel-sub" id="resultsSummary">Ranking live openings...</span>
    </div>

    <div class="results-toolbar">
      <div class="search-inline">
        <input id="keywordInput" type="search" placeholder="Filter results by company, title, or region..." autocomplete="off">
      </div>
      <span class="panel-sub" id="activeFiltersNote">All tracks &middot; All seniorities &middot; All work modes</span>
    </div>

    <div class="matches-list" id="matchesList">
      <div class="empty-state">Loading live postings...</div>
    </div>
  </section>

  <noscript>
    <section class="panel">
      <h2 class="panel-title">Static Preview (JavaScript Disabled)</h2>
      <p>Sample live openings from the {total_postings:,}-posting corpus:</p>
      <ul>
        {noscript_html}
      </ul>
    </section>
  </noscript>

  <section class="boundary-box" aria-label="What This Does Not Show">
    <h2>What This Does Not Show</h2>
    <ul class="boundary-list">
      <li><strong>Deterministic Keyword Overlap, Not Hiring Probability:</strong> Match Score % implements the weighted overlap formula from <code>matcher.py</code> (55% posting-skill coverage + 45% candidate-skill coverage, weighted 1.0&times; Cloud/AI, 1.15&times; Legacy Enterprise, 1.25&times; Compliance). It does not predict interview callbacks, ATS pass rates, or recruiter preferences.</li>
      <li><strong>34 Canonical Regex Patterns Only:</strong> Skills are extracted deterministically from titles and full JD text ({full_jd_postings:,} of {total_postings:,} postings have full JDs) using <code>extractor.py</code>. Niche libraries, domain papers, or unstated team requirements outside those 34 patterns are not scored.</li>
      <li><strong>Disclosed Base Salary Bands Only ({usd_postings:,} USD Postings):</strong> Setting a Min Base Salary above <code>$0</code> filters exclusively to postings with disclosed USD base bands whose range meets or exceeds your floor. Postings without disclosed salaries or in non-USD currencies are excluded when a USD floor is active; equity and bonuses are not included.</li>
      <li><strong>Work Mode Gaps:</strong> {unspec_wm:,} of {total_postings:,} live postings do not explicitly state Remote, Hybrid, or Onsite in their feed metadata (labeled <code>Unspecified</code>). Filtering to a specific work mode hides those unspecified listings.</li>
      <li><strong>Outreach Pitch Is a Starting Draft:</strong> The 1-click Copy Outreach Pitch generates a structured plain-text template from your selected skills and the posting&rsquo;s metadata. Replace placeholder details with concrete shipped metrics before contacting a hiring manager.</li>
    </ul>
  </section>

  <footer class="page-footer">
    <div>Signal Desk &middot; Zero-CDN Static Telemetry &middot; Snapshot {html.escape(snapshot_date)}</div>
    <div class="footer-links">
      <a class="footer-pill" href="index.html">3-Way Web Atlas</a>
      <a class="footer-pill" href="digest.html">Market Pulse Digest</a>
      <a class="footer-pill" href="interviews.html">12-Track Interviews</a>
      <a class="footer-pill" href="comp-benchmark.html">Comp Benchmark</a>
      <a class="footer-pill" href="skills.html">Skills Matrix</a>
    </div>
  </footer>
</main>

<script id="matcherData" type="application/json">{embedded_json}</script>
<script>
(function () {{
  "use strict";

  var dataEl = document.getElementById("matcherData");
  if (!dataEl) {{
    return;
  }}
  var DATA = JSON.parse(dataEl.textContent || "{{}}");
  var POSTINGS = Array.isArray(DATA.postings) ? DATA.postings : [];
  var SKILL_WEIGHTS = DATA.skill_weights || {{}};
  var TOP_SKILLS = Array.isArray(DATA.top_skills) ? DATA.top_skills : [];
  var ALL_SKILLS = Array.isArray(DATA.all_skills) ? DATA.all_skills : [];
  var PRESETS = Array.isArray(DATA.presets) ? DATA.presets : [];

  var TRACK_LABELS = {{}};
  (DATA.tracks || []).forEach(function (t) {{
    TRACK_LABELS[t.id] = t.label;
  }});

  var state = {{
    track: "All",
    seniority: "All",
    workMode: "All",
    minSalary: 0,
    keyword: "",
    selectedSkills: ["Python", "AWS / Bedrock", "PyTorch"],
    activePreset: "",
    showAllSkills: false,
    topGapSkill: ""
  }};

  var trackSelect = document.getElementById("trackSelect");
  var senioritySelect = document.getElementById("senioritySelect");
  var workModeSelect = document.getElementById("workModeSelect");
  var salaryRange = document.getElementById("salaryRange");
  var salaryInput = document.getElementById("salaryInput");
  var salaryReadout = document.getElementById("salaryReadout");
  var keywordInput = document.getElementById("keywordInput");
  var skillChipsEl = document.getElementById("skillChips");
  var skillsHeadingEl = document.getElementById("skillsHeading");
  var toggleAllSkillsBtn = document.getElementById("toggleAllSkillsBtn");
  var clearSkillsBtn = document.getElementById("clearSkillsBtn");
  var resetBtn = document.getElementById("resetBtn");
  var matchesListEl = document.getElementById("matchesList");
  var resultsSummaryEl = document.getElementById("resultsSummary");
  var activeFiltersNoteEl = document.getElementById("activeFiltersNote");
  var kpiPoolEl = document.getElementById("kpiPool");
  var kpiPoolNoteEl = document.getElementById("kpiPoolNote");
  var kpiTopScoreEl = document.getElementById("kpiTopScore");
  var kpiTopRoleEl = document.getElementById("kpiTopRole");
  var kpiMedianUsdEl = document.getElementById("kpiMedianUsd");
  var kpiMedianNoteEl = document.getElementById("kpiMedianNote");
  var kpiTopGapEl = document.getElementById("kpiTopGap");
  var kpiTopGapNoteEl = document.getElementById("kpiTopGapNote");
  var addGapBtn = document.getElementById("addGapBtn");
  var printBtn = document.getElementById("printBtn");

  function esc(str) {{
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function fmtUsd(n) {{
    if (n == null || isNaN(n)) {{
      return "N/A";
    }}
    return "$" + Math.round(n).toLocaleString("en-US");
  }}

  function fmtSalaryRange(p) {{
    if (p.salary_min == null && p.salary_max == null) {{
      return {{ text: "Salary Undisclosed", disclosed: false }};
    }}
    var curr = p.currency || "USD";
    var lo = p.salary_min != null ? p.salary_min : p.salary_max;
    var hi = p.salary_max != null ? p.salary_max : p.salary_min;
    if (curr === "USD") {{
      if (lo === hi) {{
        return {{ text: fmtUsd(lo) + " USD base", disclosed: true }};
      }}
      return {{ text: fmtUsd(lo) + " \u2013 " + fmtUsd(hi) + " USD", disclosed: true }};
    }}
    if (lo === hi) {{
      return {{ text: curr + " " + Math.round(lo).toLocaleString("en-US"), disclosed: true }};
    }}
    return {{
      text: curr + " " + Math.round(lo).toLocaleString("en-US") + " \u2013 " + Math.round(hi).toLocaleString("en-US"),
      disclosed: true
    }};
  }}

  function getUsdMidpoint(p) {{
    if (p.currency !== "USD") {{
      return null;
    }}
    if (p.salary_min == null && p.salary_max == null) {{
      return null;
    }}
    var lo = p.salary_min != null ? p.salary_min : p.salary_max;
    var hi = p.salary_max != null ? p.salary_max : p.salary_min;
    if (lo >= 25000 && hi <= 950000 && lo <= hi) {{
      return Math.round((lo + hi) / 2);
    }}
    return null;
  }}

  function medianInt(arr) {{
    if (!arr.length) {{
      return null;
    }}
    var copy = arr.slice().sort(function (a, b) {{ return a - b; }});
    var mid = Math.floor(copy.length / 2);
    if (copy.length % 2 === 1) {{
      return copy[mid];
    }}
    return Math.round((copy[mid - 1] + copy[mid]) / 2);
  }}

  function buildOutreachPitch(job, matched, missing) {{
    var trackName = TRACK_LABELS[job.track] || job.track;
    var matchedText = matched.length ? matched.slice(0, 5).join(", ") : "production AI engineering";
    var gapLine = missing.length
      ? "I also noted your stack calls for " + missing.slice(0, 2).join(" and ") + "; I am ready to ramp quickly on those workflows from day one."
      : "My background covers the core technical stack listed in the posting.";
    var salNote = "";
    if (job.currency === "USD" && job.salary_min && job.salary_max) {{
      salNote = " (disclosed range " + fmtUsd(job.salary_min) + "-" + fmtUsd(job.salary_max) + " USD)";
    }}
    return [
      "Subject: " + job.title + " at " + job.company + " (" + job.track + ")",
      "",
      "Hi " + job.company + " Hiring Team,",
      "",
      "I am reaching out regarding the " + job.title + " opening" + salNote + " under " + trackName + ".",
      "My hands-on production experience aligns directly with your listed requirements in " + matchedText + ".",
      gapLine,
      "",
      "Happy to share a concise architecture note or walk through relevant shipped systems during a brief intro call.",
      "",
      "Best regards,",
      "[Your Name] | [Portfolio / GitHub URL]"
    ].join("\\n");
  }}

  function copyText(text, btn) {{
    function markCopied() {{
      var orig = btn.getAttribute("data-orig") || "Copy Outreach Pitch";
      btn.setAttribute("data-orig", orig);
      btn.textContent = "Copied Pitch";
      btn.classList.add("copied");
      window.setTimeout(function () {{
        btn.textContent = orig;
        btn.classList.remove("copied");
      }}, 1800);
    }}

    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(text).then(markCopied).catch(function () {{
        fallbackCopy(text, markCopied);
      }});
    }} else {{
      fallbackCopy(text, markCopied);
    }}
  }}

  function fallbackCopy(text, onDone) {{
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {{
      document.execCommand("copy");
      onDone();
    }} catch (_e) {{
      // Clipboard blocked; preview drawer remains available.
    }}
    document.body.removeChild(ta);
  }}

  function renderSkillChips() {{
    var selectedSet = Object.create(null);
    state.selectedSkills.forEach(function (s) {{ selectedSet[s] = true; }});

    var list = state.showAllSkills ? ALL_SKILLS : TOP_SKILLS.slice();
    if (!state.showAllSkills) {{
      var inList = Object.create(null);
      list.forEach(function (item) {{ inList[item.name] = true; }});
      ALL_SKILLS.forEach(function (item) {{
        if (selectedSet[item.name] && !inList[item.name]) {{
          list.push(item);
        }}
      }});
    }}

    var countLabel = state.showAllSkills ? "All " + ALL_SKILLS.length + " Tracked Skills" : "Top 24 Corpus Skills";
    skillsHeadingEl.textContent =
      "Clickable Skill Chips (" + countLabel + " \u00b7 " + state.selectedSkills.length + " selected)";
    toggleAllSkillsBtn.textContent = state.showAllSkills
      ? "Show Top 24 Skills"
      : "Show All " + ALL_SKILLS.length + " Tracked Skills";

    var htmlParts = list.map(function (sk) {{
      var isSel = Boolean(selectedSet[sk.name]);
      return (
        '<button type="button" class="skill-chip' + (isSel ? " selected" : "") + '" ' +
        'data-skill="' + esc(sk.name) + '" aria-pressed="' + (isSel ? "true" : "false") + '">' +
        '<span>' + esc(sk.name) + '</span>' +
        '<span class="chip-count">' + sk.count + '</span>' +
        '</button>'
      );
    }});
    skillChipsEl.innerHTML = htmlParts.join("");
  }}

  function updatePresetButtons() {{
    var btns = document.querySelectorAll(".preset-btn");
    btns.forEach(function (btn) {{
      var id = btn.getAttribute("data-preset") || "";
      btn.classList.toggle("active", id === state.activePreset);
    }});
  }}

  function scoreAndRender() {{
    var selectedSet = Object.create(null);
    state.selectedSkills.forEach(function (s) {{ selectedSet[s] = true; }});
    var candCount = Math.max(state.selectedSkills.length, 1);
    var hasSkills = state.selectedSkills.length > 0;
    var kw = state.keyword.trim().toLowerCase();

    var filtered = [];
    for (var i = 0; i < POSTINGS.length; i++) {{
      var p = POSTINGS[i];
      if (state.track !== "All" && p.track !== state.track) {{
        continue;
      }}
      if (state.seniority !== "All" && p.seniority !== state.seniority) {{
        continue;
      }}
      if (state.workMode !== "All" && p.work_mode !== state.workMode) {{
        continue;
      }}
      if (state.minSalary > 0) {{
        if (p.currency !== "USD") {{
          continue;
        }}
        var upper = p.salary_max != null ? p.salary_max : p.salary_min;
        if (upper == null || upper < state.minSalary) {{
          continue;
        }}
      }}
      if (kw) {{
        var hay = (p.title + " " + p.company + " " + p.region + " " + p.track + " " + p.skills.join(" ")).toLowerCase();
        if (hay.indexOf(kw) === -1) {{
          continue;
        }}
      }}

      var pSkills = p.skills || [];
      var matched = [];
      var missing = [];
      var matchedWeight = 0;
      var totalWeight = 0;

      for (var j = 0; j < pSkills.length; j++) {{
        var sk = pSkills[j];
        var w = SKILL_WEIGHTS[sk] || 1.0;
        totalWeight += w;
        if (selectedSet[sk]) {{
          matched.push(sk);
          matchedWeight += w;
        }} else {{
          missing.push(sk);
        }}
      }}

      var overlapPct = 0;
      var matchScore = 0;
      if (hasSkills && pSkills.length > 0 && matched.length > 0) {{
        overlapPct = Math.round((1000 * matched.length) / pSkills.length) / 10;
        var weightedOverlap = totalWeight > 0 ? matchedWeight / totalWeight : 0;
        var candCov = matched.length / candCount;
        matchScore = Math.round(1000 * (0.55 * weightedOverlap + 0.45 * candCov)) / 10;
        if (matchScore > 100) {{
          matchScore = 100;
        }}
      }}

      filtered.push({{
        posting: p,
        matched: matched,
        missing: missing,
        overlapPct: overlapPct,
        matchScore: matchScore,
        usdMid: getUsdMidpoint(p)
      }});
    }}

    filtered.sort(function (a, b) {{
      if (b.matchScore !== a.matchScore) {{
        return b.matchScore - a.matchScore;
      }}
      if (b.matched.length !== a.matched.length) {{
        return b.matched.length - a.matched.length;
      }}
      if (b.overlapPct !== a.overlapPct) {{
        return b.overlapPct - a.overlapPct;
      }}
      var bSal = b.usdMid || 0;
      var aSal = a.usdMid || 0;
      if (bSal !== aSal) {{
        return bSal - aSal;
      }}
      var cCmp = a.posting.company.toLowerCase().localeCompare(b.posting.company.toLowerCase());
      if (cCmp !== 0) {{
        return cCmp;
      }}
      return a.posting.title.toLowerCase().localeCompare(b.posting.title.toLowerCase());
    }});

    var top30 = filtered.slice(0, 30);

    // Update KPIs
    kpiPoolEl.textContent = filtered.length.toLocaleString("en-US");
    kpiPoolNoteEl.textContent =
      "Showing Top " + top30.length + " of " + filtered.length.toLocaleString("en-US") + " matching roles";

    if (top30.length > 0 && hasSkills) {{
      kpiTopScoreEl.textContent = top30[0].matchScore.toFixed(1) + "%";
      kpiTopRoleEl.textContent = top30[0].posting.company + " \u00b7 " + top30[0].posting.title;
    }} else if (top30.length > 0) {{
      kpiTopScoreEl.textContent = "0.0%";
      kpiTopRoleEl.textContent = "Select skill chips to compute weighted overlap";
    }} else {{
      kpiTopScoreEl.textContent = "\u2014";
      kpiTopRoleEl.textContent = "No postings match current filters";
    }}

    var topUsdMids = [];
    var gapCounts = Object.create(null);
    top30.forEach(function (item) {{
      if (item.usdMid != null) {{
        topUsdMids.push(item.usdMid);
      }}
      item.missing.forEach(function (ms) {{
        gapCounts[ms] = (gapCounts[ms] || 0) + 1;
      }});
    }});

    var medUsd = medianInt(topUsdMids);
    if (medUsd != null) {{
      kpiMedianUsdEl.textContent = fmtUsd(medUsd);
      kpiMedianNoteEl.textContent = "Across n=" + topUsdMids.length + " USD bands in Top " + top30.length;
    }} else {{
      kpiMedianUsdEl.textContent = "N/A";
      kpiMedianNoteEl.textContent = "No disclosed USD bands in Top " + top30.length;
    }}

    var topGapName = "";
    var topGapCount = 0;
    Object.keys(gapCounts).forEach(function (k) {{
      if (gapCounts[k] > topGapCount || (gapCounts[k] === topGapCount && k < topGapName)) {{
        topGapName = k;
        topGapCount = gapCounts[k];
      }}
    }});
    state.topGapSkill = topGapName;
    if (topGapName) {{
      kpiTopGapEl.textContent = topGapName;
      kpiTopGapNoteEl.textContent = "Appears in " + topGapCount + " of Top " + top30.length + " openings";
      addGapBtn.style.display = "inline-block";
    }} else {{
      kpiTopGapEl.textContent = "\u2014";
      kpiTopGapNoteEl.textContent = top30.length ? "Zero skill gaps in Top " + top30.length : "No matching roles";
      addGapBtn.style.display = "none";
    }}

    // Summary notes
    var filterSummary = [
      state.track === "All" ? "All tracks" : state.track,
      state.seniority === "All" ? "All seniorities" : state.seniority,
      state.workMode === "All" ? "All work modes" : state.workMode,
      state.minSalary > 0 ? "Min " + fmtUsd(state.minSalary) + " USD" : "Any salary"
    ].join(" \u00b7 ");
    activeFiltersNoteEl.textContent = filterSummary;
    resultsSummaryEl.textContent =
      "Top " + top30.length + " ranked from " + filtered.length.toLocaleString("en-US") +
      " filtered postings (" + state.selectedSkills.length + " profile skills)";

    if (!top30.length) {{
      matchesListEl.innerHTML =
        '<div class="empty-state">No live postings match all active filters. Try lowering the Min Base Salary floor, switching Work Mode to All, or clearing the keyword filter.</div>';
      return;
    }}

    var cardsHtml = top30.map(function (item, idx) {{
      var p = item.posting;
      var sal = fmtSalaryRange(p);
      var barW = Math.max(0, Math.min(100, item.matchScore));
      var matchedHtml = item.matched.length
        ? item.matched.map(function (s) {{ return '<span class="pill-matched">' + esc(s) + '</span>'; }}).join("")
        : '<span class="pill-none">No direct skill tag overlap</span>';
      var missingHtml = item.missing.length
        ? item.missing.map(function (s) {{ return '<span class="pill-missing">' + esc(s) + '</span>'; }}).join("")
        : '<span class="pill-none">No missing tracked skill tags</span>';
      var pitchText = buildOutreachPitch(p, item.matched, item.missing);
      var applyHtml = p.url
        ? '<a class="btn-apply" href="' + esc(p.url) + '" target="_blank" rel="noopener noreferrer">Apply Direct &rarr;</a>'
        : '<span class="meta-tag">No direct URL</span>';

      return (
        '<article class="job-card" data-idx="' + idx + '">' +
          '<div class="job-top">' +
            '<div class="job-id-col">' +
              '<div class="job-rank-row">' +
                '<span class="rank-badge">#' + (idx + 1) + '</span>' +
                '<span class="track-badge">' + esc(p.track) + '</span>' +
                '<span class="meta-tag">' + esc(p.seniority) + '</span>' +
                '<span class="meta-tag">' + esc(p.work_mode) + '</span>' +
                '<span class="meta-tag">' + esc(p.region) + '</span>' +
              '</div>' +
              '<h3 class="job-title">' + esc(p.title) + '</h3>' +
              '<div class="job-company">' + esc(p.company) + '</div>' +
            '</div>' +
            '<div class="job-score-col">' +
              '<div class="score-row">' +
                '<span class="score-num">' + item.matchScore.toFixed(1) + '%</span>' +
                '<span class="score-label">Match Score</span>' +
              '</div>' +
              '<div class="score-bar-track" aria-label="Match score ' + item.matchScore.toFixed(1) + ' percent">' +
                '<div class="score-bar-fill" style="width:' + barW.toFixed(1) + '%;"></div>' +
              '</div>' +
              '<div class="salary-badge' + (sal.disclosed ? "" : " undisclosed") + '">' + esc(sal.text) + '</div>' +
            '</div>' +
          '</div>' +
          '<div class="skills-diff">' +
            '<div class="diff-col">' +
              '<div class="diff-label">Matched Skills (' + item.matched.length + ')</div>' +
              '<div class="pill-list">' + matchedHtml + '</div>' +
            '</div>' +
            '<div class="diff-col">' +
              '<div class="diff-label">Missing Skill Gaps (' + item.missing.length + ')</div>' +
              '<div class="pill-list">' + missingHtml + '</div>' +
            '</div>' +
          '</div>' +
          '<div class="job-actions">' +
            '<div class="action-group">' +
              applyHtml +
              '<button type="button" class="btn-pitch" data-action="copy-pitch" data-idx="' + idx + '">Copy Outreach Pitch</button>' +
              '<button type="button" class="mini-btn" data-action="toggle-pitch" data-idx="' + idx + '">Preview Pitch</button>' +
            '</div>' +
            '<span class="overlap-note">JD Tag Overlap: ' + item.overlapPct.toFixed(1) + '% (' + item.matched.length + '/' + p.skills.length + ' tags)</span>' +
          '</div>' +
          '<div class="pitch-drawer" id="pitch-' + idx + '">' + esc(pitchText) + '</div>' +
        '</article>'
      );
    }});

    matchesListEl.innerHTML = cardsHtml.join("");
  }}

  function syncSalary(val) {{
    var num = parseInt(val, 10);
    if (isNaN(num) || num < 0) {{
      num = 0;
    }}
    state.minSalary = num;
    salaryInput.value = String(num);
    salaryRange.value = String(Math.min(num, 350000));
    salaryReadout.textContent = num > 0 ? fmtUsd(num) + "+" : "$0+";
  }}

  // Event listeners
  trackSelect.addEventListener("change", function () {{
    state.track = trackSelect.value;
    state.activePreset = "";
    updatePresetButtons();
    scoreAndRender();
  }});

  senioritySelect.addEventListener("change", function () {{
    state.seniority = senioritySelect.value;
    scoreAndRender();
  }});

  workModeSelect.addEventListener("change", function () {{
    state.workMode = workModeSelect.value;
    scoreAndRender();
  }});

  salaryRange.addEventListener("input", function () {{
    syncSalary(salaryRange.value);
    scoreAndRender();
  }});

  salaryInput.addEventListener("input", function () {{
    syncSalary(salaryInput.value);
    scoreAndRender();
  }});

  keywordInput.addEventListener("input", function () {{
    state.keyword = keywordInput.value;
    scoreAndRender();
  }});

  skillChipsEl.addEventListener("click", function (ev) {{
    var btn = ev.target.closest(".skill-chip");
    if (!btn) {{
      return;
    }}
    var sk = btn.getAttribute("data-skill");
    if (!sk) {{
      return;
    }}
    var pos = state.selectedSkills.indexOf(sk);
    if (pos >= 0) {{
      state.selectedSkills.splice(pos, 1);
    }} else {{
      state.selectedSkills.push(sk);
    }}
    state.activePreset = "";
    updatePresetButtons();
    renderSkillChips();
    scoreAndRender();
  }});

  document.querySelectorAll(".preset-btn").forEach(function (btn) {{
    btn.addEventListener("click", function () {{
      var pid = btn.getAttribute("data-preset");
      var preset = PRESETS.find(function (p) {{ return p.id === pid; }});
      if (!preset) {{
        return;
      }}
      state.activePreset = preset.id;
      state.track = preset.track || "All";
      state.seniority = preset.seniority || "All";
      state.workMode = preset.work_mode || "All";
      syncSalary(preset.min_salary || 0);
      state.selectedSkills = (preset.skills || []).slice();
      trackSelect.value = state.track;
      senioritySelect.value = state.seniority;
      workModeSelect.value = state.workMode;
      updatePresetButtons();
      renderSkillChips();
      scoreAndRender();
    }});
  }});

  toggleAllSkillsBtn.addEventListener("click", function () {{
    state.showAllSkills = !state.showAllSkills;
    renderSkillChips();
  }});

  clearSkillsBtn.addEventListener("click", function () {{
    state.selectedSkills = [];
    state.activePreset = "";
    updatePresetButtons();
    renderSkillChips();
    scoreAndRender();
  }});

  resetBtn.addEventListener("click", function () {{
    state.track = "All";
    state.seniority = "All";
    state.workMode = "All";
    state.keyword = "";
    state.activePreset = "";
    state.selectedSkills = ["Python", "AWS / Bedrock", "PyTorch"];
    trackSelect.value = "All";
    senioritySelect.value = "All";
    workModeSelect.value = "All";
    keywordInput.value = "";
    syncSalary(0);
    updatePresetButtons();
    renderSkillChips();
    scoreAndRender();
  }});

  addGapBtn.addEventListener("click", function () {{
    if (state.topGapSkill && state.selectedSkills.indexOf(state.topGapSkill) === -1) {{
      state.selectedSkills.push(state.topGapSkill);
      state.activePreset = "";
      updatePresetButtons();
      renderSkillChips();
      scoreAndRender();
    }}
  }});

  matchesListEl.addEventListener("click", function (ev) {{
    var copyBtn = ev.target.closest("[data-action='copy-pitch']");
    if (copyBtn) {{
      var idx = copyBtn.getAttribute("data-idx");
      var drawer = document.getElementById("pitch-" + idx);
      if (drawer) {{
        copyText(drawer.textContent || "", copyBtn);
      }}
      return;
    }}
    var toggleBtn = ev.target.closest("[data-action='toggle-pitch']");
    if (toggleBtn) {{
      var tidx = toggleBtn.getAttribute("data-idx");
      var tdrawer = document.getElementById("pitch-" + tidx);
      if (tdrawer) {{
        var isOpen = tdrawer.classList.toggle("open");
        toggleBtn.textContent = isOpen ? "Hide Pitch" : "Preview Pitch";
      }}
    }}
  }});

  if (printBtn) {{
    printBtn.addEventListener("click", function () {{
      window.print();
    }});
  }}

  renderSkillChips();
  syncSalary(0);
  scoreAndRender();
}})();
</script>
</body>
</html>
"""


def build_matcher_page(
    db_path: Path = DEFAULT_DB,
    analytics_path: Path = DEFAULT_ANALYTICS,
    out_path: Path = DEFAULT_OUT,
) -> Path:
    payload = build_matcher_payload(db_path=db_path, analytics_path=analytics_path)
    rendered = render_matcher_html(payload)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8", newline="\n")
    print(
        f"[OK] Wrote {out_path} ({len(rendered):,} bytes, "
        f"{payload['total_postings']} live postings, "
        f"{payload['full_jd_postings']} full JDs, "
        f"{payload['usd_postings']} USD bands)"
    )
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build zero-CDN Signal Desk interactive Profile-to-Live-Job Matcher HTML page."
    )
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to all_market_ai_jobs.sqlite")
    parser.add_argument("--analytics", type=Path, default=DEFAULT_ANALYTICS, help="Path to all_market_analytics.json")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output HTML path")
    args = parser.parse_args(argv)
    build_matcher_page(db_path=args.db, analytics_path=args.analytics, out_path=args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
