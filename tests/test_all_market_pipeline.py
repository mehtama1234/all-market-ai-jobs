"""Unit and integrity tests for the All-Market AI Jobs Census pipeline."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.comp import benchmark_compensation
from all_market_ai_jobs.cooccurrence import build_stack_cooccurrence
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
from all_market_ai_jobs.interviews import (
    ROUND_TYPES,
    TECHNICAL_FAMILY_IDS,
    format_interview_pack_markdown,
    generate_interview_pack,
)
from all_market_ai_jobs.matcher import match_skills_against_corpus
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
    assert "Skill &amp; Resume Matcher" in html
    assert 'id="matcher"' in html
    assert "Compare Any 2 AI Career Tracks Head-to-Head" in html
    assert 'id="compare"' in html
    assert 'id="compareTrackA"' in html
    assert 'id="compareTrackB"' in html
    assert 'href="exports/ai_jobs_feed.xml"' in html
    assert '"matcher_catalog":' in html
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


def test_match_skills_against_corpus_scoring_gaps_and_salary_band() -> None:
    postings = [
        {
            "company_name": "VectorScale AI",
            "title": "Senior Applied AI Engineer",
            "job_family": "JF03 · Applied AI, RAG & Data Science",
            "region": "United States",
            "url": "https://example.com/jobs/1",
            "description_text": "Build production RAG pipelines in Python with PyTorch, AWS Bedrock, and Kubernetes. Also uses TypeScript and Anthropic Claude.",
            "salary_min": 180000,
            "salary_max": 220000,
            "salary_currency": "USD",
        },
        {
            "company_name": "AgentForge",
            "title": "Agentic Workflow Engineer",
            "job_family": "JF04 · Agents & Autonomous Coding",
            "region": "United States",
            "url": "https://example.com/jobs/2",
            "description_text": "Ship LangGraph and MCP agents with Anthropic Claude, TypeScript, and Python on AWS.",
            "salary_min": 150000,
            "salary_max": 190000,
            "salary_currency": "USD",
        },
        {
            "company_name": "InferOps Cloud",
            "title": "AI Inference Platform Engineer",
            "job_family": "JF05 · Inference, Serving & AI Platform",
            "region": "Europe / UK",
            "url": "https://example.com/jobs/3",
            "description_text": "Serve PyTorch models on Kubernetes with vLLM, CUDA, and Python. SOC 2 compliant.",
            "salary_min": 210000,
            "salary_max": 250000,
            "salary_currency": "USD",
        },
        {
            "company_name": "GuardRail Sec",
            "title": "AI Security Engineer",
            "job_family": "JF09 · Security, Safety & Model Risk",
            "region": "United States",
            "url": "https://example.com/jobs/4",
            "description_text": "Secure LLM gateways with SOC 2, GDPR, and TypeScript dashboards on GCP Vertex AI.",
            "salary_min": 230000,
            "salary_max": 270000,
            "salary_currency": "USD",
        },
        {
            "company_name": "EnterpriseData Corp",
            "title": "Lead Data Platform AI Engineer",
            "job_family": "JF11 · Forward-Deployed & AI Solutions/GTM",
            "region": "Global / Worldwide",
            "url": "https://example.com/jobs/5",
            "description_text": "Integrate Databricks, Kafka, Snowflake, and TypeScript with GCP Vertex AI and Anthropic Claude.",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": "",
        },
    ]
    analytics = {
        "salary_summary": {
            "median_midpoint_usd": 190000,
            "by_job_family_median_usd": {
                "JF03 · Applied AI, RAG & Data Science": {"count": 10, "median_usd": 195000},
                "JF04 · Agents & Autonomous Coding": {"count": 5, "median_usd": 170000},
                "JF05 · Inference, Serving & AI Platform": {"count": 4, "median_usd": 230000},
                "JF09 · Security, Safety & Model Risk": {"count": 3, "median_usd": 250000},
            },
        }
    }

    res = match_skills_against_corpus("Python, PyTorch, AWS, RAG, Kubernetes", postings, analytics)

    assert res["detected_skills"] == [
        "AWS / Bedrock",
        "Kubernetes / Docker",
        "PyTorch",
        "Python",
        "RAG / Vector Search",
    ]

    # Top 4 job families ranked with JF03 first
    assert len(res["recommended_families"]) == 4
    assert res["recommended_families"][0]["job_family"] == "JF03 · Applied AI, RAG & Data Science"
    assert res["recommended_families"][0]["observed_median_usd"] == 195000
    assert res["recommended_families"][0]["match_score"] > res["recommended_families"][-1]["match_score"]

    # Top matching jobs ordered with VectorScale AI first (5/7 skills matched)
    assert len(res["top_matching_jobs"]) >= 3
    top_job = res["top_matching_jobs"][0]
    assert top_job["company"] == "VectorScale AI"
    assert top_job["family"] == "JF03 · Applied AI, RAG & Data Science"
    assert top_job["region"] == "United States"
    assert top_job["url"] == "https://example.com/jobs/1"
    assert "RAG / Vector Search" in top_job["matched_skills"]
    assert "TypeScript / Next.js / React" in top_job["missing_skills"]
    assert top_job["overlap_pct"] > 50.0

    # Highest-ROI missing skills (top 6, none in detected_skills, TypeScript #1 appearing in 4/5 postings)
    missing = res["highest_roi_missing_skills"]
    assert 1 <= len(missing) <= 6
    detected_set = set(res["detected_skills"])
    assert all(m["skill"] not in detected_set for m in missing)
    assert missing[0]["skill"] == "TypeScript / Next.js / React"
    assert missing[0]["count"] == 4
    assert missing[0]["share_pct"] == 80.0

    # Estimated USD band from matched postings (midpoints: 200k, 170k, 230k)
    band = res["estimated_usd_band"]
    assert band["source"] == "matched_usd_postings"
    assert band["sample_size"] == 3
    assert band["p25"] == 170000
    assert band["median"] == 200000
    assert band["p75"] == 230000


def test_match_skills_against_corpus_salary_fallback_and_compliance_resume() -> None:
    postings = [
        {
            "company_name": "MedTrust AI",
            "title": "Clinical AI Compliance Engineer",
            "job_family": "JF10 · Clinical, Bio & Regulated AI",
            "region": "United States",
            "url": "https://example.com/med/1",
            "description_text": "HIPAA compliant FHIR pipelines on Azure OpenAI with SOC 2 auditing and Python.",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": "",
        }
    ]
    analytics = {
        "salary_summary": {
            "median_midpoint_usd": 185000,
            "by_job_family_median_usd": {
                "JF10 · Clinical, Bio & Regulated AI": {"count": 2, "median_usd": 210000},
            },
        }
    }
    resume_text = "Staff engineer shipping HIPAA and SOC 2 healthcare APIs integrated with Epic FHIR on Azure."
    res = match_skills_against_corpus(resume_text, postings, analytics)
    assert "HIPAA / PHI" in res["detected_skills"]
    assert "Epic / HL7 / FHIR" in res["detected_skills"]
    assert "SOC 2 / ISO 27001 / ISO 42001" in res["detected_skills"]
    assert "Azure / Azure OpenAI" in res["detected_skills"]
    assert res["estimated_usd_band"]["source"] == "top_family_median_fallback"
    assert res["estimated_usd_band"]["median"] == 210000
    assert res["estimated_usd_band"]["p25"] < 210000 < res["estimated_usd_band"]["p75"]


def test_public_open_data_feeds_integrity_and_web_links() -> None:
    exports_dir = REPO_ROOT / "docs" / "exports"
    csv_path = exports_dir / "all_market_ai_jobs.csv"
    summary_path = exports_dir / "all_market_summary.json"
    atom_path = exports_dir / "ai_jobs_feed.xml"
    manifest_path = exports_dir / "feed_manifest.json"
    analytics_path = REPO_ROOT / "data" / "all_market_analytics.json"
    html_path = REPO_ROOT / "docs" / "index.html"

    assert csv_path.is_file(), "docs/exports/all_market_ai_jobs.csv must exist"
    assert summary_path.is_file(), "docs/exports/all_market_summary.json must exist"
    assert atom_path.is_file(), "docs/exports/ai_jobs_feed.xml must exist"
    assert manifest_path.is_file(), "docs/exports/feed_manifest.json must exist"

    analytics = json.loads(analytics_path.read_text(encoding="utf-8"))
    expected_rows = int(analytics["coverage"]["deduplicated_ai_postings"])

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == [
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
        csv_rows = list(reader)
    assert len(csv_rows) == expected_rows

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["schema"] == "all_market_ai_jobs.summary.v1"
    for key in (
        "coverage",
        "source_receipts",
        "by_job_family",
        "cloud_ai_stack_mentions",
        "by_vertical",
        "salary_summary",
        "trend_deltas",
    ):
        assert key in summary, f"Missing {key} in all_market_summary.json"
    assert summary["coverage"]["deduplicated_ai_postings"] == expected_rows

    # Parse and validate Atom 1.0 RSS feed
    atom_ns = "http://www.w3.org/2005/Atom"
    atom_root = ET.fromstring(atom_path.read_text(encoding="utf-8"))
    assert atom_root.tag == f"{{{atom_ns}}}feed"
    assert (atom_root.findtext(f"{{{atom_ns}}}title") or "").strip()
    assert (atom_root.findtext(f"{{{atom_ns}}}id") or "").strip()
    assert (atom_root.findtext(f"{{{atom_ns}}}updated") or "").strip()
    atom_entries = atom_root.findall(f"{{{atom_ns}}}entry")
    assert 50 < len(atom_entries) <= 100
    for entry in atom_entries:
        assert (entry.findtext(f"{{{atom_ns}}}title") or "").strip()
        assert (entry.findtext(f"{{{atom_ns}}}id") or "").strip()
        assert (entry.findtext(f"{{{atom_ns}}}updated") or "").strip()
        author_name = entry.find(f"{{{atom_ns}}}author/{{{atom_ns}}}name")
        assert author_name is not None and (author_name.text or "").strip()
        category = entry.find(f"{{{atom_ns}}}category")
        assert category is not None and (category.attrib.get("term") or "").strip()
        summary_text = (entry.findtext(f"{{{atom_ns}}}summary") or "").strip()
        assert "Region:" in summary_text and "Work Mode:" in summary_text and "Vertical:" in summary_text

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["schema"] == "all_market_ai_jobs.feeds.v1"
    assert manifest["counts"]["deduplicated_ai_postings"] == expected_rows
    assert manifest["counts"]["atom_feed_entries"] == len(atom_entries)
    entries = {item["name"]: item for item in manifest["files"]}
    assert set(entries.keys()) == {"all_market_ai_jobs.csv", "all_market_summary.json", "ai_jobs_feed.xml"}

    for name, item in entries.items():
        target = exports_dir / name
        assert target.is_file()
        raw_bytes = target.read_bytes()
        assert b"\r\n" not in raw_bytes, f"CRLF line endings found in {target}"
        assert item["byte_size"] == len(raw_bytes)
        actual_sha = hashlib.sha256(raw_bytes).hexdigest()
        assert item["sha256"] == actual_sha
        expected_count = len(atom_entries) if name == "ai_jobs_feed.xml" else expected_rows
        assert item["row_count"] == expected_count

    assert b"\r\n" not in manifest_path.read_bytes(), "CRLF line endings found in feed_manifest.json"

    html = html_path.read_text(encoding="utf-8")
    lower = html.lower()
    assert '<script src="http' not in lower
    assert '<link href="http' not in lower
    assert "Open Data Downloads" in html
    assert 'href="exports/all_market_ai_jobs.csv"' in html
    assert 'href="exports/all_market_summary.json"' in html
    assert 'href="exports/ai_jobs_feed.xml"' in html
    assert 'href="exports/feed_manifest.json"' in html
    assert 'id="compare"' in html


def test_benchmark_compensation_open_market_fortune1000_and_verdicts() -> None:
    postings = [
        {
            "company_name": "GuardRail Sec",
            "title": "Senior AI Security Engineer",
            "job_family": "JF09 · Security, Safety & Model Risk",
            "seniority": "Senior",
            "region": "United States",
            "salary_min": 210000,
            "salary_max": 260000,
            "salary_currency": "USD",
            "url": "https://example.com/jf09-1",
        },
        {
            "company_name": "ShieldAI Ops",
            "title": "AI Red Team Engineer",
            "job_family": "JF09 · Security, Safety & Model Risk",
            "seniority": "Mid / IC",
            "region": "United States",
            "salary_min": 180000,
            "salary_max": 220000,
            "salary_currency": "USD",
            "url": "https://example.com/jf09-2",
        },
        {
            "company_name": "AlphaRAG",
            "title": "Senior Applied AI Engineer",
            "job_family": "JF03 · Applied AI, RAG & Data Science",
            "seniority": "Senior",
            "region": "United States",
            "salary_min": 160000,
            "salary_max": 180000,
            "salary_currency": "USD",
            "url": "https://example.com/jf03-1",
        },
        {
            "company_name": "BetaRAG",
            "title": "Senior ML Engineer",
            "job_family": "JF03 · Applied AI, RAG & Data Science",
            "seniority": "Senior",
            "region": "United States",
            "salary_min": 180000,
            "salary_max": 200000,
            "salary_currency": "USD",
            "url": "https://example.com/jf03-2",
        },
        {
            "company_name": "GammaRAG",
            "title": "Senior Data Scientist",
            "job_family": "JF03 · Applied AI, RAG & Data Science",
            "seniority": "Senior",
            "region": "United States",
            "salary_min": 200000,
            "salary_max": 220000,
            "salary_currency": "USD",
            "url": "https://example.com/jf03-3",
        },
        {
            "company_name": "DeltaRAG",
            "title": "Senior GenAI Engineer",
            "job_family": "JF03 · Applied AI, RAG & Data Science",
            "seniority": "Senior",
            "region": "United States",
            "salary_min": 220000,
            "salary_max": 260000,
            "salary_currency": "USD",
            "url": "https://example.com/jf03-4",
        },
        {
            "company_name": "EuroAI",
            "title": "AI Engineer",
            "job_family": "JF03 · Applied AI, RAG & Data Science",
            "seniority": "Senior",
            "region": "Europe / UK",
            "salary_min": 70000,
            "salary_max": 90000,
            "salary_currency": "EUR",
            "url": "https://example.com/eur-1",
        },
    ]
    analytics = {
        "salary_summary": {
            "usd_postings_with_salary": 33,
            "median_midpoint_usd": 185000,
            "p25_midpoint_usd": 146250,
            "p75_midpoint_usd": 218975,
            "by_job_family_median_usd": {
                "JF03 · Applied AI, RAG & Data Science": {"count": 13, "median_usd": 195000},
                "JF09 · Security, Safety & Model Risk": {"count": 4, "median_usd": 247500},
            },
        }
    }

    # 1. Calibrated Open Market JF09 Senior with offer
    res_jf09 = benchmark_compensation("JF09", "Senior", "Open Market", 220000, postings, analytics)
    band = res_jf09["target_band_usd"]
    assert band["basis"] == "calibrated_from_corpus"
    assert band["median"] == 247500
    assert band["p25"] < band["median"] < band["p75"]
    assert 0 <= res_jf09["offer_percentile"] <= 100
    assert res_jf09["offer_verdict"] == "P25–Median"
    assert len(res_jf09["comparable_live_postings"]) == 6
    assert res_jf09["comparable_live_postings"][0]["company"] == "GuardRail Sec"
    assert all(c["url"].startswith("https://") for c in res_jf09["comparable_live_postings"])
    assert all(c["company"] != "EuroAI" for c in res_jf09["comparable_live_postings"])
    assert len(res_jf09["negotiation_levers"]) == 3

    # 2. All 4 verdict buckets & monotonic percentiles
    low = benchmark_compensation("JF09", "Senior", "Open Market", band["p25"] - 20000, postings, analytics)
    mid_lo = benchmark_compensation("JF09", "Senior", "Open Market", band["p25"] + 5000, postings, analytics)
    mid_hi = benchmark_compensation("JF09", "Senior", "Open Market", band["median"] + 5000, postings, analytics)
    high = benchmark_compensation("JF09", "Senior", "Open Market", band["p75"] + 25000, postings, analytics)
    assert low["offer_verdict"] == "Below P25"
    assert mid_lo["offer_verdict"] == "P25–Median"
    assert mid_hi["offer_verdict"] == "Median–P75"
    assert high["offer_verdict"] == "Top Quartile (Above P75)"
    assert low["offer_percentile"] < mid_lo["offer_percentile"] < mid_hi["offer_percentile"] < high["offer_percentile"]

    # 3. Observed exact slice (>=4 USD postings in JF03 Senior)
    res_obs = benchmark_compensation("JF03", "Senior", "Open Market", None, postings, analytics)
    assert res_obs["target_band_usd"]["basis"] == "observed_slice"
    assert res_obs["target_band_usd"]["sample_size"] == 4
    assert res_obs["offer_percentile"] is None
    assert res_obs["offer_verdict"] is None

    # 4. Fortune 1000 tier (JF05 observed $246,150 reference & Staff scaling)
    res_f1_jf05 = benchmark_compensation("JF05", "Senior", "Fortune 1000", 250000, postings, analytics)
    assert res_f1_jf05["query"]["market_tier"] == "Fortune 1000"
    assert res_f1_jf05["target_band_usd"]["basis"] == "calibrated_from_corpus"
    assert res_f1_jf05["target_band_usd"]["reference_median_usd"] == 246150
    assert res_f1_jf05["target_band_usd"]["median"] == 246000
    assert res_f1_jf05["offer_verdict"] == "Median–P75"
    assert len(res_f1_jf05["negotiation_levers"]) == 3

    res_f1_staff = benchmark_compensation("JF05", "Staff / Principal / Lead", "Fortune 1000", 250000, postings, analytics)
    assert res_f1_staff["target_band_usd"]["median"] > res_f1_jf05["target_band_usd"]["median"]

    # Zero banned clichés in levers
    levers_blob = json.dumps(res_jf09["negotiation_levers"] + res_f1_jf05["negotiation_levers"]).lower()
    for banned in ("revolutionary", "paradigm shift", "state-of-the-art", "holistic", "unlocks", "seamless"):
        assert banned not in levers_blob


def test_web_atlas_comp_calculator_rendered_zero_cdn_and_zero_cliches() -> None:
    html_path = REPO_ROOT / "docs" / "index.html"
    assert html_path.is_file()
    html = html_path.read_text(encoding="utf-8")
    lower = html.lower()
    assert 'id="comp"' in html
    assert "Offer &amp; Compensation Benchmark Calculator" in html
    assert 'id="compFamily"' in html
    assert 'id="compSeniority"' in html
    assert 'id="compMarket"' in html
    assert 'id="compOffer"' in html
    assert '"comp_engine":' in html
    assert '<script src="http' not in lower
    assert '<link href="http' not in lower
    for banned in ("revolutionary", "paradigm shift", "state-of-the-art", "holistic", "unlocks", "seamless"):
        assert banned not in lower, f"Banned cliché found in docs/index.html: {banned}"


def test_generate_interview_pack_all_12_families_rubrics_and_zero_cliches() -> None:
    sample_postings = [
        {
            "company_name": "Nebius",
            "title": "Senior LLM Inference Engineer",
            "job_family": "JF05 · Inference, Serving & AI Platform",
            "description_text": "Serve models with vLLM, Kubernetes, Python, and AWS Bedrock at low latency.",
        },
        {
            "company_name": "Nebius",
            "title": "Staff AI Serving Platform Engineer",
            "job_family": "JF05 · Inference, Serving & AI Platform",
            "description_text": "Optimize vLLM, Kubernetes, Python, and CUDA serving clusters.",
        },
        {
            "company_name": "InferOps",
            "title": "AI Platform Engineer",
            "job_family": "JF05 · Inference, Serving & AI Platform",
            "description_text": "Operate Kubernetes, Python, and AWS Bedrock GPU serving pools.",
        },
        {
            "company_name": "ScaleServe",
            "title": "MLOps Inference Engineer",
            "job_family": "JF05 · Inference, Serving & AI Platform",
            "description_text": "Build Python and vLLM serving gateways.",
        },
    ]
    sample_analytics = {
        "cloud_ai_stack_mentions": {"Python": 200, "AWS / Bedrock": 90, "Kubernetes / Docker": 70, "PyTorch": 60}
    }

    banned_terms = ("revolutionary", "paradigm shift", "state-of-the-art", "holistic", "unlocks", "seamless")

    # Verify live corpus extraction on JF05
    jf05 = generate_interview_pack("JF05", "Senior", sample_postings, sample_analytics)
    assert jf05["corpus_context"]["observed_postings_count"] == 4
    top_cos = jf05["corpus_context"]["top_companies"]
    assert len(top_cos) == 3
    assert top_cos[0] == {"company": "Nebius", "open_roles": 2}
    top_stack_names = [s["stack"] for s in jf05["corpus_context"]["top_stacks"]]
    assert len(top_stack_names) == 4
    assert top_stack_names[0] == "Python"
    assert "vLLM / SGLang / TensorRT" in top_stack_names
    assert "Kubernetes / Docker" in top_stack_names

    # Verify all 12 technical families (JF01-JF12) across seniority calibration
    for idx, fid in enumerate(TECHNICAL_FAMILY_IDS):
        sen = "Staff / Principal / Lead" if idx % 2 == 0 else "Senior"
        pack = generate_interview_pack(fid, sen, sample_postings, sample_analytics)
        assert pack["schema"] == "all_market_ai_jobs.interview_pack.v1"
        assert pack["job_family_id"] == fid
        assert pack["seniority"] == sen
        assert len(pack["corpus_context"]["top_stacks"]) == 4

        rounds = pack["rounds"]
        assert len(rounds) == 5
        assert tuple(r["round_type"] for r in rounds) == ROUND_TYPES
        assert len({r["round_type"] for r in rounds}) == 5
        for r_idx, rnd in enumerate(rounds, start=1):
            assert rnd["round_number"] == r_idx
            assert isinstance(rnd["question"], str) and len(rnd["question"]) > 40
            assert isinstance(rnd["time_minutes"], int) and rnd["time_minutes"] >= 30
            assert isinstance(rnd["strong_hire_signals"], list) and len(rnd["strong_hire_signals"]) == 3
            assert all(isinstance(s, str) and len(s) > 15 for s in rnd["strong_hire_signals"])
            assert isinstance(rnd["common_red_flag"], str) and len(rnd["common_red_flag"]) > 15

        blob = json.dumps(pack, ensure_ascii=False).lower()
        for banned in banned_terms:
            assert banned not in blob, f"Banned cliché '{banned}' found in {fid} interview pack"

    md = format_interview_pack_markdown(jf05)
    assert "# Live JD-Backed Interview Pack" in md
    assert "## Round 1: System Design" in md
    assert "## Round 5: Tradeoffs & Business Impact" in md

    try:
        generate_interview_pack("INVALID_FAMILY", "Senior", sample_postings, sample_analytics)
        raise AssertionError("Expected ValueError for invalid family")
    except ValueError:
        pass


def test_web_atlas_interview_simulator_rendered_zero_cdn_and_zero_cliches() -> None:
    html_path = REPO_ROOT / "docs" / "index.html"
    assert html_path.is_file()
    html = html_path.read_text(encoding="utf-8")
    lower = html.lower()
    assert 'id="interview"' in html
    assert "Live JD-Backed Interview Simulator" in html
    assert 'id="interviewFamily"' in html
    assert 'id="interviewSeniority"' in html
    assert 'id="downloadInterviewMd"' in html
    assert "Reveal Strong-Hire Rubric &amp; Red Flag" in html
    assert '"interview_engine":' in html
    assert '<script src="http' not in lower
    assert '<link href="http' not in lower
    for banned in ("revolutionary", "paradigm shift", "state-of-the-art", "holistic", "unlocks", "seamless"):
        assert banned not in lower, f"Banned cliché found in docs/index.html: {banned}"


def test_weekly_digest_files_zero_cdn_print_css_and_atlas_link() -> None:
    md_path = REPO_ROOT / "reports" / "MARKET_PULSE_DIGEST.md"
    digest_html_path = REPO_ROOT / "docs" / "digest.html"
    index_html_path = REPO_ROOT / "docs" / "index.html"

    assert md_path.is_file(), "reports/MARKET_PULSE_DIGEST.md must exist"
    assert digest_html_path.is_file(), "docs/digest.html must exist"
    assert index_html_path.is_file(), "docs/index.html must exist"

    md_text = md_path.read_text(encoding="utf-8")
    digest_html = digest_html_path.read_text(encoding="utf-8")
    index_html = index_html_path.read_text(encoding="utf-8")

    md_lower = md_text.lower()
    digest_lower = digest_html.lower()

    # Zero external CDNs
    assert '<script src="http' not in digest_lower
    assert '<link href="http' not in digest_lower

    # Print-ready 2-page PDF stylesheet & controls
    assert "@media print" in digest_html
    assert "Print / Save as PDF" in digest_html
    assert 'id="themeToggle"' in digest_html
    assert 'href="index.html"' in digest_html

    # Key sections & Open Data feed links
    for heading in (
        "## Headline KPIs",
        "## Top 6 AI Job Families",
        "## Top 8 Cloud, AI & Agent Stacks",
        "## Top 5 Hiring Verticals",
        "## Top 15 Live Disclosed-Salary AI Openings",
    ):
        assert heading in md_text, f"Missing section {heading} in MARKET_PULSE_DIGEST.md"

    for feed_name in (
        "all_market_ai_jobs.csv",
        "all_market_summary.json",
        "ai_jobs_feed.xml",
    ):
        assert feed_name in md_text, f"Missing {feed_name} in MARKET_PULSE_DIGEST.md"
        assert feed_name in digest_html, f"Missing {feed_name} in docs/digest.html"

    # Atlas links to digest.html
    assert 'href="digest.html"' in index_html
    assert "Market Pulse Digest" in index_html

    # Zero banned clichés in both Markdown and HTML digest
    for banned in ("revolutionary", "paradigm shift", "state-of-the-art", "holistic", "unlocks", "seamless"):
        assert banned not in md_lower, f"Banned cliché found in MARKET_PULSE_DIGEST.md: {banned}"
        assert banned not in digest_lower, f"Banned cliché found in docs/digest.html: {banned}"


def test_weekly_digest_delta_active_rendering() -> None:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    from build_weekly_digest import render_digest_html, render_digest_markdown

    analytics = {
        "generated_at_utc": "2027-01-04T14:00:00+00:00",
        "coverage": {
            "sources_audited": 8,
            "sources_ok": 7,
            "raw_items_scanned": 4500,
            "deduplicated_ai_postings": 397,
            "unique_companies_hiring_ai": 266,
            "long_tail_company_share_pct": 80.1,
        },
        "by_job_family": {"JF03 · Applied AI, RAG & Data Science": 150, "JF04 · Agents & Autonomous Coding": 70},
        "cloud_ai_stack_mentions": {"Python": 240, "Anthropic / Claude": 100, "AWS / Bedrock": 98},
        "by_vertical": {"DevTools, Cloud & AI Infra": 60, "Enterprise SaaS & B2B": 45},
        "salary_summary": {
            "usd_postings_with_salary": 35,
            "median_midpoint_usd": 192500,
            "p25_midpoint_usd": 155000,
            "p75_midpoint_usd": 225000,
        },
    }
    trends = {
        "schema": "all_market_ai_jobs.trends.v1",
        "mode": "delta_computed",
        "snapshot_count": 2,
        "latest_date": "2027-01-04",
        "previous_date": "2026-12-26",
        "cron_schedule": "Every Monday at 14:00 UTC (cron: 0 14 * * 1)",
        "deltas": {
            "postings_delta": 40,
            "postings_delta_pct": 11.2,
            "companies_delta": 20,
            "companies_delta_pct": 8.1,
            "median_usd_delta": 7500,
            "fastest_rising_stacks": [
                {"name": "Anthropic / Claude", "previous": 70, "current": 100, "delta": 30, "delta_pct": 42.9}
            ],
            "fastest_rising_families": [],
            "new_top_companies": [],
        },
    }
    openings = [
        {
            "company": "GuardRail Sec",
            "title": "Staff AI Security Engineer",
            "job_family": "JF09 · Security, Safety & Model Risk",
            "region": "United States",
            "work_mode": "Remote",
            "salary_min": 240000,
            "salary_max": 300000,
            "salary_midpoint": 270000,
            "url": "https://example.com/jobs/guardrail",
        }
    ]
    md = render_digest_markdown(analytics, trends, openings)
    html_out = render_digest_html(analytics, trends, openings)

    assert "delta_active" in md
    assert "+40" in md
    assert "+20" in md
    assert "+$7,500" in md
    assert "Anthropic / Claude" in md
    assert "GuardRail Sec" in md

    assert "DELTA ACTIVE" in html_out
    assert "+40" in html_out
    assert "+20" in html_out
    assert "+$7,500" in html_out
    assert "Anthropic / Claude" in html_out
    assert "https://example.com/jobs/guardrail" in html_out


def test_build_stack_cooccurrence_symmetry_diagonal_lift_and_ordering() -> None:
    sample_postings = [
        {
            "title": "Senior Applied AI Engineer",
            "description_text": "Build RAG pipelines with Python, AWS Bedrock, and Kubernetes.",
        },
        {
            "title": "Staff ML Platform Engineer",
            "description_text": "Deploy PyTorch models with Python, AWS Bedrock, and Kubernetes.",
        },
        {
            "title": "Agentic Workflow Engineer",
            "description_text": "Ship Anthropic Claude and LangGraph agents using Python and AWS Bedrock.",
        },
        {
            "title": "Enterprise Data & AI Architect",
            "description_text": "Integrate Python, Databricks, Kafka, and SOC 2 compliance on AWS.",
        },
        {
            "title": "AI Frontend Engineer",
            "description_text": "Build TypeScript and React interfaces for Anthropic Claude workflows.",
        },
    ]

    result = build_stack_cooccurrence(sample_postings, top_n=6)
    assert result["schema"] == "all_market_ai_jobs.cooccurrence.v1"
    assert result["total_postings"] == 5
    assert result["postings_with_any_skill"] == 5
    assert result["top_n"] == 6
    skills = result["skills"]
    counts = result["counts_matrix"]
    probs = result["conditional_prob_matrix"]
    lifts = result["lift_matrix"]

    assert len(skills) == 6
    assert len(counts) == 6 and all(len(row) == 6 for row in counts)
    assert len(probs) == 6 and all(len(row) == 6 for row in probs)
    assert len(lifts) == 6 and all(len(row) == 6 for row in lifts)

    # Diagonal equals individual skill counts and P(A | A) == 100.0
    for i, skill in enumerate(skills):
        assert counts[i][i] == result["skill_counts"][skill]
        assert probs[i][i] == 100.0

    # Matrix symmetry for counts and lift
    for i in range(len(skills)):
        for j in range(len(skills)):
            assert counts[i][j] == counts[j][i]
            assert lifts[i][j] == lifts[j][i]
            if counts[i][j] > 0:
                assert lifts[i][j] > 0.0

    # Python & AWS / Bedrock co-occur in 4 of 5 postings (100% of each)
    i_py = skills.index("Python")
    i_aws = skills.index("AWS / Bedrock")
    assert counts[i_py][i_aws] == 4
    assert probs[i_py][i_aws] == 100.0
    assert probs[i_aws][i_py] == 100.0
    assert lifts[i_py][i_aws] == round((4 * 5) / (4 * 4), 2)

    # top_pairs non-self, properly ordered descending by co_mentions, all fields present
    top_pairs = result["top_pairs"]
    assert 1 <= len(top_pairs) <= 15
    assert top_pairs[0]["co_mentions"] == 4
    assert {top_pairs[0]["skill_a"], top_pairs[0]["skill_b"]} == {"Python", "AWS / Bedrock"}
    for idx, pair in enumerate(top_pairs):
        assert pair["skill_a"] != pair["skill_b"]
        assert pair["co_mentions"] > 0
        assert 0.0 < pair["pct_of_a"] <= 100.0
        assert 0.0 < pair["pct_of_b"] <= 100.0
        assert pair["lift"] > 0.0
        if idx > 0:
            prev = top_pairs[idx - 1]
            assert (prev["co_mentions"], prev["lift"]) >= (pair["co_mentions"], pair["lift"])

    # Empty input safety
    empty = build_stack_cooccurrence([], top_n=12)
    assert empty["schema"] == "all_market_ai_jobs.cooccurrence.v1"
    assert empty["top_n"] == 0
    assert empty["skills"] == []
    assert empty["top_pairs"] == []


def test_stack_cooccurrence_artifact_and_web_atlas_matrix() -> None:
    co_path = REPO_ROOT / "data" / "stack_cooccurrence.json"
    html_path = REPO_ROOT / "docs" / "index.html"
    assert co_path.is_file(), "data/stack_cooccurrence.json must exist"
    assert html_path.is_file(), "docs/index.html must exist"

    co = json.loads(co_path.read_text(encoding="utf-8"))
    assert co["schema"] == "all_market_ai_jobs.cooccurrence.v1"
    assert co["top_n"] == 12
    assert len(co["skills"]) == 12
    assert len(co["counts_matrix"]) == 12
    assert len(co["top_pairs"]) == 15
    assert all(p["lift"] > 0 for p in co["top_pairs"])

    html = html_path.read_text(encoding="utf-8")
    lower = html.lower()
    assert 'id="stacks-matrix"' in html
    assert "Stack Co-Occurrence Matrix &amp; Top Skill Pairings" in html
    assert 'id="matrixTable"' in html
    assert 'id="topPairsTbody"' in html
    assert '"cooccurrence":' in html
    assert '<script src="http' not in lower
    assert '<link href="http' not in lower
    for banned in ("revolutionary", "paradigm shift", "state-of-the-art", "holistic", "unlocks", "seamless"):
        assert banned not in lower, f"Banned cliché found in docs/index.html: {banned}"





