"""Longitudinal snapshot archival and week-over-week delta calculations."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SNAPSHOT_FILE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json$")
CRON_SCHEDULE_LABEL = "Every Monday at 14:00 UTC (cron: 0 14 * * 1)"


def _resolve_snapshot_date(analytics: dict[str, Any], date_str: str | None) -> str:
    if date_str is not None:
        cleaned = date_str.strip()
        if not DATE_RE.match(cleaned):
            raise ValueError(f"date_str must match YYYY-MM-DD, got: {date_str!r}")
        return cleaned
    generated = str(analytics.get("generated_at_utc") or "").strip()
    if len(generated) >= 10 and DATE_RE.match(generated[:10]):
        return generated[:10]
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _normalize_top_companies(analytics: dict[str, Any], limit: int = 20) -> list[dict[str, Any]]:
    raw = analytics.get("top_hiring_companies")
    if raw is None:
        raw = analytics.get("top_companies", [])
    result: list[dict[str, Any]] = []
    for item in raw[:limit]:
        if isinstance(item, dict) and item.get("company"):
            result.append(
                {
                    "company": str(item["company"]),
                    "ai_postings": int(item.get("ai_postings", 0)),
                }
            )
    return result


def save_dated_snapshot(
    analytics: dict[str, Any],
    history_dir: Path,
    date_str: str | None = None,
) -> Path:
    """Write a compact canonical dated snapshot under history_dir/YYYY-MM-DD.json."""
    resolved_date = _resolve_snapshot_date(analytics, date_str)
    history_dir.mkdir(parents=True, exist_ok=True)

    salary = analytics.get("salary_summary") or {}
    compact_salary = {
        "usd_postings_with_salary": int(salary.get("usd_postings_with_salary", 0)),
        "median_midpoint_usd": salary.get("median_midpoint_usd"),
        "p25_midpoint_usd": salary.get("p25_midpoint_usd"),
        "p75_midpoint_usd": salary.get("p75_midpoint_usd"),
    }

    snapshot: dict[str, Any] = {
        "schema": "all_market_ai_jobs.snapshot.v1",
        "date": resolved_date,
        "coverage": dict(analytics.get("coverage") or {}),
        "by_job_family": dict(analytics.get("by_job_family") or {}),
        "cloud_ai_stack_mentions": dict(analytics.get("cloud_ai_stack_mentions") or {}),
        "by_vertical": dict(analytics.get("by_vertical") or {}),
        "salary_summary": compact_salary,
        "top_companies": _normalize_top_companies(analytics),
    }

    out_path = history_dir / f"{resolved_date}.json"
    out_path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out_path


def _pct_delta(delta: int | float, previous: int | float) -> float | None:
    if previous <= 0:
        return None
    return round((delta / previous) * 100.0, 2)


def _compute_rising_counts(
    previous_map: dict[str, Any],
    current_map: dict[str, Any],
    limit: int = 8,
) -> list[dict[str, Any]]:
    movers: list[dict[str, Any]] = []
    for name in set(previous_map) | set(current_map):
        prev_val = int(previous_map.get(name, 0) or 0)
        cur_val = int(current_map.get(name, 0) or 0)
        diff = cur_val - prev_val
        if diff > 0:
            movers.append(
                {
                    "name": name,
                    "previous": prev_val,
                    "current": cur_val,
                    "delta": diff,
                    "delta_pct": _pct_delta(diff, prev_val),
                }
            )
    movers.sort(key=lambda item: (-item["delta"], -item["current"], item["name"]))
    return movers[:limit]


def _build_series_point(snap: dict[str, Any]) -> dict[str, Any]:
    cov = snap.get("coverage") or {}
    sal = snap.get("salary_summary") or {}
    stacks = snap.get("cloud_ai_stack_mentions") or {}
    top_stacks = [
        {"stack": name, "count": int(cnt)}
        for name, cnt in sorted(stacks.items(), key=lambda kv: (-int(kv[1]), kv[0]))[:5]
    ]
    return {
        "date": str(snap["date"]),
        "postings": int(cov.get("deduplicated_ai_postings", 0)),
        "unique_companies": int(cov.get("unique_companies_hiring_ai", 0)),
        "median_usd": sal.get("median_midpoint_usd"),
        "top_stacks": top_stacks,
    }


def compute_trend_deltas(history_dir: Path) -> dict[str, Any]:
    """Load dated snapshots chronologically and compute longitudinal series + WoW deltas."""
    dated_files: list[tuple[str, Path]] = []
    if history_dir.is_dir():
        for path in history_dir.iterdir():
            if not path.is_file():
                continue
            match = SNAPSHOT_FILE_RE.match(path.name)
            if match:
                dated_files.append((match.group(1), path))

    dated_files.sort(key=lambda item: item[0])
    snapshots: list[dict[str, Any]] = []
    for date_label, path in dated_files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not payload.get("date"):
            payload["date"] = date_label
        snapshots.append(payload)

    series = [_build_series_point(snap) for snap in snapshots]

    if not snapshots:
        return {
            "schema": "all_market_ai_jobs.trends.v1",
            "mode": "empty",
            "snapshot_count": 0,
            "latest_date": None,
            "previous_date": None,
            "cron_schedule": CRON_SCHEDULE_LABEL,
            "series": [],
            "deltas": None,
        }

    latest = snapshots[-1]
    if len(snapshots) == 1:
        return {
            "schema": "all_market_ai_jobs.trends.v1",
            "mode": "baseline_established",
            "snapshot_count": 1,
            "latest_date": str(latest["date"]),
            "previous_date": None,
            "cron_schedule": CRON_SCHEDULE_LABEL,
            "series": series,
            "deltas": {
                "postings_delta": 0,
                "postings_delta_pct": 0.0,
                "companies_delta": 0,
                "companies_delta_pct": 0.0,
                "median_usd_delta": 0,
                "fastest_rising_stacks": [],
                "fastest_rising_families": [],
                "new_top_companies": [],
            },
        }

    prev = snapshots[-2]
    prev_cov = prev.get("coverage") or {}
    latest_cov = latest.get("coverage") or {}
    prev_postings = int(prev_cov.get("deduplicated_ai_postings", 0))
    latest_postings = int(latest_cov.get("deduplicated_ai_postings", 0))
    postings_delta = latest_postings - prev_postings

    prev_companies = int(prev_cov.get("unique_companies_hiring_ai", 0))
    latest_companies = int(latest_cov.get("unique_companies_hiring_ai", 0))
    companies_delta = latest_companies - prev_companies

    prev_med = (prev.get("salary_summary") or {}).get("median_midpoint_usd")
    latest_med = (latest.get("salary_summary") or {}).get("median_midpoint_usd")
    median_usd_delta = (
        int(latest_med) - int(prev_med)
        if prev_med is not None and latest_med is not None
        else None
    )

    prev_top_names = {
        str(item.get("company", "")).strip().lower()
        for item in (prev.get("top_companies") or [])
        if isinstance(item, dict) and item.get("company")
    }
    new_top_companies = [
        {
            "company": str(item["company"]),
            "ai_postings": int(item.get("ai_postings", 0)),
        }
        for item in (latest.get("top_companies") or [])
        if isinstance(item, dict)
        and item.get("company")
        and str(item["company"]).strip().lower() not in prev_top_names
    ]
    new_top_companies.sort(key=lambda item: (-item["ai_postings"], item["company"].lower()))

    return {
        "schema": "all_market_ai_jobs.trends.v1",
        "mode": "delta_computed",
        "snapshot_count": len(snapshots),
        "latest_date": str(latest["date"]),
        "previous_date": str(prev["date"]),
        "cron_schedule": CRON_SCHEDULE_LABEL,
        "series": series,
        "deltas": {
            "postings_delta": postings_delta,
            "postings_delta_pct": _pct_delta(postings_delta, prev_postings),
            "companies_delta": companies_delta,
            "companies_delta_pct": _pct_delta(companies_delta, prev_companies),
            "median_usd_delta": median_usd_delta,
            "fastest_rising_stacks": _compute_rising_counts(
                prev.get("cloud_ai_stack_mentions") or {},
                latest.get("cloud_ai_stack_mentions") or {},
            ),
            "fastest_rising_families": _compute_rising_counts(
                prev.get("by_job_family") or {},
                latest.get("by_job_family") or {},
            ),
            "new_top_companies": new_top_companies,
        },
    }
