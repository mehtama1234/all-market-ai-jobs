"""Export schema-versioned public Open Data CSV, compact JSON summary, Atom 1.0 RSS feed, and SHA-256 manifest."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sqlite3
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ATOM_NS = "http://www.w3.org/2005/Atom"
SITE_URL = "https://all-market-ai-jobs.github.io/"
FEED_SELF_URL = "exports/ai_jobs_feed.xml"
ATOM_MAX_ENTRIES = 100
_XML_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

REPO_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
ANALYTICS_PATH = REPO_ROOT / "data" / "all_market_analytics.json"
TRENDS_PATH = REPO_ROOT / "data" / "trend_deltas.json"
EXPORTS_DIR = REPO_ROOT / "docs" / "exports"

CSV_COLUMNS: list[str] = [
    "source_name",
    "company_name",
    "title",
    "job_family",
    "seniority",
    "vertical",
    "region",
    "work_mode",
    "salary_min",
    "salary_max",
    "salary_currency",
    "posted_at",
    "url",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def export_jobs_csv(db_path: Path, out_csv: Path) -> int:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT
                source_name, company_name, title, job_family, seniority,
                vertical, region, work_mode, salary_min, salary_max,
                salary_currency, posted_at, url
            FROM job_postings
            ORDER BY
                CASE WHEN salary_min IS NOT NULL AND salary_max IS NOT NULL THEN 0 ELSE 1 END,
                company_name COLLATE NOCASE ASC,
                title COLLATE NOCASE ASC,
                posting_hash ASC
            """
        ).fetchall()
    finally:
        conn.close()

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(CSV_COLUMNS)
        for r in rows:
            writer.writerow(
                [
                    (r["source_name"] or "").strip(),
                    (r["company_name"] or "").strip(),
                    (r["title"] or "").strip(),
                    (r["job_family"] or "").strip(),
                    (r["seniority"] or "").strip(),
                    (r["vertical"] or "").strip(),
                    (r["region"] or "").strip(),
                    (r["work_mode"] or "").strip(),
                    "" if r["salary_min"] is None else str(int(r["salary_min"])),
                    "" if r["salary_max"] is None else str(int(r["salary_max"])),
                    (r["salary_currency"] or "").strip(),
                    (r["posted_at"] or "").strip(),
                    (r["url"] or "").strip(),
                ]
            )
    return len(rows)


def _xml_safe(text: str | None) -> str:
    if not text:
        return ""
    return _XML_CTRL_RE.sub("", text).strip()


def _parse_utc_timestamp(raw: str | None, fallback_dt: datetime) -> datetime:
    val = (raw or "").strip()
    if not val:
        return fallback_dt
    if re.fullmatch(r"\d+(?:\.\d+)?", val):
        try:
            ts = float(val)
            if ts > 1e11:
                ts /= 1000.0
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        except (OSError, OverflowError, ValueError):
            return fallback_dt
    normalized = val[:-1] + "+00:00" if val.endswith("Z") else val
    try:
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return fallback_dt


