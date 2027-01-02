"""Build zero-CDN Signal Desk Open-Data & SHA-256 Reproducibility Hub (docs/open-data.html)."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = REPO_ROOT / "docs" / "exports" / "feed_manifest.json"
DEFAULT_STATE = REPO_ROOT / "STATE.json"
DEFAULT_SUMMARY = REPO_ROOT / "docs" / "exports" / "all_market_summary.json"
DEFAULT_OUT = REPO_ROOT / "docs" / "open-data.html"
PAGES_BASE_URL = "https://mehtama1234.github.io/all-market-ai-jobs"

CSV_FIELD_DOCS: tuple[tuple[str, str, str, str], ...] = (
    ("source_name", "string", "No", "Normalized public source identifier (e.g., linkedin_scrapecreators, arbeitnow, jobicy, hn_who_is_hiring)."),
    ("company_name", "string", "No", "Employer name as parsed from the source feed or job description header."),
    ("title", "string", "No", "Raw job posting title used alongside full description text for track classification."),
    ("job_family", "string", "No", "Deterministic JF01-JF12 technical AI career track assignment."),
    ("seniority", "string", "No", "Parsed seniority tier (Staff/Principal, Senior, Mid, Entry/Junior, or Unspecified)."),
    ("vertical", "string", "No", "Industry vertical inferred from employer and description keywords."),
    ("region", "string", "No", "Normalized geographic region (United States, Europe, Global/Remote, etc.)."),
    ("work_mode", "string", "No", "Work arrangement (Remote, Hybrid, On-site, or Unspecified)."),
    ("salary_min", "integer", "Yes", "Lower bound of disclosed annual base salary in whole currency units; empty when undisclosed."),
    ("salary_max", "integer", "Yes", "Upper bound of disclosed annual base salary in whole currency units; empty when undisclosed."),
    ("salary_currency", "string", "Yes", "ISO-4217 currency code (e.g., USD, EUR, GBP) when a salary band is present."),
    ("posted_at", "string", "Yes", "Source publication timestamp (ISO-8601 or Unix epoch normalized at ingestion)."),
    ("url", "string", "No", "Canonical source listing URL for direct verification and application."),
)

JSON_SCHEMA_DOCS: tuple[tuple[str, str, str, str], ...] = (
    ("schema", "string", "all_market_summary.json", "Schema identifier (`all_market_ai_jobs.summary.v1`)."),
    ("generated_at_utc", "string (ISO-8601)", "summary + manifest", "UTC timestamp when public feeds and SHA-256 checksums were generated."),
    ("coverage", "object", "all_market_summary.json", "Aggregate counts: sources audited/ok/blocked, raw items scanned, deduplicated AI postings, full JDs, unique companies, and long-tail share."),
    ("source_receipts", "array[object]", "all_market_summary.json", "Per-source audit log containing endpoint URL, HTTP status, status label, raw items scanned, AI matches, full JDs, latency ms, and check timestamp."),
    ("by_source / by_job_family", "object", "all_market_summary.json", "Posting counts broken down by audited source and JF01-JF12 job family."),
    ("by_seniority / by_work_mode / by_region / by_vertical", "object", "all_market_summary.json", "Cross-sectional market breakdowns across seniority, work mode, geography, and vertical."),
    ("cloud_ai_stack_mentions", "object", "all_market_summary.json", "Keyword frequency counts across 20 tracked AI/ML frameworks, cloud platforms, and inference stacks."),
    ("salary_summary", "object", "all_market_summary.json", "Disclosed USD base salary distribution (count, P25, median, P75, min, max midpoints)."),
    ("trend_deltas", "object", "all_market_summary.json", "Multi-snapshot velocity summary comparing earliest, previous, and latest archived runs."),
    ("files[]", "array[object]", "feed_manifest.json", "Inventory of exported feed artifacts with `name`, `path`, `media_type`, `row_count`, `byte_size`, and 64-hex `sha256` digest."),
)

RECEIPT_SCHEMA_DOCS: tuple[tuple[str, str, str], ...] = (
    ("source_name", "string", "Audited public API or feed identifier."),
    ("endpoint", "string (URL)", "Exact public API endpoint queried during the sweep."),
    ("status / http_status", "string / integer", "Outcome (`ok` or `blocked_antibot`) paired with observed HTTP status code (e.g., 200 or 403)."),
    ("raw_items_scanned", "integer", "Total raw job objects fetched from the endpoint prior to AI filtering and deduplication."),
    ("ai_jobs_matched / jds_with_text", "integer", "AI-matched postings and count with extracted full job description text."),
    ("elapsed_ms / checked_at_utc", "number / ISO-8601", "Wall-clock fetch latency in milliseconds and exact UTC audit timestamp."),
)

DEFAULT_DOCS_DIR = REPO_ROOT / "docs"

PDF_REPORT_SPECS: tuple[dict[str, str], ...] = (
    {
        "name": "ALL_MARKET_PULSE_DIGEST_2027.pdf",
        "title": "All-Market AI Jobs Pulse Digest (2027)",
        "source_html": "digest.html",
        "description": "Letter-format executive summary of the company-agnostic all-market AI hiring census, top tracks, compensation bands, and source audit coverage.",
    },
    {
        "name": "CROSS_CENSUS_REPORT_2027.pdf",
        "title": "Cross-Census Comparison Report (2027)",
        "source_html": "cross-census.html",
        "description": "Letter-format side-by-side analysis comparing the open all-market AI hiring census against the Fortune 1000 AI hiring benchmark.",
    },
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _format_bytes(size: int) -> str:
    if size < 1024:
        return f"{size:,} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KiB"
    return f"{size / (1024 * 1024):.2f} MiB"


def _safe_json_for_html(payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _badge_for_file(name: str) -> str:
    lower = name.lower()
    if lower.endswith(".csv"):
        return "CSV"
    if lower.endswith(".xml"):
        return "ATOM"
    if "manifest" in lower:
        return "SHA-256"
    return "JSON"


def load_open_data_payload(
    manifest_path: Path = DEFAULT_MANIFEST,
    state_path: Path = DEFAULT_STATE,
    summary_path: Path = DEFAULT_SUMMARY,
    docs_dir: Path = DEFAULT_DOCS_DIR,
) -> dict[str, Any]:
    """Load feed_manifest.json, STATE.json, optional all_market_summary.json, and PDF report metadata."""
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing feed manifest: {manifest_path}")
    if not state_path.is_file():
        raise FileNotFoundError(f"Missing STATE.json: {state_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    state = json.loads(state_path.read_text(encoding="utf-8"))
    summary: dict[str, Any] = {}
    if summary_path.is_file():
        summary = json.loads(summary_path.read_text(encoding="utf-8"))

    feeds: list[dict[str, Any]] = []
    for entry in manifest.get("files", []):
        name = str(entry.get("name", ""))
        rel_path = str(entry.get("path", f"exports/{name}"))
        byte_size = int(entry.get("byte_size", 0))
        row_count = int(entry.get("row_count", 0))
        row_unit = "entries" if name.endswith(".xml") else "rows" if name.endswith(".csv") else "postings"
        feeds.append(
            {
                "name": name,
                "path": rel_path,
                "badge": _badge_for_file(name),
                "media_type": str(entry.get("media_type", "application/octet-stream")),
                "description": str(entry.get("description", "")),
                "row_count": row_count,
                "row_label": f"{row_count:,} {row_unit}",
                "byte_size": byte_size,
                "byte_human": _format_bytes(byte_size),
                "sha256": str(entry.get("sha256", "")),
                "schema": str(entry.get("schema", "")),
                "columns": list(entry.get("columns", [])),
            }
        )

    manifest_bytes = manifest_path.stat().st_size
    manifest_sha = _sha256_file(manifest_path)
    feeds.append(
        {
            "name": manifest_path.name,
            "path": f"exports/{manifest_path.name}",
            "badge": "MANIFEST",
            "media_type": "application/json",
            "description": "Machine-readable SHA-256 verification manifest indexing all exported public feeds, exact byte sizes, counts, and schema identifiers.",
            "row_count": len(manifest.get("files", [])),
            "row_label": f"{len(manifest.get('files', []))} indexed feeds",
            "byte_size": manifest_bytes,
            "byte_human": _format_bytes(manifest_bytes),
            "sha256": manifest_sha,
            "schema": str(manifest.get("schema", "all_market_ai_jobs.feeds.v1")),
            "columns": [],
        }
    )

    pdf_reports: list[dict[str, Any]] = []
    for spec in PDF_REPORT_SPECS:
        pdf_path = docs_dir / spec["name"]
        byte_size = pdf_path.stat().st_size if pdf_path.is_file() else 0
        sha256 = _sha256_file(pdf_path) if pdf_path.is_file() else ""
        pdf_reports.append(
            {
                "name": spec["name"],
                "title": spec["title"],
                "path": spec["name"],
                "source_html": spec["source_html"],
                "badge": "PDF",
                "media_type": "application/pdf",
                "description": spec["description"],
                "byte_size": byte_size,
                "byte_human": _format_bytes(byte_size) if byte_size else "Pending export",
                "sha256": sha256,
            }
        )

    counts = manifest.get("counts", {})
    by_source = {str(k): int(v) for k, v in state.get("by_source", {}).items()}
    receipts = summary.get("source_receipts", [])
    total_bytes = sum(int(f["byte_size"]) for f in feeds)

    return {
        "schema": str(manifest.get("schema", "all_market_ai_jobs.feeds.v1")),
        "generated_at_utc": str(manifest.get("generated_at_utc", "")),
        "analytics_generated_at_utc": str(manifest.get("analytics_generated_at_utc", "")),
        "state_updated_at_utc": str(state.get("updated_at_utc", "")),
        "deduplicated_ai_postings": int(counts.get("deduplicated_ai_postings", state.get("deduplicated_ai_postings", 0))),
        "postings_with_full_jd": int(state.get("postings_with_full_jd", 0)),
        "unique_companies": int(counts.get("unique_companies_hiring_ai", state.get("unique_companies", 0))),
        "raw_items_scanned": int(state.get("raw_items_scanned", 0)),
        "sources_audited": int(counts.get("sources_audited", state.get("source_receipts", 0))),
        "trend_snapshots": int(counts.get("trend_snapshots", 0)),
        "atom_feed_entries": int(counts.get("atom_feed_entries", 0)),
        "total_bytes": total_bytes,
        "total_bytes_human": _format_bytes(total_bytes),
        "feeds": feeds,
        "pdf_reports": pdf_reports,
        "by_source": by_source,
        "source_receipts": receipts,
    }


def _build_snippets(payload: dict[str, Any]) -> dict[str, str]:
    feeds = payload["feeds"]
    csv_feed = next((f for f in feeds if f["name"] == "all_market_ai_jobs.csv"), feeds[0])
    json_feed = next((f for f in feeds if f["name"] == "all_market_summary.json"), feeds[0])
    xml_feed = next((f for f in feeds if f["name"] == "ai_jobs_feed.xml"), feeds[0])
    manifest_feed = next((f for f in feeds if f["name"] == "feed_manifest.json"), feeds[-1])

    sha256sums_block = "\n".join(f"{f['sha256']}  {f['name']}" for f in feeds)

    curl_verify = (
        f"# 1. Download all public feeds from GitHub Pages\n"
        f"BASE=\"{PAGES_BASE_URL}/exports\"\n"
        f"curl -fsSL \"$BASE/all_market_ai_jobs.csv\" -o all_market_ai_jobs.csv\n"
        f"curl -fsSL \"$BASE/all_market_summary.json\" -o all_market_summary.json\n"
        f"curl -fsSL \"$BASE/ai_jobs_feed.xml\" -o ai_jobs_feed.xml\n"
        f"curl -fsSL \"$BASE/feed_manifest.json\" -o feed_manifest.json\n\n"
        f"# 2. Verify SHA-256 digests against published manifest\n"
        f"cat <<'EOF' | sha256sum -c -\n"
        f"{csv_feed['sha256']}  all_market_ai_jobs.csv\n"
        f"{json_feed['sha256']}  all_market_summary.json\n"
        f"{xml_feed['sha256']}  ai_jobs_feed.xml\n"
        f"{manifest_feed['sha256']}  feed_manifest.json\n"
        f"EOF"
    )

    python_loader = (
        "import csv\n"
        "import hashlib\n"
        "import sqlite3\n"
        "from pathlib import Path\n\n"
        f"EXPECTED_SHA256 = \"{csv_feed['sha256']}\"\n"
        "csv_path = Path(\"docs/exports/all_market_ai_jobs.csv\")\n\n"
        "# Verify file integrity before loading\n"
        "actual = hashlib.sha256(csv_path.read_bytes()).hexdigest()\n"
        "assert actual == EXPECTED_SHA256, f\"Checksum mismatch: {actual}\"\n\n"
        "# Load CSV into an in-memory SQLite table for deterministic SQL queries\n"
        "conn = sqlite3.connect(\":memory:\")\n"
        "with csv_path.open(\"r\", encoding=\"utf-8\", newline=\"\") as fh:\n"
        "    reader = csv.DictReader(fh)\n"
        "    cols = reader.fieldnames or []\n"
        "    col_defs = \", \".join(f'\"{c}\" TEXT' for c in cols)\n"
        "    conn.execute(f\"CREATE TABLE postings ({col_defs})\")\n"
        "    placeholders = \", \".join(\"?\" for _ in cols)\n"
        "    rows = [tuple(row[c] for c in cols) for row in reader]\n"
        "    conn.executemany(f\"INSERT INTO postings VALUES ({placeholders})\", rows)\n\n"
        "top_families = conn.execute(\n"
        "    \"SELECT job_family, COUNT(*) AS n FROM postings GROUP BY job_family ORDER BY n DESC LIMIT 5\"\n"
        ").fetchall()\n"
        "print(f\"Loaded {len(rows):,} verified postings. Top families:\", top_families)\n"
    )

    atom_url = f"{PAGES_BASE_URL}/exports/ai_jobs_feed.xml"
    atom_snippet = (
        f"# Atom 1.0 subscription URL (latest {payload['atom_feed_entries']} deduplicated AI postings)\n"
        f"{atom_url}\n\n"
        f"# Quick CLI inspection of the latest 5 Atom entries\n"
        f"curl -fsSL \"{atom_url}\" | grep -E '<title>|<updated>' | head -n 12"
    )

    return {
        "sha256sums_block": sha256sums_block,
        "curl_verify": curl_verify,
        "python_loader": python_loader,
        "atom_url": atom_url,
        "atom_snippet": atom_snippet,
    }


def render_open_data_html(payload: dict[str, Any]) -> str:
    snippets = _build_snippets(payload)
    feeds = payload["feeds"]
    receipts = payload["source_receipts"]
    by_source = payload["by_source"]

    feed_cards_html: list[str] = []
    for f in feeds:
        schema_note = (
            f'<span class="meta-chip">Schema: {html.escape(f["schema"])}</span>'
            if f["schema"]
            else ""
        )
        feed_cards_html.append(
            f"""<article class="feed-card">
  <div class="feed-head">
    <div class="feed-title-wrap">
      <span class="feed-badge">{html.escape(f["badge"])}</span>
      <div>
        <h3 class="feed-name">{html.escape(f["name"])}</h3>
        <div class="feed-mime">{html.escape(f["media_type"])}</div>
      </div>
    </div>
    <div class="feed-actions">
      <a class="btn-primary" href="{html.escape(f['path'])}" download="{html.escape(f['name'])}">Download</a>
      <button type="button" class="btn-secondary copy-btn" data-copy-text="{html.escape(f['sha256'])}" data-copy-label="Copy SHA-256">Copy SHA-256</button>
    </div>
  </div>
  <p class="feed-desc">{html.escape(f["description"])}</p>
  <div class="feed-metrics">
    <span class="meta-chip"><strong>{html.escape(f["row_label"])}</strong></span>
    <span class="meta-chip">{f["byte_size"]:,} bytes ({html.escape(f["byte_human"])})</span>
    {schema_note}
  </div>
  <div class="hash-box">
    <span class="hash-label">SHA-256</span>
    <code class="hash-value">{html.escape(f["sha256"])}</code>
  </div>
