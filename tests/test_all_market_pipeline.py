"""Unit and integrity tests for the All-Market AI Jobs Census pipeline."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.db import AllMarketJobsDB, compute_posting_hash, normalize_company
from all_market_ai_jobs.extractor import (
    analyze_posting,
    classify_job_family,
    classify_region,
    classify_seniority,
    classify_vertical,
    classify_work_mode,
    extract_salary_range,
    is_ai_posting,
    strip_html,
)
from all_market_ai_jobs.trends import compute_trend_deltas, save_dated_snapshot


def test_company_normalization_and_cross_source_dedup() -> None:
    assert normalize_company("Acme Labs, Inc.") == "acme labs"
    assert normalize_company("Acme Labs Inc") == "acme labs"
    h1 = compute_posting_hash("Acme Labs, Inc.", "Senior AI Engineer", "https://remotive.com/1")
    h2 = compute_posting_hash("Acme Labs", "  senior  ai engineer ", "https://remoteok.com/99")
    assert h1 == h2


def test_ai_filter_families_verticals_and_regions() -> None:
    assert is_ai_posting("Senior AI Engineer")
    assert is_ai_posting("Founding ML Engineer", "Build PyTorch inference with vLLM")
    assert is_ai_posting("Backend Engineer", "Build LLM agents with LangGraph and RAG pipelines")
    assert not is_ai_posting("Account Executive", "Manage enterprise SaaS renewals")

    assert classify_job_family("AI Security Red Team Engineer").startswith("JF09")
    assert classify_job_family("Agentic AI Automation Engineer (n8n / MCP)").startswith("JF04")
    assert classify_job_family("MLOps & vLLM Inference Platform Engineer").startswith("JF05")
    assert classify_job_family("Forward Deployed AI Solutions Engineer").startswith("JF11")

    assert classify_seniority("Founding AI Engineer") == "Exec / VP / Director"
    assert classify_seniority("Staff ML Engineer") == "Staff / Principal / Lead"
    assert classify_seniority("Senior Data Scientist") == "Senior"
    assert classify_seniority("AI Engineering Intern") == "Intern / Entry"

    assert classify_region("San Francisco, CA / US Only") == "United States"
    assert classify_region("Berlin, Germany") == "Europe / UK"
    assert classify_region("Worldwide") == "Global / Worldwide"
    assert classify_work_mode("Remote - Worldwide") == "Remote"
    assert classify_work_mode("New York (Hybrid)") == "Hybrid"
    assert classify_vertical("MedScan AI", "Clinical AI Scientist", "HIPAA compliant radiology diagnostics") == "Healthcare & Biotech"


def test_salary_extraction_full_and_k_notation() -> None:
    assert extract_salary_range("Base salary: $160,000 - $210,000 USD") == (160000, 210000, "USD")
    assert extract_salary_range("Comp: $140k-$190k + equity") == (140000, 190000, "USD")
    assert extract_salary_range("Competitive salary") == (None, None, "")

    jd = "<p>Build voice AI agents using LiveKit, Anthropic Claude, and Cursor on AWS Bedrock. SOC 2 Type II. $150k - $200k.</p>"
    res = analyze_posting("VoiceCo", "Senior AI Engineer", "Remote (US)", jd)
    assert strip_html(jd).startswith("Build voice AI")
    assert res["salary_min"] == 150000 and res["salary_max"] == 200000
    assert "Anthropic / Claude" in res["cloud_ai_tags"]
    assert "Voice / Realtime Audio (LiveKit / Whisper)" in res["cloud_ai_tags"]
    assert "AI Coding & Workflow Tools (Cursor / n8n / Zapier)" in res["cloud_ai_tags"]
    assert "SOC 2 / ISO 27001 / ISO 42001" in res["compliance_tags"]


def test_sqlite_store_deduplicates_and_keeps_longer_jd(tmp_path: Path) -> None:
    db = AllMarketJobsDB(tmp_path / "am.sqlite")
    try:
        db.upsert_receipt(
            {
                "source_key": "remotive",
                "source_name": "remotive",
                "endpoint": "https://remotive.com/api/remote-jobs",
                "status": "ok",
                "http_status": 200,
                "raw_items_scanned": 50,
                "ai_jobs_matched": 1,
                "jds_with_text": 1,
                "elapsed_ms": 250.0,
                "error_note": "",
                "checked_at_utc": "2026-12-26T00:00:00Z",
            }
        )
        ph = compute_posting_hash("Acme AI", "Senior AI Engineer", "1")
        row = {
            "posting_hash": ph,
            "source_name": "remotive",
            "external_id": "1",
            "company_name": "Acme AI",
            "company_norm": "acme ai",
            "title": "Senior AI Engineer",
            "location": "Remote",
            "region": "Global / Worldwide",
            "work_mode": "Remote",
            "vertical": "Enterprise SaaS & B2B",
            "job_family": "JF03 · Applied AI, RAG & Data Science",
            "seniority": "Senior",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": "",
            "posted_at": "2026-12-25",
            "url": "https://example.com/1",
            "description_text": "Short",
            "tags_json": "[]",
            "collected_at_utc": "2026-12-26T00:00:00Z",
        }
        db.upsert_posting(row)
        db.upsert_posting(
            dict(
                row,
                source_name="remoteok",
                description_text="Detailed AI engineering role building production RAG and LLM agents. " * 4,
                salary_min=160000,
                salary_max=200000,
                salary_currency="USD",
            )
        )
        db.commit()
        counts = db.summary_counts()
        assert counts["deduplicated_ai_postings"] == 1
        assert counts["postings_with_full_jd"] == 1
        assert counts["unique_companies"] == 1
    finally:
        db.close()


def test_analytics_integrity_when_present() -> None:
    p = REPO_ROOT / "data" / "all_market_analytics.json"
    if p.is_file():
        data = json.loads(p.read_text(encoding="utf-8"))
        assert data["schema"] == "all_market_ai_jobs.analytics.v1"
        assert data["coverage"]["raw_items_scanned"] > 500
        assert data["coverage"]["deduplicated_ai_postings"] > 50
        assert data["coverage"]["unique_companies_hiring_ai"] > 30
        sha = data.get("cross_market_reference", {}).get("startup_ats_baseline", {}).get("expansion_sqlite_sha256", "")
        if sha:
            assert data["cross_market_reference"]["startup_ats_baseline"]["expansion_sqlite_unmodified"] is True


def test_web_atlas_html_zero_cdn_and_all_17_profiles() -> None:
    html_path = REPO_ROOT / "docs" / "index.html"
    assert html_path.is_file(), "docs/index.html must be generated by scripts/build_web_atlas.py"
    html = html_path.read_text(encoding="utf-8")
    lower = html.lower()
    assert '<script src="http' not in lower
    assert '<link href="http' not in lower
    for idx in range(1, 13):
        pid = f"JF{idx:02d}"
        assert pid in html, f"Missing technical profile {pid} in docs/index.html"
    for idx in range(1, 6):
        pid = f"NE{idx:02d}"
        assert pid in html, f"Missing non-engineering profile {pid} in docs/index.html"
    assert "Longitudinal Market Velocity" in html
    assert 'id="velocity"' in html
    for banned in ("revolutionary", "paradigm shift", "state-of-the-art", "holistic", "unlocks", "seamless"):
        assert banned not in lower, f"Banned cliché found in docs/index.html: {banned}"


def _sample_analytics(
    *,
    generated_at: str,
    postings: int,
    companies: int,
    median_usd: int,
    stacks: dict[str, int],
    families: dict[str, int],
    top_companies: list[dict[str, object]],
) -> dict[str, object]:
    return {
        "schema": "all_market_ai_jobs.analytics.v1",
        "generated_at_utc": generated_at,
        "coverage": {
            "deduplicated_ai_postings": postings,
            "unique_companies_hiring_ai": companies,
        },
        "by_job_family": families,
        "cloud_ai_stack_mentions": stacks,
        "by_vertical": {"DevTools, Cloud & AI Infra": postings // 2, "Enterprise SaaS & B2B": postings - postings // 2},
        "salary_summary": {
            "usd_postings_with_salary": 25,
            "median_midpoint_usd": median_usd,
            "p25_midpoint_usd": median_usd - 30000,
            "p75_midpoint_usd": median_usd + 30000,
        },
        "top_hiring_companies": top_companies,
    }


def test_save_dated_snapshot_and_baseline_mode(tmp_path: Path) -> None:
    history_dir = tmp_path / "history"
    analytics = _sample_analytics(
        generated_at="2026-12-26T18:29:05+00:00",
        postings=357,
        companies=246,
        median_usd=185000,
        stacks={"Python": 213, "AWS / Bedrock": 94, "Anthropic / Claude": 70},
        families={"JF03 · Applied AI, RAG & Data Science": 139, "JF04 · Agents & Autonomous Coding": 54},
        top_companies=[{"company": "Nebius", "ai_postings": 12}, {"company": "Mistral.ai", "ai_postings": 11}],
    )
    snap_path = save_dated_snapshot(analytics, history_dir)
    assert snap_path == history_dir / "2026-12-26.json"
    saved = json.loads(snap_path.read_text(encoding="utf-8"))
    assert saved["date"] == "2026-12-26"
    for key in ("coverage", "by_job_family", "cloud_ai_stack_mentions", "by_vertical", "salary_summary", "top_companies"):
        assert key in saved

    trends = compute_trend_deltas(history_dir)
    assert trends["mode"] == "baseline_established"
    assert trends["snapshot_count"] == 1
    assert trends["latest_date"] == "2026-12-26"
    assert trends["previous_date"] is None
    assert len(trends["series"]) == 1
    assert trends["series"][0]["postings"] == 357
    assert trends["series"][0]["unique_companies"] == 246
    assert trends["series"][0]["median_usd"] == 185000
    assert trends["deltas"]["postings_delta"] == 0
    assert trends["deltas"]["companies_delta"] == 0
    assert trends["deltas"]["median_usd_delta"] == 0
    assert trends["deltas"]["fastest_rising_stacks"] == []


def test_compute_trend_deltas_multi_snapshot_ordering_and_exact_deltas(tmp_path: Path) -> None:
    history_dir = tmp_path / "history"
    # Write snapshots intentionally out of chronological order to verify sorting.
    snap_w3 = _sample_analytics(
        generated_at="2027-01-11T14:00:00+00:00",
        postings=420,
        companies=280,
        median_usd=195000,
        stacks={"Python": 250, "Anthropic / Claude": 110, "AWS / Bedrock": 100, "vLLM / SGLang / TensorRT": 28},
        families={"JF03 · Applied AI, RAG & Data Science": 150, "JF04 · Agents & Autonomous Coding": 82},
        top_companies=[
            {"company": "Nebius", "ai_postings": 15},
            {"company": "Cursor Labs", "ai_postings": 9},
            {"company": "Anthropic", "ai_postings": 7},
        ],
    )
    snap_w1 = _sample_analytics(
        generated_at="2026-12-28T14:00:00+00:00",
        postings=350,
        companies=240,
        median_usd=180000,
        stacks={"Python": 200, "Anthropic / Claude": 65, "AWS / Bedrock": 90, "vLLM / SGLang / TensorRT": 10},
        families={"JF03 · Applied AI, RAG & Data Science": 135, "JF04 · Agents & Autonomous Coding": 50},
        top_companies=[{"company": "Nebius", "ai_postings": 12}],
    )
    snap_w2 = _sample_analytics(
        generated_at="2027-01-04T14:00:00+00:00",
        postings=380,
        companies=260,
        median_usd=187500,
        stacks={"Python": 225, "Anthropic / Claude": 80, "AWS / Bedrock": 95, "vLLM / SGLang / TensorRT": 16},
        families={"JF03 · Applied AI, RAG & Data Science": 142, "JF04 · Agents & Autonomous Coding": 62},
        top_companies=[{"company": "Nebius", "ai_postings": 13}, {"company": "Mistral.ai", "ai_postings": 10}],
    )

    save_dated_snapshot(snap_w3, history_dir)
    save_dated_snapshot(snap_w1, history_dir)
    save_dated_snapshot(snap_w2, history_dir)

    trends = compute_trend_deltas(history_dir)
    assert trends["mode"] == "delta_computed"
    assert trends["snapshot_count"] == 3
    assert [pt["date"] for pt in trends["series"]] == ["2026-12-28", "2027-01-04", "2027-01-11"]
    assert trends["previous_date"] == "2027-01-04"
    assert trends["latest_date"] == "2027-01-11"

    deltas = trends["deltas"]
    assert deltas["postings_delta"] == 40
    assert deltas["companies_delta"] == 20
    assert deltas["median_usd_delta"] == 7500
    assert deltas["fastest_rising_stacks"][0]["name"] == "Anthropic / Claude"
    assert deltas["fastest_rising_stacks"][0]["delta"] == 30
    assert deltas["fastest_rising_families"][0]["name"] == "JF04 · Agents & Autonomous Coding"
    assert deltas["fastest_rising_families"][0]["delta"] == 20
    new_cos = [c["company"] for c in deltas["new_top_companies"]]
    assert new_cos == ["Cursor Labs", "Anthropic"]


def test_longitudinal_history_and_trend_deltas_files_exist() -> None:
    history_dir = REPO_ROOT / "data" / "history"
    deltas_path = REPO_ROOT / "data" / "trend_deltas.json"
    assert history_dir.is_dir(), "data/history/ directory must exist"
    snapshots = sorted(history_dir.glob("*.json"))
    assert len(snapshots) >= 1, "At least one dated snapshot must exist in data/history/"
    assert deltas_path.is_file(), "data/trend_deltas.json must exist"
    trends = json.loads(deltas_path.read_text(encoding="utf-8"))
    assert trends["schema"] == "all_market_ai_jobs.trends.v1"
    assert trends["snapshot_count"] == len(snapshots)
    assert trends["mode"] in {"baseline_established", "delta_computed"}
    assert len(trends["series"]) == len(snapshots)
