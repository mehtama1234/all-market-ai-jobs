"""CLI for matching a resume file or skill string against the live All-Market AI Jobs corpus."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.matcher import match_skills_against_corpus

DEFAULT_DB = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
DEFAULT_ANALYTICS = REPO_ROOT / "data" / "all_market_analytics.json"


def _load_postings_from_sqlite(db_path: Path) -> list[dict[str, Any]]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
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
    conn.close()
    return [dict(r) for r in rows]


def _fmt_usd(val: int | None) -> str:
    return f"${val:,}" if val is not None else "N/A"


def format_human_report(result: dict[str, Any], corpus_size: int) -> str:
    lines: list[str] = []
    lines.append("=" * 72)
    lines.append(f"All-Market AI Jobs · Resume/Skill Gap & Salary Matcher (n={corpus_size} live jobs)")
    lines.append("=" * 72)

    detected = result["detected_skills"]
    lines.append(f"\nDetected Skills ({len(detected)}):")
    lines.append("  " + (", ".join(detected) if detected else "(none detected — add technical or compliance keywords)"))

    band = result["estimated_usd_band"]
    lines.append("\nEstimated USD Base Band:")
    lines.append(
        f"  P25: {_fmt_usd(band['p25'])}  |  Median: {_fmt_usd(band['median'])}  |  P75: {_fmt_usd(band['p75'])}"
        f"  (source={band['source']}, n={band['sample_size']})"
    )

    lines.append("\nTop Recommended Job Families:")
    for idx, fam in enumerate(result["recommended_families"], start=1):
        med_str = _fmt_usd(fam["observed_median_usd"])
        lines.append(
            f"  {idx}. {fam['job_family']} — score {fam['match_score']} "
            f"({fam['matched_postings']}/{fam['total_postings']} jobs matched, median USD: {med_str})"
        )

    lines.append("\nHighest-ROI Missing Skills (Corpus Demand):")
    for idx, item in enumerate(result["highest_roi_missing_skills"], start=1):
        lines.append(f"  {idx}. {item['skill']} — {item['count']} postings ({item['share_pct']}%)")

    lines.append("\nTop Matching Live Postings:")
    for idx, job in enumerate(result["top_matching_jobs"], start=1):
        sal_str = f" · {_fmt_usd(job['salary_midpoint_usd'])} mid" if job.get("salary_midpoint_usd") else ""
        lines.append(
            f"  {idx:2d}. {job['company']} — {job['title']} [{job['family'].split('·')[0].strip()}] "
            f"({job['region']}{sal_str})"
        )
        lines.append(
            f"      Score: {job['match_score']} | Overlap: {job['overlap_pct']}% | "
            f"Matched: {', '.join(job['matched_skills']) or 'none'}"
        )
        if job["missing_skills"]:
            lines.append(f"      Missing: {', '.join(job['missing_skills'])}")
        if job["url"]:
            lines.append(f"      URL: {job['url']}")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Match candidate skills or a resume file against the live All-Market AI Jobs SQLite corpus."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--skills", type=str, help='Comma-separated or freeform skills string, e.g. "Python, PyTorch, AWS, RAG, Kubernetes"')
    group.add_argument("--resume-file", type=Path, help="Path to a plain-text or Markdown resume file")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to all_market_ai_jobs.sqlite")
    parser.add_argument("--analytics", type=Path, default=DEFAULT_ANALYTICS, help="Path to all_market_analytics.json")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit structured JSON output")
    args = parser.parse_args(argv)

    if args.resume_file is not None:
        if not args.resume_file.is_file():
            print(f"Error: resume file not found: {args.resume_file}", file=sys.stderr)
            return 2
        text_input = args.resume_file.read_text(encoding="utf-8")
    else:
        text_input = args.skills or ""

    if not args.db.is_file():
        print(f"Error: SQLite database not found: {args.db}", file=sys.stderr)
        return 2

    postings = _load_postings_from_sqlite(args.db)
    analytics = json.loads(args.analytics.read_text(encoding="utf-8")) if args.analytics.is_file() else {}
    result = match_skills_against_corpus(text_input, postings, analytics)

    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(format_human_report(result, len(postings)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