</article>"""
        )

    csv_rows_html = "\n".join(
        f"""<tr>
  <td class="col-mono"><code>{html.escape(col)}</code></td>
  <td class="col-mono">{html.escape(dtype)}</td>
  <td class="col-mono">{html.escape(nullable)}</td>
  <td>{html.escape(desc)}</td>
</tr>"""
        for col, dtype, nullable, desc in CSV_FIELD_DOCS
    )

    json_rows_html = "\n".join(
        f"""<tr>
  <td class="col-mono"><code>{html.escape(field)}</code></td>
  <td class="col-mono">{html.escape(dtype)}</td>
  <td class="col-mono">{html.escape(artifact)}</td>
  <td>{html.escape(desc)}</td>
</tr>"""
        for field, dtype, artifact, desc in JSON_SCHEMA_DOCS
    )

    receipt_schema_rows_html = "\n".join(
        f"""<tr>
  <td class="col-mono"><code>{html.escape(field)}</code></td>
  <td class="col-mono">{html.escape(dtype)}</td>
  <td>{html.escape(desc)}</td>
</tr>"""
        for field, dtype, desc in RECEIPT_SCHEMA_DOCS
    )

    # Normalize source receipt rows combining summary receipts with STATE.json by_source counts.
    def _state_count_for_source(src_name: str) -> int:
        key = src_name.lower()
        if "linkedin" in key:
            return by_source.get("linkedin_scrapecreators", 0)
        return by_source.get(src_name, by_source.get(key, 0))

    receipt_rows_html: list[str] = []
    if receipts:
        for r in receipts:
            src_name = str(r.get("source_name", ""))
            status = str(r.get("status", "unknown"))
            http_status = int(r.get("http_status", 0))
            raw_scanned = int(r.get("raw_items_scanned", 0))
            dedup_count = _state_count_for_source(src_name)
            jds_text = int(r.get("jds_with_text", 0))
            elapsed_ms = float(r.get("elapsed_ms", 0.0))
            status_cls = "status-pill ok" if status == "ok" else "status-pill blocked"
            status_text = f"{status} ({http_status})" if http_status else status
            receipt_rows_html.append(
                f"""<tr>
  <td class="col-name">{html.escape(src_name)}</td>
  <td><span class="{status_cls}">{html.escape(status_text)}</span></td>
  <td class="num">{raw_scanned:,}</td>
  <td class="num"><strong>{dedup_count:,}</strong></td>
  <td class="num">{jds_text:,}</td>
  <td class="num">{elapsed_ms:,.0f} ms</td>