def _format_rfc3339(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _format_salary_summary(sal_min: int | None, sal_max: int | None, currency: str | None) -> str:
    if sal_min is None or sal_max is None:
        return ""
    cur = (currency or "USD").strip().upper() or "USD"
    sym = "$" if cur == "USD" else "€" if cur == "EUR" else "£" if cur == "GBP" else f"{cur} "
    return f"{sym}{int(sal_min):,}–{sym}{int(sal_max):,} {cur}"


def export_atom_feed(
    db_path: Path,
    out_xml: Path,
    generated_at_utc: str,
    max_entries: int = ATOM_MAX_ENTRIES,
) -> int:
    fallback_dt = _parse_utc_timestamp(generated_at_utc, datetime.now(timezone.utc))
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT
                posting_hash, source_name, company_name, title, job_family,
                seniority, vertical, region, work_mode, salary_min, salary_max,
                salary_currency, posted_at, collected_at_utc, url
            FROM job_postings
            """
        ).fetchall()
    finally:
        conn.close()

    enriched: list[tuple[datetime, sqlite3.Row]] = []
    for r in rows:
        collected_dt = _parse_utc_timestamp(r["collected_at_utc"], fallback_dt)
        entry_dt = _parse_utc_timestamp(r["posted_at"], collected_dt)
        enriched.append((entry_dt, r))

    enriched.sort(
        key=lambda item: (
            -item[0].timestamp(),
            (item[1]["company_name"] or "").lower(),
            (item[1]["title"] or "").lower(),
            item[1]["posting_hash"] or "",
        )
    )
    selected = enriched[:max_entries]

    ET.register_namespace("", ATOM_NS)
    feed = ET.Element(f"{{{ATOM_NS}}}feed")
    ET.SubElement(feed, f"{{{ATOM_NS}}}title").text = "All-Market AI Jobs Census — Live AI Postings"
    ET.SubElement(feed, f"{{{ATOM_NS}}}subtitle").text = (
        f"Latest {len(selected)} deduplicated live AI job postings across audited open public APIs."
    )
    ET.SubElement(feed, f"{{{ATOM_NS}}}id").text = "urn:all-market-ai-jobs:feed:v1"
    feed_updated = selected[0][0] if selected else fallback_dt
    ET.SubElement(feed, f"{{{ATOM_NS}}}updated").text = _format_rfc3339(feed_updated)
    ET.SubElement(
        feed,
        f"{{{ATOM_NS}}}link",
        {"rel": "self", "type": "application/atom+xml", "href": FEED_SELF_URL},
    )
    ET.SubElement(
        feed,
        f"{{{ATOM_NS}}}link",
        {"rel": "alternate", "type": "text/html", "href": "../index.html"},
    )

    for entry_dt, r in selected:
        entry = ET.SubElement(feed, f"{{{ATOM_NS}}}entry")
        company = _xml_safe(r["company_name"]) or "Unknown Employer"
        title = _xml_safe(r["title"]) or "AI Role"
        family = _xml_safe(r["job_family"]) or "JF03 · Applied AI, RAG & Data Science"
        region = _xml_safe(r["region"]) or "Unspecified"
        work_mode = _xml_safe(r["work_mode"]) or "Unspecified"
        vertical = _xml_safe(r["vertical"]) or "General / Unspecified"
        source = _xml_safe(r["source_name"]) or "public_api"
        url = _xml_safe(r["url"])
        posting_hash = _xml_safe(r["posting_hash"])

        ET.SubElement(entry, f"{{{ATOM_NS}}}title").text = f"{title} — {company}"
        if url.startswith("http://") or url.startswith("https://"):
            ET.SubElement(
                entry,
                f"{{{ATOM_NS}}}link",
                {"rel": "alternate", "type": "text/html", "href": url},
            )
        ET.SubElement(entry, f"{{{ATOM_NS}}}id").text = f"urn:all-market-ai-jobs:posting:{posting_hash}"
        ET.SubElement(entry, f"{{{ATOM_NS}}}updated").text = _format_rfc3339(entry_dt)
        author = ET.SubElement(entry, f"{{{ATOM_NS}}}author")
        ET.SubElement(author, f"{{{ATOM_NS}}}name").text = company
        ET.SubElement(entry, f"{{{ATOM_NS}}}category", {"term": family})

        summary_parts = [
            f"Region: {region}",
            f"Work Mode: {work_mode}",
            f"Vertical: {vertical}",
        ]
        salary_str = _format_salary_summary(r["salary_min"], r["salary_max"], r["salary_currency"])
        if salary_str:
            summary_parts.append(f"Salary: {salary_str}")
        summary_parts.append(f"Source: {source}")
        ET.SubElement(entry, f"{{{ATOM_NS}}}summary").text = " | ".join(summary_parts)

    ET.indent(feed, space="  ")
    xml_body = ET.tostring(feed, encoding="unicode")
    xml_text = '<?xml version="1.0" encoding="utf-8"?>\n' + xml_body + "\n"
    out_xml.parent.mkdir(parents=True, exist_ok=True)
    out_xml.write_text(xml_text, encoding="utf-8", newline="\n")
    return len(selected)


def build_summary_payload(
    analytics: dict[str, Any],
    trends: dict[str, Any] | None,
    generated_at_utc: str,
) -> dict[str, Any]:
    receipts = [
        {
            "source_name": r.get("source_name", ""),
            "endpoint": r.get("endpoint", ""),
            "status": r.get("status", ""),
            "http_status": r.get("http_status"),
            "raw_items_scanned": r.get("raw_items_scanned", 0),
            "ai_jobs_matched": r.get("ai_jobs_matched", 0),
            "jds_with_text": r.get("jds_with_text", 0),
            "elapsed_ms": r.get("elapsed_ms"),
            "error_note": r.get("error_note", ""),
            "checked_at_utc": r.get("checked_at_utc", ""),
        }
        for r in analytics.get("source_receipts", [])
    ]

    return {
        "schema": "all_market_ai_jobs.summary.v1",
        "generated_at_utc": generated_at_utc,
        "analytics_generated_at_utc": analytics.get("generated_at_utc", ""),
        "coverage": analytics.get("coverage", {}),
        "source_receipts": receipts,
        "by_source": analytics.get("by_source", {}),
        "by_job_family": analytics.get("by_job_family", {}),
        "by_seniority": analytics.get("by_seniority", {}),
        "by_work_mode": analytics.get("by_work_mode", {}),
        "by_region": analytics.get("by_region", {}),
        "by_vertical": analytics.get("by_vertical", {}),
        "cloud_ai_stack_mentions": analytics.get("cloud_ai_stack_mentions", {}),
        "legacy_enterprise_mentions": analytics.get("legacy_enterprise_mentions", {}),
        "compliance_mandate_mentions": analytics.get("compliance_mandate_mentions", {}),
        "salary_summary": analytics.get("salary_summary", {}),
        "top_hiring_companies": analytics.get("top_hiring_companies", [])[:20],
        "trend_deltas": trends,
    }


def export_public_feeds(
    db_path: Path = DB_PATH,
    analytics_path: Path = ANALYTICS_PATH,
    trends_path: Path = TRENDS_PATH,
    exports_dir: Path = EXPORTS_DIR,
) -> dict[str, Any]:
    analytics = json.loads(analytics_path.read_text(encoding="utf-8"))
    trends = json.loads(trends_path.read_text(encoding="utf-8")) if trends_path.is_file() else None
    generated_at_utc = datetime.now(timezone.utc).isoformat()

    exports_dir.mkdir(parents=True, exist_ok=True)
    csv_path = exports_dir / "all_market_ai_jobs.csv"
    summary_path = exports_dir / "all_market_summary.json"
    atom_path = exports_dir / "ai_jobs_feed.xml"
    manifest_path = exports_dir / "feed_manifest.json"

    csv_rows = export_jobs_csv(db_path, csv_path)

    summary_payload = build_summary_payload(analytics, trends, generated_at_utc)
    summary_text = json.dumps(summary_payload, indent=2, ensure_ascii=False) + "\n"
    summary_path.write_text(summary_text, encoding="utf-8", newline="\n")

    atom_entries = export_atom_feed(db_path, atom_path, generated_at_utc)

    csv_bytes = csv_path.stat().st_size
    csv_sha = sha256_file(csv_path)
    summary_bytes = summary_path.stat().st_size
    summary_sha = sha256_file(summary_path)
    atom_bytes = atom_path.stat().st_size
    atom_sha = sha256_file(atom_path)

    manifest: dict[str, Any] = {
        "schema": "all_market_ai_jobs.feeds.v1",
        "generated_at_utc": generated_at_utc,
        "analytics_generated_at_utc": analytics.get("generated_at_utc", ""),
        "counts": {
            "deduplicated_ai_postings": csv_rows,
            "unique_companies_hiring_ai": int(analytics.get("coverage", {}).get("unique_companies_hiring_ai", 0)),
            "sources_audited": int(analytics.get("coverage", {}).get("sources_audited", 0)),
            "trend_snapshots": int(trends.get("snapshot_count", 0)) if trends else 0,
            "atom_feed_entries": atom_entries,
        },
        "files": [
            {
                "name": "all_market_ai_jobs.csv",
                "path": "exports/all_market_ai_jobs.csv",
                "media_type": "text/csv",
                "description": "All deduplicated live AI job postings across audited open public APIs.",
                "row_count": csv_rows,
                "columns": CSV_COLUMNS,
                "byte_size": csv_bytes,
                "sha256": csv_sha,
            },
            {
                "name": "all_market_summary.json",
                "path": "exports/all_market_summary.json",
                "media_type": "application/json",
                "description": "Compact API summary covering coverage, source receipts, job families, stacks, verticals, salaries, and trend deltas.",
                "row_count": csv_rows,
                "schema": summary_payload["schema"],
                "byte_size": summary_bytes,
                "sha256": summary_sha,
            },
            {
                "name": "ai_jobs_feed.xml",
                "path": "exports/ai_jobs_feed.xml",
                "media_type": "application/atom+xml",
                "description": "Atom 1.0 RSS feed of the latest 100 deduplicated live AI job postings.",
                "row_count": atom_entries,
                "byte_size": atom_bytes,
                "sha256": atom_sha,
            },
        ],
    }

    manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    manifest_path.write_text(manifest_text, encoding="utf-8", newline="\n")

    print(
        f"[OK] Exported {csv_rows} rows -> {csv_path} ({csv_bytes:,} B, sha256={csv_sha[:12]}...)\n"
        f"[OK] Exported summary -> {summary_path} ({summary_bytes:,} B, sha256={summary_sha[:12]}...)\n"
        f"[OK] Exported {atom_entries} Atom entries -> {atom_path} ({atom_bytes:,} B, sha256={atom_sha[:12]}...)\n"
        f"[OK] Exported manifest -> {manifest_path} ({manifest_path.stat().st_size:,} B)"
    )
    return manifest


if __name__ == "__main__":
    export_public_feeds()
