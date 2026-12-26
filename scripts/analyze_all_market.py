"""Deterministic cross-market analytics over all_market_ai_jobs.sqlite + 3-way comparison."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.extractor import (
    CLOUD_AI_PATTERNS,
    COMPLIANCE_PATTERNS,
    LEGACY_ENTERPRISE_PATTERNS,
    extract_tags,
)

DB_PATH = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
OUT_PATH = REPO_ROOT / "data" / "all_market_analytics.json"
F1000_ANALYTICS = Path(r"C:\Users\mehta\.gemini\antigravity\scratch\fortune-1000-ai-jobs\data\fortune1000_analytics.json")
STARTUP_DB = Path(r"C:\Users\mehta\.gemini\antigravity\scratch\ai-engineering-portfolio\data\canonical\expansion.sqlite")


def _file_sha256(path: Path) -> str:
    if not path.is_file():
        return ""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_analytics() -> dict[str, Any]:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    receipts = [dict(r) for r in conn.execute("SELECT * FROM source_receipts ORDER BY source_key ASC").fetchall()]
    postings = [dict(r) for r in conn.execute("SELECT * FROM job_postings ORDER BY source_name, company_name").fetchall()]
    conn.close()

    by_source = Counter(p["source_name"] for p in postings)
    by_family = Counter(p["job_family"] for p in postings)
    by_seniority = Counter(p["seniority"] for p in postings)
    by_work_mode = Counter(p["work_mode"] for p in postings)
    by_region = Counter(p["region"] for p in postings)
    by_vertical = Counter(p["vertical"] for p in postings)
    by_company = Counter((p["company_norm"], p["company_name"]) for p in postings)

    # Collapse company display names by company_norm
    company_counts: Counter[str] = Counter()
    company_display: dict[str, str] = {}
    for (norm, disp), cnt in by_company.items():
        company_counts[norm] += cnt
        if norm not in company_display:
            company_display[norm] = disp

    cloud_ai_counts: Counter[str] = Counter()
    legacy_counts: Counter[str] = Counter()
    compliance_counts: Counter[str] = Counter()
    vertical_families: dict[str, Counter[str]] = defaultdict(Counter)
    vertical_stacks: dict[str, Counter[str]] = defaultdict(Counter)

    usd_midpoints: list[int] = []
    usd_by_family: dict[str, list[int]] = defaultdict(list)
    usd_by_seniority: dict[str, list[int]] = defaultdict(list)
    full_jd_count = 0

    for p in postings:
        desc = p.get("description_text") or ""
        if len(desc) >= 120:
            full_jd_count += 1
        combined = f"{p['title']}\n{desc}"
        c_tags = extract_tags(combined, CLOUD_AI_PATTERNS)
        l_tags = extract_tags(combined, LEGACY_ENTERPRISE_PATTERNS)
        comp_tags = extract_tags(combined, COMPLIANCE_PATTERNS)

        vertical_families[p["vertical"]][p["job_family"]] += 1
        for t in c_tags:
            cloud_ai_counts[t] += 1
            vertical_stacks[p["vertical"]][t] += 1
        for t in l_tags:
            legacy_counts[t] += 1
        for t in comp_tags:
            compliance_counts[t] += 1

        if p.get("salary_min") and p.get("salary_max") and (p.get("salary_currency") or "USD").upper() in ("", "USD"):
            mid = (int(p["salary_min"]) + int(p["salary_max"])) // 2
            usd_midpoints.append(mid)
            usd_by_family[p["job_family"]].append(mid)
            usd_by_seniority[p["seniority"]].append(mid)

    unique_companies = len(company_counts)
    single_role_companies = sum(1 for _, c in company_counts.items() if c == 1)
    top10_postings = sum(c for _, c in company_counts.most_common(10))

    top_companies = [
        {"company": company_display[norm], "ai_postings": cnt}
        for norm, cnt in company_counts.most_common(30)
    ]

    vertical_breakdown = {
        vert: {
            "ai_postings": by_vertical[vert],
            "top_job_families": vertical_families[vert].most_common(4),
            "top_stacks": vertical_stacks[vert].most_common(6),
        }
        for vert, _ in by_vertical.most_common()
    }

    salary_summary = {
        "usd_postings_with_salary": len(usd_midpoints),
        "median_midpoint_usd": int(statistics.median(usd_midpoints)) if usd_midpoints else None,
        "p25_midpoint_usd": int(statistics.quantiles(usd_midpoints, n=4)[0]) if len(usd_midpoints) >= 4 else None,
        "p75_midpoint_usd": int(statistics.quantiles(usd_midpoints, n=4)[2]) if len(usd_midpoints) >= 4 else None,
        "by_job_family_median_usd": {
            fam: {"count": len(vals), "median_usd": int(statistics.median(vals))}
            for fam, vals in sorted(usd_by_family.items(), key=lambda kv: -len(kv[1]))
            if len(vals) >= 2
        },
        "by_seniority_median_usd": {
            sen: {"count": len(vals), "median_usd": int(statistics.median(vals))}
            for sen, vals in sorted(usd_by_seniority.items(), key=lambda kv: -len(kv[1]))
            if len(vals) >= 2
        },
    }

    # Read-only reference comparison
    f1000_ref = {}
    if F1000_ANALYTICS.is_file():
        f_data = json.loads(F1000_ANALYTICS.read_text(encoding="utf-8"))
        f1000_ref = {
            "companies_audited": f_data["coverage"]["total_companies_audited"],
            "ai_postings": f_data["coverage"]["total_ai_postings"],
            "median_midpoint_usd": f_data["salary_summary"]["median_midpoint_usd"],
        }

    startup_sha = _file_sha256(STARTUP_DB)

    report = {
        "schema": "all_market_ai_jobs.analytics.v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "coverage": {
            "sources_audited": len(receipts),
            "sources_ok": sum(1 for r in receipts if r["status"] == "ok"),
            "sources_blocked_or_error": sum(1 for r in receipts if r["status"] != "ok"),
            "raw_items_scanned": sum(int(r["raw_items_scanned"]) for r in receipts),
            "deduplicated_ai_postings": len(postings),
            "postings_with_full_jd": full_jd_count,
            "unique_companies_hiring_ai": unique_companies,
            "single_role_long_tail_companies": single_role_companies,
            "long_tail_company_share_pct": round(100.0 * single_role_companies / max(unique_companies, 1), 1),
            "top10_company_posting_share_pct": round(100.0 * top10_postings / max(len(postings), 1), 1),
        },
        "source_receipts": receipts,
        "by_source": dict(by_source.most_common()),
        "by_job_family": dict(by_family.most_common()),
        "by_seniority": dict(by_seniority.most_common()),
        "by_work_mode": dict(by_work_mode.most_common()),
        "by_region": dict(by_region.most_common()),
        "by_vertical": dict(by_vertical.most_common()),
        "cloud_ai_stack_mentions": dict(cloud_ai_counts.most_common()),
        "legacy_enterprise_mentions": dict(legacy_counts.most_common()),
        "compliance_mandate_mentions": dict(compliance_counts.most_common()),
        "salary_summary": salary_summary,
        "top_hiring_companies": top_companies,
        "vertical_breakdown": vertical_breakdown,
        "cross_market_reference": {
            "fortune_1000_audit": f1000_ref,
            "startup_ats_baseline": {
                "baseline_postings": 3341,
                "baseline_companies": 389,
                "wave5_live_postings": 21328,
                "wave5_boards": 346,
                "expansion_sqlite_sha256": startup_sha,
                "expansion_sqlite_unmodified": startup_sha.upper()
                == "8A7F48965217673224AEAE78CCDD8FCE76746F4A915D877748116C3655BC095B",
            },
        },
    }
    OUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Wrote {OUT_PATH} ({len(postings)} deduplicated AI postings across {unique_companies} unique companies)")
    return report


if __name__ == "__main__":
    run_analytics()