</tr>"""
            )
    else:
        for src_name, cnt in sorted(by_source.items(), key=lambda kv: kv[1], reverse=True):
            receipt_rows_html.append(
                f"""<tr>
  <td class="col-name">{html.escape(src_name)}</td>
  <td><span class="status-pill ok">ok</span></td>
  <td class="num">&mdash;</td>
  <td class="num"><strong>{cnt:,}</strong></td>
  <td class="num">&mdash;</td>
  <td class="num">&mdash;</td>
</tr>"""
            )

    pdf_reports = payload.get("pdf_reports", [])
    pdf_cards_html: list[str] = []
    for p in pdf_reports:
        size_chip = (
            f'{p["byte_size"]:,} bytes ({html.escape(p["byte_human"])})'
            if p["byte_size"]
            else html.escape(p["byte_human"])
        )
        hash_row = (
            f"""  <div class="hash-box">
    <span class="hash-label">SHA-256</span>
    <code class="hash-value">{html.escape(p["sha256"])}</code>
  </div>"""
            if p["sha256"]
            else ""
        )
        copy_btn = (
            f'<button type="button" class="btn-secondary copy-btn" data-copy-text="{html.escape(p["sha256"])}" data-copy-label="Copy SHA-256">Copy SHA-256</button>'
            if p["sha256"]
            else ""
        )
        pdf_cards_html.append(
            f"""<article class="feed-card">
  <div class="feed-head">
    <div class="feed-title-wrap">
      <span class="feed-badge">{html.escape(p["badge"])}</span>
      <div>
        <h3 class="feed-name">{html.escape(p["name"])}</h3>
        <div class="feed-mime">{html.escape(p["media_type"])} &middot; Letter PDF</div>
      </div>
    </div>
    <div class="feed-actions">
      <a class="btn-primary" href="{html.escape(p["path"])}" download="{html.escape(p["name"])}">Download PDF</a>
      <a class="btn-secondary" href="{html.escape(p["source_html"])}">Web View</a>
      {copy_btn}
    </div>
  </div>
  <p class="feed-desc">{html.escape(p["description"])}</p>
  <div class="feed-metrics">
    <span class="meta-chip"><strong>{html.escape(p["title"])}</strong></span>
    <span class="meta-chip">{size_chip}</span>
    <span class="meta-chip">Source: {html.escape(p["source_html"])}</span>
  </div>
{hash_row}
</article>"""
        )

    manifest_lookup = {
        f["name"]: {"sha256": f["sha256"], "byte_size": f["byte_size"]} for f in feeds
    }
    for p in pdf_reports:
        if p["sha256"]:
            manifest_lookup[p["name"]] = {"sha256": p["sha256"], "byte_size": p["byte_size"]}
    embedded_json = _safe_json_for_html(manifest_lookup)
    gen_ts = payload["generated_at_utc"][:19].replace("T", " ") + " UTC" if payload["generated_at_utc"] else "N/A"
    full_jd_pct = (
        round((payload["postings_with_full_jd"] / payload["deduplicated_ai_postings"]) * 100.0, 1)
        if payload["deduplicated_ai_postings"]
        else 0.0
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Signal Desk &middot; Open-Data &amp; SHA-256 Reproducibility Hub</title>
<meta name="description" content="Zero-CDN Signal Desk Open-Data and SHA-256 Reproducibility Hub with direct downloads, exact byte sizes, checksums, schema reference, and copyable verification snippets for {payload['deduplicated_ai_postings']:,} deduplicated AI postings.">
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
  font-size: 0.88em;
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
  background: rgba(243, 237, 226, 0.96);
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
  gap: 7px;
  flex-wrap: wrap;
}}

.nav-link {{
  display: inline-flex;
  align-items: center;
  padding: 5px 10px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink);
  font-size: 12px;
  font-weight: 600;
  font-family: var(--font-sans);
  transition: border-color 0.14s ease, color 0.14s ease, background 0.14s ease;
}}

.nav-link:hover {{
  border-color: var(--rust);
  color: var(--rust);
  text-decoration: none;
}}

.nav-link.active {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

/* Masthead */
.masthead {{
  padding: 28px 0 18px;
  border-bottom: 1px solid var(--rule);
}}

.eyebrow {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--rust);
  margin-bottom: 8px;
}}

.masthead h1 {{
  margin: 0 0 10px;
  font-family: var(--font-serif);
  font-size: clamp(26px, 3.6vw, 36px);
  line-height: 1.16;
  color: var(--ink);
  letter-spacing: -0.015em;
}}

.lede {{
  margin: 0;
  max-width: 840px;
  color: var(--ink-muted);
  font-size: 15px;
}}

/* KPI Grid */
.kpi-grid {{
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin: 20px 0 22px;
}}

@media (max-width: 900px) {{
  .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}

@media (max-width: 520px) {{
  .kpi-grid {{ grid-template-columns: 1fr; }}
}}

.kpi-card {{
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-top: 3px solid var(--rust);
  border-radius: var(--radius);
  padding: 15px 16px;
  box-shadow: var(--shadow);
}}

.kpi-label {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--ink-muted);
  margin-bottom: 6px;
}}

.kpi-value {{
  font-family: var(--font-serif);
  font-size: 28px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}}

.kpi-sub {{
  margin-top: 6px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-faint);
}}

/* Panels */
.panel {{
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius);
  padding: 20px 22px;
  margin-bottom: 20px;
  box-shadow: var(--shadow);
}}

.panel-header {{
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
  flex-wrap: wrap;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--rule);
}}

.panel-header h2 {{
  margin: 0 0 4px;
  font-family: var(--font-serif);
  font-size: 21px;
  color: var(--ink);
}}

.panel-sub {{
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-muted);
}}

/* Buttons */
.btn-primary,
.btn-secondary {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 6px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.14s ease, border-color 0.14s ease, color 0.14s ease;
  white-space: nowrap;
}}

.btn-primary {{
  background: var(--rust);
  border: 1px solid var(--rust);
  color: var(--card);
}}

.btn-primary:hover {{
  background: var(--rust-dark);
  border-color: var(--rust-dark);
  color: var(--card);
  text-decoration: none;
}}

.btn-secondary {{
  background: var(--paper);
  border: 1px solid var(--rule-strong);
  color: var(--ink);
}}

.btn-secondary:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

.btn-secondary.copied {{
  background: var(--ink);
  border-color: var(--ink);
  color: var(--card);
}}

/* Feed Cards */
.feed-grid {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}}

@media (max-width: 860px) {{
  .feed-grid {{ grid-template-columns: 1fr; }}
}}

.feed-card {{
  background: var(--paper);
  border: 1px solid var(--rule-strong);
  border-left: 3px solid var(--rust);
  border-radius: 7px;
  padding: 15px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}}

.feed-head {{
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
  flex-wrap: wrap;
}}

.feed-title-wrap {{
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  max-width: 100%;
}}

.feed-title-wrap > div {{
  min-width: 0;
}}

.feed-badge {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 4px 8px;
  border-radius: 5px;
  background: var(--ink);
  color: var(--card);
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  flex-shrink: 0;
}}

.feed-name {{
  margin: 0;
  font-family: var(--font-mono);
  font-size: 14px;
  font-weight: 700;
  color: var(--ink);
  overflow-wrap: anywhere;
  word-break: break-word;
}}

.feed-mime {{
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}}

.feed-actions {{
  display: flex;
  gap: 7px;
  flex-wrap: wrap;
}}

.feed-desc {{
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-muted);
}}

.feed-metrics {{
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}}

.meta-chip {{
  display: inline-flex;
  align-items: center;
  padding: 3px 8px;
  border-radius: 5px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-muted);
}}

.meta-chip strong {{
  color: var(--ink);
}}

.hash-box {{
  display: flex;
  align-items: center;
  gap: 8px;
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: 6px;
  padding: 7px 10px;
  overflow-x: auto;
}}

.hash-label {{
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--rust-dark);
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  border-radius: 4px;
  padding: 2px 6px;
  flex-shrink: 0;
}}

.hash-value {{
  background: transparent;
  padding: 0;
  font-size: 11.5px;
  color: var(--ink);
  word-break: break-all;
}}

/* Local File Verifier */
.verifier-bar {{
  margin-top: 16px;
  padding: 13px 15px;
  border-radius: 7px;
  background: var(--card-alt);
  border: 1px dashed var(--rule-strong);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}}

.verifier-copy {{
  font-size: 13px;
  color: var(--ink-muted);
}}

.verifier-copy strong {{
  color: var(--ink);
}}

.verifier-controls {{
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}}

.file-input-label {{
  display: inline-flex;
  align-items: center;
  padding: 6px 12px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  cursor: pointer;
}}

.file-input-label:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

.file-input-label input {{
  display: none;
}}

.verifier-result {{
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink);
}}

/* Snippets */
.snippet-grid {{
  display: grid;
  grid-template-columns: 1fr;
  gap: 14px;
}}

.snippet-card {{
  border: 1px solid var(--rule-strong);
  border-radius: 7px;
  background: var(--paper);
  overflow: hidden;
}}

.snippet-head {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  background: var(--card-alt);
  border-bottom: 1px solid var(--rule);
  flex-wrap: wrap;
}}

.snippet-title {{
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--ink);
}}

.snippet-sub {{
  font-size: 12px;
  color: var(--ink-muted);
  margin-left: 8px;
  font-family: var(--font-sans);
  font-weight: 400;
}}

pre.code-block {{
  margin: 0;
  padding: 13px 15px;
  overflow-x: auto;
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.5;
  color: var(--ink);
  background: var(--paper);
}}

/* Tabs & Tables */
.pill-bar {{
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}}

.pill-btn {{
  padding: 6px 11px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  cursor: pointer;
}}

.pill-btn:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

.pill-btn.active {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

.tab-pane.hidden {{
  display: none;
}}

.table-wrap {{
  overflow-x: auto;
  border: 1px solid var(--rule);
  border-radius: 7px;
  background: var(--card);
}}

table.data-table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}}

table.data-table thead th {{
  background: var(--card-alt);
  color: var(--ink-muted);
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  text-align: left;
  padding: 10px 12px;
  border-bottom: 1px solid var(--rule-strong);
  white-space: nowrap;
}}

table.data-table thead th.num,
table.data-table tbody td.num {{
  text-align: right;
  font-variant-numeric: tabular-nums;
  font-family: var(--font-mono);
}}

table.data-table tbody td {{
  padding: 9px 12px;
  border-bottom: 1px solid var(--rule);
  vertical-align: top;
}}

table.data-table tbody tr:last-child td {{
  border-bottom: none;
}}

table.data-table tbody tr:hover {{
  background: var(--paper);
}}

.col-name {{
  font-weight: 600;
  color: var(--ink);
}}

.col-mono {{
  font-family: var(--font-mono);
  font-size: 12px;
  white-space: nowrap;
}}

.status-pill {{
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}}

.status-pill.ok {{
  background: var(--card-alt);
  border: 1px solid var(--rule-strong);
  color: var(--ink);
}}

.status-pill.blocked {{
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  color: var(--rust-dark);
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

.sr-live {{
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}}
</style>
</head>
<body>

<header class="topbar">
  <div class="wrap topbar-inner">
    <div class="brand">
      <span class="brand-mark">SD</span>
      <span class="brand-name">Signal Desk</span>
      <span class="brand-sub">Open-Data &amp; SHA-256 Hub</span>
    </div>
    <nav class="top-nav" aria-label="Primary Navigation">
      <a class="nav-link" href="index.html">3-Way Web Atlas</a>
      <a class="nav-link" href="digest.html">Market Pulse Digest</a>
      <a class="nav-link" href="interviews.html">12-Track Interviews</a>
      <a class="nav-link" href="comp-benchmark.html">Comp Benchmark</a>
      <a class="nav-link" href="skills.html">Skills Matrix</a>
      <a class="nav-link" href="matcher.html">Profile Matcher</a>
      <a class="nav-link" href="trends.html">Market Trends</a>
      <a class="nav-link active" href="open-data.html" aria-current="page">Open Data</a>
    </nav>
  </div>
</header>

<main class="wrap">
  <section class="masthead">
    <div class="eyebrow">Public Data Exports &middot; Schema {html.escape(payload["schema"])} &middot; Built {html.escape(gen_ts)} &middot; Zero External CDNs</div>
    <h1>Open-Data &amp; SHA-256 Reproducibility Hub</h1>
    <p class="lede">
      Cryptographically verifiable exports from <code>docs/exports/feed_manifest.json</code> and <code>STATE.json</code>.
      Download the full deduplicated CSV ({payload["deduplicated_ai_postings"]:,} AI postings), compact JSON summary,
      Atom 1.0 RSS feed ({payload["atom_feed_entries"]} latest entries), and machine-readable SHA-256 manifest,
      or reproduce the dataset locally with one-click verification commands.
    </p>
  </section>

  <!-- 4-Up KPI Strip -->
  <section class="kpi-grid" aria-label="Dataset Coverage Summary">
    <div class="kpi-card">
      <div class="kpi-label">Deduplicated AI Postings</div>
      <div class="kpi-value">{payload["deduplicated_ai_postings"]:,}</div>
      <div class="kpi-sub">{payload["postings_with_full_jd"]:,} with full JD ({full_jd_pct:.1f}%)</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Unique Employers</div>
      <div class="kpi-value">{payload["unique_companies"]:,}</div>
      <div class="kpi-sub">{payload["sources_audited"]} audited public sources</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Raw Items Scanned</div>
      <div class="kpi-value">{payload["raw_items_scanned"]:,}</div>
      <div class="kpi-sub">{payload["trend_snapshots"]} archived trend snapshots</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Exported Public Feeds</div>
      <div class="kpi-value">{len(feeds)} files</div>
      <div class="kpi-sub">{payload["total_bytes"]:,} bytes ({html.escape(payload["total_bytes_human"])})</div>
    </div>
  </section>

  <!-- Section 1: Exported Feeds & SHA-256 Checksums -->
  <section class="panel" id="feeds">
    <div class="panel-header">
      <div>
        <h2>Exported Public Feeds &amp; SHA-256 Checksums</h2>
        <p class="panel-sub">Direct static downloads with exact byte lengths, row counts, and 64-character SHA-256 verification digests.</p>
      </div>
      <button type="button" class="btn-secondary copy-btn" data-copy-text="{html.escape(snippets['sha256sums_block'])}" data-copy-label="Copy All SHA256SUMS">Copy All SHA256SUMS</button>
    </div>

    <div class="feed-grid">
      {"".join(feed_cards_html)}
    </div>

    <div class="verifier-bar">
      <div class="verifier-copy">
        <strong>In-Browser SHA-256 Verifier:</strong> Select any downloaded feed file from disk to compute its SHA-256 locally via Web Crypto and compare against this manifest.
      </div>
      <div class="verifier-controls">
        <label class="file-input-label">
          Verify Local File
          <input type="file" id="localFileVerifyInput" accept=".csv,.json,.xml,.pdf">
        </label>
        <span class="verifier-result" id="localVerifyOutput">No file checked yet.</span>
      </div>
    </div>
  </section>

  <!-- Section 1B: Print-Ready PDF Reports -->
  <section class="panel" id="pdf-reports">
    <div class="panel-header">
      <div>
        <h2>Print-Ready PDF Reports</h2>
        <p class="panel-sub">Deterministic US Letter PDF exports rendered directly from local HTML via headless Chromium with zero external CDNs.</p>
      </div>
    </div>

    <div class="feed-grid">
      {"".join(pdf_cards_html)}
    </div>
  </section>

  <!-- Section 2: Reproducibility Snippets -->
  <section class="panel" id="reproducibility">
    <div class="panel-header">
      <div>
        <h2>Copyable Reproducibility Snippets</h2>
        <p class="panel-sub">Deterministic verification commands for shell (<code>curl</code> + <code>sha256sum</code>), Python (<code>csv</code> + <code>sqlite3</code>), and Atom 1.0 RSS readers.</p>
      </div>
      <button type="button" class="btn-secondary copy-btn" data-copy-text="{html.escape(snippets['atom_url'])}" data-copy-label="Copy Atom Feed URL">Copy Atom Feed URL</button>
    </div>

    <div class="snippet-grid">
      <div class="snippet-card">
        <div class="snippet-head">
          <div>
            <span class="snippet-title">1. Shell &middot; curl + sha256sum Verification</span>
            <span class="snippet-sub">Fetch all 4 artifacts and verify every digest</span>
          </div>
          <button type="button" class="btn-secondary copy-btn" data-copy-target="snippetCurl" data-copy-label="Copy Shell">Copy Shell</button>
        </div>
        <pre class="code-block" id="snippetCurl">{html.escape(snippets["curl_verify"])}</pre>
      </div>

      <div class="snippet-card">
        <div class="snippet-head">
          <div>
            <span class="snippet-title">2. Python &middot; Verified CSV to SQLite Loader</span>
            <span class="snippet-sub">Checks SHA-256 before loading {payload["deduplicated_ai_postings"]:,} rows into sqlite3</span>
          </div>
          <button type="button" class="btn-secondary copy-btn" data-copy-target="snippetPython" data-copy-label="Copy Python">Copy Python</button>
        </div>
        <pre class="code-block" id="snippetPython">{html.escape(snippets["python_loader"])}</pre>
      </div>

      <div class="snippet-card">
        <div class="snippet-head">
          <div>
            <span class="snippet-title">3. Atom 1.0 Subscription URL &amp; CLI Preview</span>
            <span class="snippet-sub">Latest {payload["atom_feed_entries"]} deduplicated AI postings in RFC 4287 format</span>
          </div>
          <button type="button" class="btn-secondary copy-btn" data-copy-target="snippetAtom" data-copy-label="Copy Atom">Copy Atom</button>
        </div>
        <pre class="code-block" id="snippetAtom">{html.escape(snippets["atom_snippet"])}</pre>
      </div>
    </div>
  </section>

  <!-- Section 3: Schema Reference -->
  <section class="panel" id="schema">
    <div class="panel-header">
      <div>
        <h2>Schema Reference: Postings CSV, Summary JSON &amp; Source Receipts</h2>
        <p class="panel-sub">Exact field contracts for <code>all_market_ai_jobs.csv</code>, <code>all_market_summary.json</code>, <code>feed_manifest.json</code>, and per-source audit receipts.</p>
      </div>
      <div class="pill-bar" role="tablist" aria-label="Schema Views" id="schemaTabs">
        <button type="button" class="pill-btn active" role="tab" aria-selected="true" data-tab="csv">Postings CSV (13 cols)</button>
        <button type="button" class="pill-btn" role="tab" aria-selected="false" data-tab="json">Summary JSON &amp; Manifest</button>
        <button type="button" class="pill-btn" role="tab" aria-selected="false" data-tab="receipt-schema">Receipt Fields</button>
      </div>
    </div>

    <div class="tab-pane" id="tab-csv">
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Column</th>
              <th>Type</th>
              <th>Nullable</th>
              <th>Description</th>
            </tr>
          </thead>
          <tbody>
            {csv_rows_html}
          </tbody>
        </table>
      </div>
    </div>

    <div class="tab-pane hidden" id="tab-json">
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Key</th>
              <th>Type</th>
              <th>Artifact</th>
              <th>Description</th>
            </tr>
          </thead>
          <tbody>
            {json_rows_html}
          </tbody>
        </table>
      </div>
    </div>

    <div class="tab-pane hidden" id="tab-receipt-schema">
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Receipt Field</th>
              <th>Type</th>
              <th>Description</th>
            </tr>
          </thead>
          <tbody>
            {receipt_schema_rows_html}
          </tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- Section 4: Live Source Audit Receipts -->
  <section class="panel" id="receipts">
    <div class="panel-header">
      <div>
        <h2>Source Audit Receipts ({payload["sources_audited"]} Audited Endpoints)</h2>
        <p class="panel-sub">Observed HTTP status, raw scan volume, deduplicated AI postings in <code>STATE.json</code>, and full-JD text yield per source.</p>
      </div>
    </div>
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>Source</th>
            <th>Audit Status</th>
            <th class="num">Raw Scanned</th>
            <th class="num">Deduplicated AI</th>
            <th class="num">Full JDs</th>
            <th class="num">Elapsed</th>
          </tr>
        </thead>
        <tbody>
          {"".join(receipt_rows_html)}
        </tbody>
      </table>
    </div>
  </section>

  <!-- Explicit Boundary -->
  <section class="boundary-box" aria-labelledby="boundary-heading">
    <h2 id="boundary-heading">What This Does Not Show</h2>
    <ul class="boundary-list">
      <li><strong>Not an exhaustive census of all global AI hiring:</strong> Exports cover only the {payload["sources_audited"]} audited public job APIs and niche sweeps recorded in <code>source_receipts</code>. Closed corporate ATS boards, unindexed internal requisitions, and anti-bot blocked endpoints (such as HTTP 403 responses) are excluded.</li>
      <li><strong>No full raw JD prose in CSV/Atom exports:</strong> To keep public feeds compact and fast to parse, <code>all_market_ai_jobs.csv</code> and <code>ai_jobs_feed.xml</code> contain normalized metadata, track labels, and canonical URLs rather than full job description text (which resides in <code>data/all_market_ai_jobs.sqlite</code>).</li>
      <li><strong>Base salary bands only where explicitly disclosed:</strong> <code>salary_min</code> and <code>salary_max</code> reflect employer-published base salary ranges and omit equity grants, sign-on bonuses, and unposted compensation bands.</li>
      <li><strong>Point-in-time checksums:</strong> SHA-256 digests correspond to the build timestamped <code>{html.escape(payload["generated_at_utc"])}</code>. Scheduled weekly refreshes regenerate <code>docs/exports/*</code> and update <code>feed_manifest.json</code> with new digests.</li>
    </ul>
  </section>

  <footer class="page-footer">
    <div>Signal Desk Open-Data Hub &middot; Manifest built {html.escape(gen_ts)} &middot; Zero External CDNs</div>
    <div class="footer-links">
      <a class="footer-pill" href="exports/all_market_ai_jobs.csv" download>CSV</a>
      <a class="footer-pill" href="exports/all_market_summary.json" download>Summary JSON</a>
      <a class="footer-pill" href="exports/ai_jobs_feed.xml" download>Atom XML</a>
      <a class="footer-pill" href="exports/feed_manifest.json" download>Manifest JSON</a>
      <a class="footer-pill" href="ALL_MARKET_PULSE_DIGEST_2027.pdf" download>Pulse Digest PDF</a>
      <a class="footer-pill" href="CROSS_CENSUS_REPORT_2027.pdf" download>Cross-Census PDF</a>
      <a class="footer-pill" href="index.html">Web Atlas</a>
    </div>
  </footer>
</main>

<div id="copyLiveRegion" class="sr-live" aria-live="polite"></div>

<script id="manifestData" type="application/json">{embedded_json}</script>
<script>
(() => {{
  const manifestEl = document.getElementById("manifestData");
  const MANIFEST = manifestEl ? JSON.parse(manifestEl.textContent || "{{}}") : {{}};
  const liveRegion = document.getElementById("copyLiveRegion");

  function announce(msg) {{
    if (liveRegion) liveRegion.textContent = msg;
  }}

  async function copyText(text) {{
    if (navigator.clipboard && window.isSecureContext) {{
      await navigator.clipboard.writeText(text);
      return;
    }}
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
  }}

  document.querySelectorAll(".copy-btn").forEach((btn) => {{
    btn.addEventListener("click", async () => {{
      const targetId = btn.getAttribute("data-copy-target");
      const rawText = targetId
        ? (document.getElementById(targetId)?.textContent || "")
        : (btn.getAttribute("data-copy-text") || "");
      if (!rawText) return;
      const origLabel = btn.getAttribute("data-copy-label") || btn.textContent || "Copy";
      try {{
        await copyText(rawText);
        btn.textContent = "Copied";
        btn.classList.add("copied");
        announce("Copied to clipboard.");
        window.setTimeout(() => {{
          btn.textContent = origLabel;
          btn.classList.remove("copied");
        }}, 1800);
      }} catch (_err) {{
        btn.textContent = "Copy failed";
        window.setTimeout(() => {{
          btn.textContent = origLabel;
        }}, 1800);
      }}
    }});
  }});

  // Schema tabs
  const tabBtns = document.querySelectorAll("#schemaTabs [data-tab]");
  const tabPanes = {{
    csv: document.getElementById("tab-csv"),
    json: document.getElementById("tab-json"),
    "receipt-schema": document.getElementById("tab-receipt-schema"),
  }};

  tabBtns.forEach((btn) => {{
    btn.addEventListener("click", () => {{
      const active = btn.getAttribute("data-tab");
      tabBtns.forEach((b) => {{
        const isMatch = b.getAttribute("data-tab") === active;
        b.classList.toggle("active", isMatch);
        b.setAttribute("aria-selected", isMatch ? "true" : "false");
      }});
      Object.entries(tabPanes).forEach(([key, pane]) => {{
        if (pane) pane.classList.toggle("hidden", key !== active);
      }});
    }});
  }});

  // Local file SHA-256 verifier via Web Crypto
  const fileInput = document.getElementById("localFileVerifyInput");
  const verifyOut = document.getElementById("localVerifyOutput");
  if (fileInput && verifyOut) {{
    fileInput.addEventListener("change", async () => {{
      const file = fileInput.files && fileInput.files[0];
      if (!file) return;
      if (!window.crypto || !window.crypto.subtle) {{
        verifyOut.textContent = "Web Crypto SHA-256 unavailable in this browser context.";
        return;
      }}
      verifyOut.textContent = "Hashing " + file.name + "...";
      try {{
        const buf = await file.arrayBuffer();
        const digestBuf = await window.crypto.subtle.digest("SHA-256", buf);
        const hex = Array.from(new Uint8Array(digestBuf))
          .map((b) => b.toString(16).padStart(2, "0"))
          .join("");
        const expected = MANIFEST[file.name];
        if (!expected) {{
          verifyOut.textContent = file.name + " SHA-256: " + hex.slice(0, 16) + "... (not listed in manifest)";
        }} else if (expected.sha256 === hex && expected.byte_size === file.size) {{
          verifyOut.textContent = "MATCH: " + file.name + " (" + file.size.toLocaleString() + " bytes, SHA-256 verified)";
        }} else {{
          verifyOut.textContent = "MISMATCH: " + file.name + " got " + hex.slice(0, 16) + "... (expected " + expected.sha256.slice(0, 16) + "...)";
        }}
      }} catch (_err) {{
        verifyOut.textContent = "Could not hash selected file.";
      }}
    }});
  }}
}})();
</script>
</body>
</html>
"""


def build_open_data_page(
    manifest_path: Path = DEFAULT_MANIFEST,
    state_path: Path = DEFAULT_STATE,
    summary_path: Path = DEFAULT_SUMMARY,
    out_path: Path = DEFAULT_OUT,
) -> Path:
    payload = load_open_data_payload(
        manifest_path=manifest_path,
        state_path=state_path,
        summary_path=summary_path,
        docs_dir=out_path.parent,
    )
    html_text = render_open_data_html(payload)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(html_text)
    print(
        f"[OK] Built {out_path} ({len(payload['feeds'])} feeds, "
        f"{payload['deduplicated_ai_postings']:,} postings, "
        f"{out_path.stat().st_size:,} bytes)"
    )
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build Signal Desk Open-Data & SHA-256 Reproducibility Hub HTML page."
    )
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    build_open_data_page(
        manifest_path=args.manifest,
        state_path=args.state,
        summary_path=args.summary,
        out_path=args.out,
    )


if __name__ == "__main__":
    main()
