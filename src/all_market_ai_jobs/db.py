"""Durable SQLite store for company-agnostic all-market AI job postings and source receipts."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS source_receipts (
    source_key TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    status TEXT NOT NULL,
    http_status INTEGER DEFAULT 0,
    raw_items_scanned INTEGER DEFAULT 0,
    ai_jobs_matched INTEGER DEFAULT 0,
    jds_with_text INTEGER DEFAULT 0,
    elapsed_ms REAL DEFAULT 0.0,
    error_note TEXT DEFAULT '',
    checked_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS job_postings (
    posting_hash TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    external_id TEXT NOT NULL,
    company_name TEXT NOT NULL,
    company_norm TEXT NOT NULL,
    title TEXT NOT NULL,
    location TEXT DEFAULT '',
    region TEXT DEFAULT '',
    work_mode TEXT DEFAULT '',
    vertical TEXT DEFAULT '',
    job_family TEXT DEFAULT '',
    seniority TEXT DEFAULT '',
    salary_min INTEGER,
    salary_max INTEGER,
    salary_currency TEXT DEFAULT '',
    posted_at TEXT DEFAULT '',
    url TEXT DEFAULT '',
    description_text TEXT DEFAULT '',
    tags_json TEXT DEFAULT '[]',
    collected_at_utc TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_am_source ON job_postings(source_name);
CREATE INDEX IF NOT EXISTS idx_am_company ON job_postings(company_norm);
CREATE INDEX IF NOT EXISTS idx_am_family ON job_postings(job_family);
CREATE INDEX IF NOT EXISTS idx_am_vertical ON job_postings(vertical);
"""


def normalize_company(name: str) -> str:
    clean = " ".join((name or "").strip().lower().split())
    for suffix in (" inc.", " inc", " llc", " ltd.", " ltd", " corp.", " corp", " gmbh", " co."):
        if clean.endswith(suffix):
            clean = clean[: -len(suffix)].strip(" ,.")
    return clean or "unknown"


def compute_posting_hash(company_name: str, title: str, url_or_id: str) -> str:
    # Deduplicate same company + same title across aggregators; fallback to url_or_id if company unknown
    c = normalize_company(company_name)
    t = " ".join((title or "").strip().lower().split())
    key = f"{c}|{t}" if c != "unknown" else f"unknown|{t}|{url_or_id.strip().lower()}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]


class AllMarketJobsDB:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path), timeout=30.0)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.executescript(SCHEMA_SQL)
        self.conn.commit()

    def close(self) -> None:
        try:
            self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except sqlite3.Error:
            pass
        self.conn.close()

    def upsert_receipt(self, rec: dict[str, Any]) -> None:
        self.conn.execute(
            """
            INSERT INTO source_receipts (
                source_key, source_name, endpoint, status, http_status,
                raw_items_scanned, ai_jobs_matched, jds_with_text,
                elapsed_ms, error_note, checked_at_utc
            ) VALUES (
                :source_key, :source_name, :endpoint, :status, :http_status,
                :raw_items_scanned, :ai_jobs_matched, :jds_with_text,
                :elapsed_ms, :error_note, :checked_at_utc
            )
            ON CONFLICT(source_key) DO UPDATE SET
                status=excluded.status,
                http_status=excluded.http_status,
                raw_items_scanned=excluded.raw_items_scanned,
                ai_jobs_matched=excluded.ai_jobs_matched,
                jds_with_text=excluded.jds_with_text,
                elapsed_ms=excluded.elapsed_ms,
                error_note=excluded.error_note,
                checked_at_utc=excluded.checked_at_utc
            """,
            rec,
        )

    def upsert_posting(self, post: dict[str, Any]) -> None:
        self.conn.execute(
            """
            INSERT INTO job_postings (
                posting_hash, source_name, external_id, company_name, company_norm,
                title, location, region, work_mode, vertical, job_family, seniority,
                salary_min, salary_max, salary_currency, posted_at, url,
                description_text, tags_json, collected_at_utc
            ) VALUES (
                :posting_hash, :source_name, :external_id, :company_name, :company_norm,
                :title, :location, :region, :work_mode, :vertical, :job_family, :seniority,
                :salary_min, :salary_max, :salary_currency, :posted_at, :url,
                :description_text, :tags_json, :collected_at_utc
            )
            ON CONFLICT(posting_hash) DO UPDATE SET
                description_text=CASE
                    WHEN length(excluded.description_text) > length(job_postings.description_text)
                    THEN excluded.description_text ELSE job_postings.description_text END,
                salary_min=COALESCE(job_postings.salary_min, excluded.salary_min),
                salary_max=COALESCE(job_postings.salary_max, excluded.salary_max),
                salary_currency=CASE
                    WHEN job_postings.salary_currency != '' THEN job_postings.salary_currency
                    ELSE excluded.salary_currency END,
                collected_at_utc=excluded.collected_at_utc
            """,
            post,
        )

    def commit(self) -> None:
        self.conn.commit()

    def summary_counts(self) -> dict[str, Any]:
        by_source = {
            str(r["source_name"]): int(r["cnt"])
            for r in self.conn.execute(
                "SELECT source_name, COUNT(*) AS cnt FROM job_postings GROUP BY source_name ORDER BY cnt DESC"
            ).fetchall()
        }
        total_postings = int(self.conn.execute("SELECT COUNT(*) FROM job_postings").fetchone()[0])
        with_jd = int(
            self.conn.execute("SELECT COUNT(*) FROM job_postings WHERE length(description_text) >= 120").fetchone()[0]
        )
        unique_companies = int(
            self.conn.execute("SELECT COUNT(DISTINCT company_norm) FROM job_postings").fetchone()[0]
        )
        total_scanned = int(
            self.conn.execute("SELECT COALESCE(SUM(raw_items_scanned), 0) FROM source_receipts").fetchone()[0]
        )
        receipts_count = int(self.conn.execute("SELECT COUNT(*) FROM source_receipts").fetchone()[0])
        return {
            "source_receipts": receipts_count,
            "raw_items_scanned": total_scanned,
            "deduplicated_ai_postings": total_postings,
            "postings_with_full_jd": with_jd,
            "unique_companies": unique_companies,
            "by_source": by_source,
        }
