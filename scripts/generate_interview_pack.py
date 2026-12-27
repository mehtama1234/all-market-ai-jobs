"""CLI for generating a Live JD-Backed 5-Round AI Interview Pack from the SQLite corpus."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.interviews import format_interview_pack_markdown, generate_interview_pack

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


def format_human_report(pack: dict[str, Any]) -> str:
    ctx = pack["corpus_context"]
    lines: list[str] = []
    lines.append("=" * 78)
    lines.append("All-Market AI Jobs · Live JD-Backed Interview Simulator & Question Pack")
    lines.append("=" * 78)
    lines.append(f"Track:           {pack['job_family']}")
    lines.append(f"Seniority:       {pack['seniority']}")
    lines.append(f"Loop Duration:   {pack['total_duration_minutes']} min (5 rounds)")
    lines.append(f"Corpus Matches:  {ctx['observed_postings_count']} live postings")

    stacks_fmt = ", ".join(
        f"{s['stack']} ({s['mentions']})" if s.get("mentions", 0) > 0 else f"{s['stack']} [baseline]"
        for s in ctx["top_stacks"]
    )
    lines.append(f"Top 4 Stacks:    {stacks_fmt}")

    if ctx["top_companies"]:
        cos_fmt = ", ".join(f"{c['company']} ({c['open_roles']})" for c in ctx["top_companies"])
    else:
        cos_fmt = "None observed in current open-market snapshot"
    lines.append(f"Top 3 Companies: {cos_fmt}")

    for rnd in pack["rounds"]:
        lines.append("")
        lines.append("-" * 78)
        lines.append(
            f"Round {rnd['round_number']} · {rnd['round_type']} ({rnd['time_minutes']} min)"
        )
        lines.append(f"Title: {rnd['title']}")
        lines.append(f"\nPrompt:\n  {rnd['question']}")
        lines.append("\nStrong-Hire Signals:")
        for sig in rnd["strong_hire_signals"]:
            lines.append(f"  + {sig}")
        lines.append(f"\nCommon Red Flag:\n  ! {rnd['common_red_flag']}")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate a live JD-backed 5-round interview pack tailored to job family (JF01-JF12) and seniority."
    )
    parser.add_argument("--family", required=True, help='Technical job family ID or label, e.g. "JF05" or "JF09"')
    parser.add_argument(
        "--seniority",
        default="Senior",
        help='Seniority tier: "Intern / Entry", "Mid / IC", "Senior", "Staff / Principal / Lead", "Exec / VP / Director"',
    )
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to all_market_ai_jobs.sqlite")
    parser.add_argument("--analytics", type=Path, default=DEFAULT_ANALYTICS, help="Path to all_market_analytics.json")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit structured JSON output")
    parser.add_argument("--md", action="store_true", dest="as_md", help="Emit Markdown interview pack")
    args = parser.parse_args(argv)

    if not args.db.is_file():
        print(f"Error: SQLite database not found: {args.db}", file=sys.stderr)
        return 2

    postings = _load_postings_from_sqlite(args.db)
    analytics = json.loads(args.analytics.read_text(encoding="utf-8")) if args.analytics.is_file() else {}
    try:
        pack = generate_interview_pack(
            job_family=args.family,
            seniority=args.seniority,
            postings=postings,
            analytics=analytics,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.as_json:
        print(json.dumps(pack, indent=2, ensure_ascii=False))
    elif args.as_md:
        print(format_interview_pack_markdown(pack))
    else:
        print(format_human_report(pack))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
