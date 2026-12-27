"""Export schema-versioned public Open Data CSV, compact JSON summary, and SHA-256 manifest."""
from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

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
    manifest_path = exports_dir / "feed_manifest.json"

    csv_rows = export_jobs_csv(db_path, csv_path)

    summary_payload = build_summary_payload(analytics, trends, generated_at_utc)
    summary_text = json.dumps(summary_payload, indent=2, ensure_ascii=False) + "\n"
    summary_path.write_text(summary_text, encoding="utf-8", newline="\n")

    csv_bytes = csv_path.stat().st_size
    csv_sha = sha256_file(csv_path)
    summary_bytes = summary_path.stat().st_size
    summary_sha = sha256_file(summary_path)

    manifest: dict[str, Any] = {
        "schema": "all_market_ai_jobs.feeds.v1",
        "generated_at_utc": generated_at_utc,
        "analytics_generated_at_utc": analytics.get("generated_at_utc", ""),
        "counts": {
            "deduplicated_ai_postings": csv_rows,
            "unique_companies_hiring_ai": int(analytics.get("coverage", {}).get("unique_companies_hiring_ai", 0)),
            "sources_audited": int(analytics.get("coverage", {}).get("sources_audited", 0)),
            "trend_snapshots": int(trends.get("snapshot_count", 0)) if trends else 0,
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
        ],
    }

    manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    manifest_path.write_text(manifest_text, encoding="utf-8", newline="\n")

    print(
        f"[OK] Exported {csv_rows} rows -> {csv_path} ({csv_bytes:,} B, sha256={csv_sha[:12]}...)\n"
        f"[OK] Exported summary -> {summary_path} ({summary_bytes:,} B, sha256={summary_sha[:12]}...)\n"
        f"[OK] Exported manifest -> {manifest_path} ({manifest_path.stat().st_size:,} B)"
    )
    return manifest


if __name__ == "__main__":
    export_public_feeds()
