"""CLI for benchmarking an AI job offer against the live All-Market & Fortune 1000 corpus."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.comp import benchmark_compensation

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
            salary_min, salary_max, salary_currency, posted_at, url
        FROM job_postings
        ORDER BY company_name COLLATE NOCASE ASC, title COLLATE NOCASE ASC
        """
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def _fmt_usd(val: int | None) -> str:
    return f"${val:,}" if val is not None else "N/A"


def format_human_report(result: dict[str, Any]) -> str:
    q = result["query"]
    band = result["target_band_usd"]
    lines: list[str] = []
    lines.append("=" * 76)
    lines.append("All-Market AI Jobs · Compensation Benchmark & Offer Percentile Engine")
    lines.append("=" * 76)
    lines.append(f"Track:       {q['job_family']}")
    lines.append(f"Seniority:   {q['seniority']}  ({band['seniority_multiplier']:.2f}x)")
    lines.append(f"Market Tier: {q['market_tier']}")
    lines.append(f"Basis:       {band['basis']} — {band['basis_note']}")

    lines.append("\nTarget USD Base Band:")
    lines.append(
        f"  P25: {_fmt_usd(band['p25'])}  |  Median: {_fmt_usd(band['median'])}  |  P75: {_fmt_usd(band['p75'])}"
    )

    if q["offer_usd"] is not None:
        sign = "+" if (result["delta_vs_median_usd"] or 0) >= 0 else "-"
        abs_delta = abs(result["delta_vs_median_usd"] or 0)
        pct_str = f"{result['delta_vs_median_pct']:+.1f}%" if result["delta_vs_median_pct"] is not None else ""
        lines.append("\nOffer Assessment:")
        lines.append(f"  Base Offer:   {_fmt_usd(q['offer_usd'])}")
        lines.append(f"  Percentile:   P{result['offer_percentile']} / 100")
        lines.append(f"  Verdict:      {result['offer_verdict']}")
        lines.append(f"  vs. Median:   {sign}${abs_delta:,} ({pct_str})")

    lines.append("\nComparable Live USD-Disclosed Postings:")
    comps = result["comparable_live_postings"]
    if not comps:
        lines.append("  (no USD-disclosed postings available in corpus)")
    for idx, job in enumerate(comps, start=1):
        tag = "same family" if job["match_type"] == "same_family" else "closest band"
        lines.append(
            f"  {idx}. {job['company']} — {job['title']} "
            f"[{job['family_id']} · {job['seniority']} · {tag}]"
        )
        lines.append(
            f"     Range: {_fmt_usd(job['salary_min_usd'])} – {_fmt_usd(job['salary_max_usd'])} "
            f"(mid {_fmt_usd(job['salary_midpoint_usd'])})"
        )
        if job["url"]:
            lines.append(f"     URL: {job['url']}")

    lines.append("\nData-Backed Negotiation Levers:")
    for idx, lever in enumerate(result["negotiation_levers"], start=1):
        lines.append(f"  {idx}. {lever['title']} [{lever['signal']}]")
        lines.append(f"     {lever['rationale']}")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Benchmark an AI job offer against live USD-disclosed postings and Fortune 1000 medians."
    )
    parser.add_argument("--family", required=True, help='Job family ID or label, e.g. "JF09" or "JF05"')
    parser.add_argument(
        "--seniority",
        default="Senior",
        help='Seniority tier: "Intern / Entry", "Mid / IC", "Senior", "Staff / Principal / Lead", "Exec / VP / Director"',
    )
    parser.add_argument(
        "--market",
        default="Open Market",
        help='Market tier: "Open Market" or "Fortune 1000"',
    )
    parser.add_argument("--offer", type=int, default=None, help="Optional base salary offer in USD (e.g. 220000)")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to all_market_ai_jobs.sqlite")
    parser.add_argument("--analytics", type=Path, default=DEFAULT_ANALYTICS, help="Path to all_market_analytics.json")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit structured JSON output")
    args = parser.parse_args(argv)

    if not args.db.is_file():
        print(f"Error: SQLite database not found: {args.db}", file=sys.stderr)
        return 2

    postings = _load_postings_from_sqlite(args.db)
    analytics = json.loads(args.analytics.read_text(encoding="utf-8")) if args.analytics.is_file() else {}
    result = benchmark_compensation(
        job_family=args.family,
        seniority=args.seniority,
        market_tier=args.market,
        offer_usd=args.offer,
        postings=postings,
        analytics=analytics,
    )

    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(format_human_report(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
