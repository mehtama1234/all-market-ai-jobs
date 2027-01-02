"""Build deterministic Fortune 1000 vs. Open-Market Cross-Census Comparison.

Reads data/all_market_analytics.json and (when present locally) the read-only sibling
/home/antigravity/fortune-1000-ai-jobs/data/fortune1000_analytics.json, refreshing
data/f1000_reference_snapshot.json so GitHub Actions CI and weekly refreshes remain
100% self-contained when the sibling repository is absent.

Emits:
  - data/f1000_reference_snapshot.json (refreshed when sibling F1000 file is present)
  - reports/CROSS_CENSUS_REPORT.md
  - docs/cross-census.html (zero-CDN Signal Desk Ink-and-Paper interactive comparison)
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OPEN_MARKET = REPO_ROOT / "data" / "all_market_analytics.json"
DEFAULT_SIBLING_F1000 = REPO_ROOT.parent / "fortune-1000-ai-jobs" / "data" / "fortune1000_analytics.json"
DEFAULT_F1000_SNAPSHOT = REPO_ROOT / "data" / "f1000_reference_snapshot.json"
DEFAULT_REPORT_OUT = REPO_ROOT / "reports" / "CROSS_CENSUS_REPORT.md"
DEFAULT_HTML_OUT = REPO_ROOT / "docs" / "cross-census.html"

JOB_FAMILY_ORDER: tuple[str, ...] = (
    "JF01 · Frontier Research & Pre-Training",
    "JF02 · Post-Training, RL & Alignment",
    "JF03 · Applied AI, RAG & Data Science",
    "JF04 · Agents & Autonomous Coding",
    "JF05 · Inference, Serving & AI Platform",
    "JF06 · GPU Kernels, Compilers & Training Infra",
    "JF07 · AI Hardware & Custom Silicon",
    "JF08 · Robotics & Physical AI",
    "JF09 · Security, Safety & Model Risk",
    "JF10 · Clinical, Bio & Regulated AI",
    "JF11 · Forward-Deployed & AI Solutions/GTM",
    "JF12 · AI Product, Design & Governance Ops",
)

SENIORITY_ORDER: tuple[str, ...] = (
    "Intern / Entry",
    "Mid / IC",
    "Senior",
    "Staff / Principal / Lead",
    "Exec / VP / Director",
)

WORK_MODE_ORDER: tuple[str, ...] = (
    "Remote",
    "Hybrid",
    "Onsite",
    "Unspecified",
)

# Canonical alignment across Open-Market and F1000 mention dictionaries.
# Tuple format: (display_label, open_market_keys, f1000_keys, note)
CLOUD_AI_STACK_SPECS: tuple[tuple[str, tuple[str, ...], tuple[str, ...], str], ...] = (
    ("AWS / Bedrock", ("AWS / Bedrock",), ("AWS / Bedrock",), ""),
    ("RAG / Vector Search", ("RAG / Vector Search",), ("RAG / Vector Search",), ""),
    ("Azure / Azure OpenAI", ("Azure / Azure OpenAI",), ("Azure / Azure OpenAI",), ""),
    ("PyTorch", ("PyTorch",), ("PyTorch",), ""),
    ("GCP / Vertex AI", ("GCP / Vertex AI",), ("GCP / Vertex AI",), ""),
    ("LangChain / LangGraph / MCP", ("LangChain / LangGraph / MCP",), ("LangChain / LangGraph / MCP",), ""),
    ("Kubernetes / Docker", ("Kubernetes / Docker",), ("Kubernetes / Docker",), ""),
    ("TensorFlow / JAX", ("TensorFlow / JAX",), ("TensorFlow / JAX",), ""),
    ("Databricks", ("Databricks",), ("Databricks",), ""),
    ("Anthropic / Claude", ("Anthropic / Claude",), ("Anthropic / Claude",), ""),
    ("OpenAI / GPT", ("OpenAI / GPT",), ("OpenAI / GPT",), ""),
    ("Hugging Face", ("Hugging Face",), ("Hugging Face",), ""),
    ("Fine-Tuning / LoRA / RLHF", ("Fine-Tuning / LoRA / RLHF",), ("Fine-Tuning / LoRA / RLHF",), ""),
    ("CUDA / Triton Kernels", ("CUDA / Triton Kernels",), ("CUDA / Triton Kernels",), ""),
    ("vLLM / SGLang / TensorRT", ("vLLM / SGLang / TensorRT",), ("vLLM / SGLang / TensorRT",), ""),
    ("Snowflake", ("Snowflake",), ("Snowflake",), ""),
)

LEGACY_ERP_SPECS: tuple[tuple[str, tuple[str, ...], tuple[str, ...], str], ...] = (
    ("Kafka / Spark / Airflow (+ dbt)", ("Kafka / Spark / Airflow / dbt",), ("Kafka / Spark / Airflow",), "Open-Market dictionary also includes dbt."),
    ("SharePoint / M365", ("SharePoint / M365",), ("SharePoint / M365",), ""),
    ("Epic / HL7 / FHIR", ("Epic / HL7 / FHIR",), ("Epic / HL7 / FHIR",), ""),
    ("Salesforce CRM", ("Salesforce / HubSpot CRM",), ("Salesforce",), "Open-Market dictionary also includes HubSpot CRM."),
    ("SAP / S4HANA", ("SAP / S4HANA",), ("SAP / S4HANA",), ""),
    ("ServiceNow", ("ServiceNow",), ("ServiceNow",), ""),
    ("Oracle ERP / DB", ("Oracle ERP / DB",), ("Oracle ERP / DB",), ""),
    ("SCADA / PLC / OT", (), ("SCADA / PLC / OT",), "Tracked in F1000 industrial/energy taxonomy only."),
    ("Mainframe / COBOL", (), ("Mainframe / COBOL",), "Tracked in F1000 legacy banking taxonomy only."),
)

COMPLIANCE_SPECS: tuple[tuple[str, tuple[str, ...], tuple[str, ...], str], ...] = (
    ("GDPR / CCPA / Privacy", ("GDPR / CCPA / Privacy",), ("GDPR / CCPA / Privacy",), ""),
    ("EU AI Act / NIST AI RMF", ("EU AI Act / NIST AI RMF",), ("NIST AI RMF", "EU AI Act"), "F1000 tracks NIST AI RMF and EU AI Act separately; summed count is upper bound."),
    ("FedRAMP / Clearance / CMMC", ("FedRAMP / Clearance / CMMC",), ("FedRAMP / Clearance / CMMC",), ""),
    ("SR 11-7 / Model Risk / PCI-DSS / SOX", ("SR 11-7 / PCI-DSS / SOX",), ("SR 11-7 / Model Risk", "PCI-DSS / SOX"), "F1000 tracks SR 11-7 and PCI-DSS/SOX separately; summed count is upper bound."),
    ("HIPAA / PHI", ("HIPAA / PHI",), ("HIPAA / PHI",), ""),
    ("SOC 2 / ISO 27001 / ISO 42001", ("SOC 2 / ISO 27001 / ISO 42001",), ("SOC 2 / ISO 27001",), "Open-Market dictionary also includes ISO 42001."),
    ("FDA / 21 CFR / GxP", ("FDA / 21 CFR / GxP",), ("FDA / 21 CFR Part 11 / GxP",), ""),
)


def _safe_json_for_html(payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _pct(part: int | float, whole: int | float) -> float:
    if not whole:
        return 0.0
    return round((float(part) / float(whole)) * 100.0, 1)


def _fmt_usd(val: int | float | None) -> str:
    if val is None:
        return "—"
    return f"${int(round(val)):,}"


def _fmt_signed_usd(val: int | float | None) -> str:
    if val is None:
        return "—"
    n = int(round(val))
    sign = "+" if n > 0 else "-" if n < 0 else ""
    return f"{sign}${abs(n):,}"


def _fmt_signed_pp(val: float) -> str:
    sign = "+" if val > 0 else ""
    return f"{sign}{val:.1f} pp"


def _extract_f1000_snapshot(raw: dict[str, Any]) -> dict[str, Any]:
    """Build a compact, self-contained F1000 reference snapshot for CI/weekly refreshes."""
    return {
        "schema": raw.get("schema", "fortune1000.analytics.v1"),
        "generated_at_utc": raw.get("generated_at_utc", ""),
        "source_note": "Snapshot of fortune-1000-ai-jobs/data/fortune1000_analytics.json for self-contained CI builds.",
        "coverage": raw.get("coverage", {}),
        "by_ats_provider": raw.get("by_ats_provider", {}),
        "by_job_family": raw.get("by_job_family", {}),
        "by_seniority": raw.get("by_seniority", {}),
        "by_work_mode": raw.get("by_work_mode", {}),
        "cloud_ai_stack_mentions": raw.get("cloud_ai_stack_mentions", {}),
        "legacy_enterprise_mentions": raw.get("legacy_enterprise_mentions", {}),
        "compliance_mandate_mentions": raw.get("compliance_mandate_mentions", {}),
        "salary_summary": raw.get("salary_summary", {}),
        "top_hiring_companies": list(raw.get("top_hiring_companies", []))[:15],
    }


def load_inputs(
    open_market_path: Path = DEFAULT_OPEN_MARKET,
    f1000_live_path: Path = DEFAULT_SIBLING_F1000,
    f1000_snapshot_path: Path = DEFAULT_F1000_SNAPSHOT,
    refresh_snapshot: bool = True,
) -> tuple[dict[str, Any], dict[str, Any], str]:
    """Load Open-Market analytics and F1000 analytics (with snapshot fallback)."""
    if not open_market_path.is_file():
        raise FileNotFoundError(f"Missing Open-Market analytics: {open_market_path}")
    open_market = json.loads(open_market_path.read_text(encoding="utf-8"))

    if f1000_live_path.is_file():
        f1000_raw = json.loads(f1000_live_path.read_text(encoding="utf-8"))
        snapshot = _extract_f1000_snapshot(f1000_raw)
        if refresh_snapshot:
            f1000_snapshot_path.parent.mkdir(parents=True, exist_ok=True)
            f1000_snapshot_path.write_text(
                json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        return open_market, snapshot, "live_sibling_synced"

    if f1000_snapshot_path.is_file():
        snapshot = json.loads(f1000_snapshot_path.read_text(encoding="utf-8"))
        return open_market, snapshot, "embedded_snapshot_fallback"

    raise FileNotFoundError(
        f"Neither live F1000 analytics ({f1000_live_path}) nor fallback snapshot ({f1000_snapshot_path}) exists."
    )


def _compare_mentions(
    specs: tuple[tuple[str, tuple[str, ...], tuple[str, ...], str], ...],
    om_dict: dict[str, int],
    f1_dict: dict[str, int],
    om_jd_denom: int,
    f1_jd_denom: int,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for label, om_keys, f1_keys, note in specs:
        om_count = sum(int(om_dict.get(k, 0)) for k in om_keys)
        f1_count = sum(int(f1_dict.get(k, 0)) for k in f1_keys)
        om_pct = _pct(om_count, om_jd_denom)
        f1_pct = _pct(f1_count, f1_jd_denom)
        delta_pp = round(om_pct - f1_pct, 1)
        om_tracked = len(om_keys) > 0
        f1_tracked = len(f1_keys) > 0
        rows.append(
            {
                "label": label,
                "om_count": om_count,
                "om_pct": om_pct,
                "f1_count": f1_count,
                "f1_pct": f1_pct,
                "delta_pp": delta_pp,
                "combined_count": om_count + f1_count,
                "om_tracked": om_tracked,
                "f1_tracked": f1_tracked,
                "note": note,
            }
        )
    return rows


def compute_cross_census(
    open_market: dict[str, Any],
    f1000: dict[str, Any],
    f1000_source_mode: str,
) -> dict[str, Any]:
    """Compute all deterministic cross-census comparison metrics."""
    om_cov = open_market.get("coverage", {})
    f1_cov = f1000.get("coverage", {})

    om_postings = int(om_cov.get("deduplicated_ai_postings", 0))
    om_full_jd = int(om_cov.get("postings_with_full_jd", 0))
    om_companies = int(om_cov.get("unique_companies_hiring_ai", 0))
    om_long_tail_pct = float(om_cov.get("long_tail_company_share_pct", 0.0))
    om_top10_pct = float(om_cov.get("top10_company_posting_share_pct", 0.0))

    f1_postings = int(f1_cov.get("total_ai_postings", 0))
    f1_full_jd = int(f1_cov.get("postings_with_full_jd", 0))
    f1_companies_hiring = int(f1_cov.get("companies_with_ai_postings", 0))
    f1_companies_audited = int(f1_cov.get("total_companies_audited", 1000))
    f1_companies_zero = int(f1_cov.get("companies_zero_ai_roles", 0))

    om_sal = open_market.get("salary_summary", {})
    f1_sal = f1000.get("salary_summary", {})

    om_sal_n = int(om_sal.get("usd_postings_with_salary", 0))
    om_med = int(om_sal.get("median_midpoint_usd", 0))
    om_p25 = int(om_sal.get("p25_midpoint_usd", 0))
    om_p75 = int(om_sal.get("p75_midpoint_usd", 0))

    f1_sal_n = int(f1_sal.get("postings_with_salary", 0))
    f1_med = int(f1_sal.get("median_midpoint_usd", 0))
    f1_p25 = int(f1_sal.get("p25_midpoint_usd", 0))
    f1_p75 = int(f1_sal.get("p75_midpoint_usd", 0))

    median_gap_usd = om_med - f1_med
    median_gap_pct = round(((om_med - f1_med) / f1_med) * 100.0, 1) if f1_med else 0.0
    p25_gap_usd = om_p25 - f1_p25
    p75_gap_usd = om_p75 - f1_p75

    # Job Family Side-by-Side (JF01-JF12)
    om_jf = open_market.get("by_job_family", {})
    f1_jf = f1000.get("by_job_family", {})
    om_jf_sal = om_sal.get("by_job_family_median_usd", {})
    f1_jf_sal = f1_sal.get("by_job_family_median_usd", {})

    families: list[dict[str, Any]] = []
    for full_name in JOB_FAMILY_ORDER:
        code = full_name.split("·", 1)[0].strip()
        short_name = full_name.split("·", 1)[1].strip() if "·" in full_name else full_name
        om_c = int(om_jf.get(full_name, 0))
        f1_c = int(f1_jf.get(full_name, 0))
        om_share = _pct(om_c, om_postings)
        f1_share = _pct(f1_c, f1_postings)
        share_delta_pp = round(om_share - f1_share, 1)

        om_s_entry = om_jf_sal.get(full_name)
        f1_s_entry = f1_jf_sal.get(full_name)
        om_s_n = int(om_s_entry["count"]) if isinstance(om_s_entry, dict) else 0
        om_s_med = int(om_s_entry["median_usd"]) if isinstance(om_s_entry, dict) else None
        f1_s_n = int(f1_s_entry["count"]) if isinstance(f1_s_entry, dict) else 0
        f1_s_med = int(f1_s_entry["median_usd"]) if isinstance(f1_s_entry, dict) else None

        pay_gap = (om_s_med - f1_s_med) if (om_s_med is not None and f1_s_med is not None) else None
        pay_gap_pct = (
            round(((om_s_med - f1_s_med) / f1_s_med) * 100.0, 1)
            if (om_s_med is not None and f1_s_med)
            else None
        )

        families.append(
            {
                "code": code,
                "name": short_name,
                "full_name": full_name,
                "om_count": om_c,
                "om_share": om_share,
                "f1_count": f1_c,
                "f1_share": f1_share,
                "share_delta_pp": share_delta_pp,
                "om_sal_n": om_s_n,
                "om_median_usd": om_s_med,
                "f1_sal_n": f1_s_n,
                "f1_median_usd": f1_s_med,
                "pay_gap_usd": pay_gap,
                "pay_gap_pct": pay_gap_pct,
            }
        )

    # Work Mode Split (both all-postings and specified-only denominators)
    om_wm = open_market.get("by_work_mode", {})
    f1_wm = f1000.get("by_work_mode", {})
    om_wm_specified = sum(int(om_wm.get(m, 0)) for m in ("Remote", "Hybrid", "Onsite"))
    f1_wm_specified = sum(int(f1_wm.get(m, 0)) for m in ("Remote", "Hybrid", "Onsite"))

    work_modes: list[dict[str, Any]] = []
    for mode in WORK_MODE_ORDER:
        om_c = int(om_wm.get(mode, 0))
        f1_c = int(f1_wm.get(mode, 0))
        om_all_pct = _pct(om_c, om_postings)
        f1_all_pct = _pct(f1_c, f1_postings)
        if mode == "Unspecified":
            om_spec_pct = None
            f1_spec_pct = None
            spec_delta_pp = None
        else:
            om_spec_pct = _pct(om_c, om_wm_specified)
            f1_spec_pct = _pct(f1_c, f1_wm_specified)
            spec_delta_pp = round(om_spec_pct - f1_spec_pct, 1)
        work_modes.append(
            {
                "mode": mode,
                "om_count": om_c,
                "f1_count": f1_c,
                "om_all_pct": om_all_pct,
                "f1_all_pct": f1_all_pct,
                "all_delta_pp": round(om_all_pct - f1_all_pct, 1),
                "om_spec_pct": om_spec_pct,
                "f1_spec_pct": f1_spec_pct,
                "spec_delta_pp": spec_delta_pp,
            }
        )

    # Seniority Mix Comparison
    om_sen = open_market.get("by_seniority", {})
    f1_sen = f1000.get("by_seniority", {})
    seniority: list[dict[str, Any]] = []
    for tier in SENIORITY_ORDER:
        om_c = int(om_sen.get(tier, 0))
        f1_c = int(f1_sen.get(tier, 0))
        om_p = _pct(om_c, om_postings)
        f1_p = _pct(f1_c, f1_postings)
        seniority.append(
            {
                "tier": tier,
                "om_count": om_c,
                "om_pct": om_p,
                "f1_count": f1_c,
                "f1_pct": f1_p,
                "delta_pp": round(om_p - f1_p, 1),
            }
        )

    # Cloud/AI Stack, Legacy ERP, and Compliance Divergence (% of full-JD postings)
    cloud_stack = _compare_mentions(
        CLOUD_AI_STACK_SPECS,
        open_market.get("cloud_ai_stack_mentions", {}),
        f1000.get("cloud_ai_stack_mentions", {}),
        om_full_jd,
        f1_full_jd,
    )
    legacy_erp = _compare_mentions(
        LEGACY_ERP_SPECS,
        open_market.get("legacy_enterprise_mentions", {}),
        f1000.get("legacy_enterprise_mentions", {}),
        om_full_jd,
        f1_full_jd,
    )
    compliance = _compare_mentions(
        COMPLIANCE_SPECS,
        open_market.get("compliance_mandate_mentions", {}),
        f1000.get("compliance_mandate_mentions", {}),
        om_full_jd,
        f1_full_jd,
    )

    f1_top10_sum = sum(int(c.get("ai_postings", 0)) for c in list(f1000.get("top_hiring_companies", []))[:10])
    f1_top10_pct = _pct(f1_top10_sum, f1_postings)

    return {
        "schema": "all_market_ai_jobs.cross_census.v1",
        "open_market_generated_at_utc": str(open_market.get("generated_at_utc", "")),
        "f1000_generated_at_utc": str(f1000.get("generated_at_utc", "")),
        "f1000_source_mode": f1000_source_mode,
        "headline": {
            "om_postings": om_postings,
            "om_full_jd": om_full_jd,
            "om_full_jd_pct": _pct(om_full_jd, om_postings),
            "om_companies": om_companies,
            "om_long_tail_pct": om_long_tail_pct,
            "om_top10_pct": om_top10_pct,
            "om_sal_n": om_sal_n,
            "om_sal_disclosure_pct": _pct(om_sal_n, om_postings),
            "om_median_usd": om_med,
            "om_p25_usd": om_p25,
            "om_p75_usd": om_p75,
            "f1_postings": f1_postings,
            "f1_full_jd": f1_full_jd,
            "f1_full_jd_pct": _pct(f1_full_jd, f1_postings),
            "f1_companies_hiring": f1_companies_hiring,
            "f1_companies_audited": f1_companies_audited,
            "f1_companies_zero": f1_companies_zero,
            "f1_hiring_rate_pct": _pct(f1_companies_hiring, f1_companies_audited),
            "f1_top10_pct": f1_top10_pct,
            "f1_sal_n": f1_sal_n,
            "f1_sal_disclosure_pct": _pct(f1_sal_n, f1_postings),
            "f1_median_usd": f1_med,
            "f1_p25_usd": f1_p25,
            "f1_p75_usd": f1_p75,
            "median_gap_usd": median_gap_usd,
            "median_gap_pct": median_gap_pct,
            "p25_gap_usd": p25_gap_usd,
            "p75_gap_usd": p75_gap_usd,
            "om_wm_specified": om_wm_specified,
            "f1_wm_specified": f1_wm_specified,
        },
        "families": families,
        "work_modes": work_modes,
        "seniority": seniority,
        "cloud_stack": cloud_stack,
        "legacy_erp": legacy_erp,
        "compliance": compliance,
        "f1_ats_providers": f1000.get("by_ats_provider", {}),
    }


def render_markdown_report(data: dict[str, Any]) -> str:
    """Render deterministic Markdown empirical comparison report."""
    h = data["headline"]
    lines: list[str] = [
        "# Signal Desk · Fortune 1000 vs. Open-Market AI Jobs Cross-Census Report",
        "",
        f"- **Open-Market Snapshot (UTC):** `{data['open_market_generated_at_utc']}`",
        f"- **Fortune 1000 Snapshot (UTC):** `{data['f1000_generated_at_utc']}` (`{data['f1000_source_mode']}`)",
        "- **Interactive Companion Page:** [`docs/cross-census.html`](../docs/cross-census.html)",
        "",
        "## 1. Headline KPIs & Compensation Gap",
        "",
        f"Across **{h['om_postings']:,} Open-Market AI postings** ({h['om_companies']:,} unique employers) and "
        f"**{h['f1_postings']:,} Fortune 1000 AI postings** ({h['f1_companies_hiring']:,} of {h['f1_companies_audited']:,} audited enterprises hiring), "
        f"the Open-Market corpus commands a **{_fmt_signed_usd(h['median_gap_usd'])} ({h['median_gap_pct']:+.1f}%) median base salary premium** "
        f"over Fortune 1000 enterprises (**{_fmt_usd(h['om_median_usd'])}** vs. **{_fmt_usd(h['f1_median_usd'])}**).",
        "",
        "| Metric | Open-Market Census | Fortune 1000 Census | Delta (Open-Market vs. F1000) |",
        "| --- | ---: | ---: | ---: |",
        f"| Deduplicated AI Postings | {h['om_postings']:,} | {h['f1_postings']:,} | {h['om_postings'] - h['f1_postings']:+,} |",
        f"| Postings with Full JD Text | {h['om_full_jd']:,} ({h['om_full_jd_pct']:.1f}%) | {h['f1_full_jd']:,} ({h['f1_full_jd_pct']:.1f}%) | {_fmt_signed_pp(round(h['om_full_jd_pct'] - h['f1_full_jd_pct'], 1))} |",
        f"| Unique Companies Hiring AI | {h['om_companies']:,} | {h['f1_companies_hiring']:,} / {h['f1_companies_audited']:,} ({h['f1_hiring_rate_pct']:.1f}%) | {h['om_companies'] - h['f1_companies_hiring']:+,} |",
        f"| Top-10 Company Posting Share | {h['om_top10_pct']:.1f}% | {h['f1_top10_pct']:.1f}% | {_fmt_signed_pp(round(h['om_top10_pct'] - h['f1_top10_pct'], 1))} |",
        f"| Disclosed USD Salaries (n) | {h['om_sal_n']:,} ({h['om_sal_disclosure_pct']:.1f}%) | {h['f1_sal_n']:,} ({h['f1_sal_disclosure_pct']:.1f}%) | {h['om_sal_n'] - h['f1_sal_n']:+,} |",
        f"| P25 Disclosed Base Salary (USD) | {_fmt_usd(h['om_p25_usd'])} | {_fmt_usd(h['f1_p25_usd'])} | {_fmt_signed_usd(h['p25_gap_usd'])} |",
        f"| **Median Disclosed Base Salary (USD)** | **{_fmt_usd(h['om_median_usd'])}** | **{_fmt_usd(h['f1_median_usd'])}** | **{_fmt_signed_usd(h['median_gap_usd'])} ({h['median_gap_pct']:+.1f}%)** |",
        f"| P75 Disclosed Base Salary (USD) | {_fmt_usd(h['om_p75_usd'])} | {_fmt_usd(h['f1_p75_usd'])} | {_fmt_signed_usd(h['p75_gap_usd'])} |",
        "",
        "## 2. Job Family Share & Median Base Salary Side-by-Side (JF01–JF12)",
        "",
        "| Code | Job Family | Open-Market n (%) | F1000 n (%) | Share Delta | Open-Market Median (n) | F1000 Median (n) | Pay Gap |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]

    for f in data["families"]:
        om_med_str = f"{_fmt_usd(f['om_median_usd'])} (n={f['om_sal_n']})" if f["om_median_usd"] is not None else "—"
        f1_med_str = f"{_fmt_usd(f['f1_median_usd'])} (n={f['f1_sal_n']})" if f["f1_median_usd"] is not None else "—"
        gap_str = (
            f"{_fmt_signed_usd(f['pay_gap_usd'])} ({f['pay_gap_pct']:+.1f}%)"
            if f["pay_gap_usd"] is not None and f["pay_gap_pct"] is not None
            else "—"
        )
        lines.append(
            f"| `{f['code']}` | {f['name']} | {f['om_count']:,} ({f['om_share']:.1f}%) | "
            f"{f['f1_count']:,} ({f['f1_share']:.1f}%) | {_fmt_signed_pp(f['share_delta_pp'])} | "
            f"{om_med_str} | {f1_med_str} | {gap_str} |"
        )

    lines.extend(
        [
            "",
            "## 3. Work Mode Split & Seniority Structure",
            "",
            f"Work-mode disclosure differs sharply across corpora: **{h['om_wm_specified']:,} of {h['om_postings']:,}** Open-Market postings "
            f"({_pct(h['om_wm_specified'], h['om_postings']):.1f}%) state an explicit work mode, versus only **{h['f1_wm_specified']:,} of {h['f1_postings']:,}** "
            f"Fortune 1000 postings ({_pct(h['f1_wm_specified'], h['f1_postings']):.1f}%). Both denominators are reported below.",
            "",
            "| Work Mode | Open-Market n (All %) | F1000 n (All %) | Open-Market Specified % | F1000 Specified % | Specified Delta |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )

    for wm in data["work_modes"]:
        om_spec = f"{wm['om_spec_pct']:.1f}%" if wm["om_spec_pct"] is not None else "—"
        f1_spec = f"{wm['f1_spec_pct']:.1f}%" if wm["f1_spec_pct"] is not None else "—"
        spec_d = _fmt_signed_pp(wm["spec_delta_pp"]) if wm["spec_delta_pp"] is not None else "—"
        lines.append(
            f"| {wm['mode']} | {wm['om_count']:,} ({wm['om_all_pct']:.1f}%) | "
            f"{wm['f1_count']:,} ({wm['f1_all_pct']:.1f}%) | {om_spec} | {f1_spec} | {spec_d} |"
        )

    lines.extend(
        [
            "",
            "### Seniority Mix Paradox",
            "",
            "| Seniority Tier | Open-Market n (%) | F1000 n (%) | Delta (Open-Market vs. F1000) |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for s in data["seniority"]:
        lines.append(
            f"| {s['tier']} | {s['om_count']:,} ({s['om_pct']:.1f}%) | "
            f"{s['f1_count']:,} ({s['f1_pct']:.1f}%) | {_fmt_signed_pp(s['delta_pp'])} |"
        )

    lines.extend(
        [
            "",
            "## 4. Cloud / AI Stack Divergence (% of Full-JD Postings)",
            "",
            f"Normalized to full-JD denominators (**{h['om_full_jd']:,}** Open-Market vs. **{h['f1_full_jd']:,}** Fortune 1000).",
            "",
            "| Stack / Capability | Open-Market n (% JD) | F1000 n (% JD) | Delta (OM vs. F1000) |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for row in sorted(data["cloud_stack"], key=lambda r: r["delta_pp"], reverse=True):
        lines.append(
            f"| {row['label']} | {row['om_count']:,} ({row['om_pct']:.1f}%) | "
            f"{row['f1_count']:,} ({row['f1_pct']:.1f}%) | {_fmt_signed_pp(row['delta_pp'])} |"
        )

    lines.extend(
        [
            "",
            "## 5. Legacy Enterprise ERP & Data Systems Divergence (% of Full-JD Postings)",
            "",
            "| Enterprise System | Open-Market n (% JD) | F1000 n (% JD) | Delta (OM vs. F1000) | Notes |",
            "| --- | ---: | ---: | ---: | --- |",
        ]
    )
    for row in sorted(data["legacy_erp"], key=lambda r: r["f1_pct"], reverse=True):
        om_cell = f"{row['om_count']:,} ({row['om_pct']:.1f}%)" if row["om_tracked"] else "Not tracked"
        f1_cell = f"{row['f1_count']:,} ({row['f1_pct']:.1f}%)" if row["f1_tracked"] else "Not tracked"
        delta_cell = _fmt_signed_pp(row["delta_pp"]) if (row["om_tracked"] and row["f1_tracked"]) else "—"
        lines.append(f"| {row['label']} | {om_cell} | {f1_cell} | {delta_cell} | {row['note']} |")

    lines.extend(
        [
            "",
            "## 6. Compliance & Regulatory Mandate Divergence (% of Full-JD Postings)",
            "",
            "| Compliance Mandate | Open-Market n (% JD) | F1000 n (% JD) | Delta (OM vs. F1000) | Notes |",
            "| --- | ---: | ---: | ---: | --- |",
        ]
    )
    for row in sorted(data["compliance"], key=lambda r: r["f1_pct"], reverse=True):
        lines.append(
            f"| {row['label']} | {row['om_count']:,} ({row['om_pct']:.1f}%) | "
            f"{row['f1_count']:,} ({row['f1_pct']:.1f}%) | {_fmt_signed_pp(row['delta_pp'])} | {row['note']} |"
        )

    lines.extend(
        [
            "",
            "## What This Does Not Show",
            "",
            "- **Base Salary Only (Excludes Equity, RSUs & Bonus):** Disclosed figures represent annual base salary midpoints in USD. Frontier AI labs and public Fortune 1000 tech firms frequently add substantial equity grants, annual cash bonuses, or sign-on packages not captured in posted base bands.",
            "- **Partial Salary Disclosure:** Only 26.7% of Open-Market postings (364/1,362) and 25.5% of Fortune 1000 postings (307/1,203) publish USD salary ranges; pay-transparency states (CA, NY, WA, CO) are over-represented in disclosed bands.",
            "- **Small-n Job Family Medians:** Families with fewer than 10 disclosed salary observations (e.g., F1000 JF02 n=4, JF08 n=4, JF09 n=6; Open-Market JF06 n=9) exhibit high sampling variance and should not be treated as population parameters.",
            "- **Work-Mode Omission Asymmetry:** 92.4% of Fortune 1000 postings omit an explicit work-mode tag in structured ATS/feed metadata versus 44.3% in Open-Market; specified-only shares reflect disclosed subsets rather than all roles.",
            "- **Non-Disjoint Employer Overlap:** A subset of Fortune 1000 employers (e.g., NVIDIA, Deloitte) also appear in public job boards ingested by the Open-Market census; the two corpora represent distinct sampling frames rather than mutually exclusive company sets.",
            "- **Keyword Mention vs. Primary Production Requirement:** Stack, ERP, and compliance percentages measure lexical mentions in full-JD text and do not distinguish mandatory hands-on ownership from preferred familiarity.",
            "",
        ]
    )
    return "\n".join(lines)


def _render_pay_gap_svg(families: list[dict[str, Any]]) -> str:
    """Render a zero-CDN inline SVG side-by-side median base salary chart (rust vs ink)."""
    comparable = [f for f in families if f["om_median_usd"] is not None or f["f1_median_usd"] is not None]
    max_val = max(
        max((f["om_median_usd"] or 0) for f in comparable),
        max((f["f1_median_usd"] or 0) for f in comparable),
        250000,
    )
    # Round axis top to nearest 50k
    axis_max = ((max_val + 49999) // 50000) * 50000
    left_pad = 72
    right_pad = 86
    top_pad = 28
    row_h = 34
    bar_h = 10
    width = 760
    plot_w = width - left_pad - right_pad
    height = top_pad + len(comparable) * row_h + 26

    parts: list[str] = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="Median USD base salary comparison across AI job families: Open-Market vs Fortune 1000">',
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#faf6ee" rx="6"/>',
    ]

    # Grid lines every $50k
    for tick in range(0, axis_max + 1, 50000):
        x = left_pad + (tick / axis_max) * plot_w
        parts.append(
            f'<line x1="{x:.1f}" y1="{top_pad - 6}" x2="{x:.1f}" y2="{height - 20}" '
            f'stroke="#d8cebe" stroke-width="1" stroke-dasharray="2,3"/>'
        )
        parts.append(
            f'<text x="{x:.1f}" y="16" text-anchor="middle" fill="#574e46" '
            f'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="10.5">'
            f'${tick // 1000}k</text>'
        )

    for idx, fam in enumerate(comparable):
        y = top_pad + idx * row_h
        code = html.escape(fam["code"])
        parts.append(
            f'<text x="{left_pad - 10}" y="{y + 17}" text-anchor="end" fill="#1f1b18" '
            f'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="11.5" font-weight="700">{code}</text>'
        )
        # Subtle row separator
        if idx > 0:
            parts.append(
                f'<line x1="{left_pad}" y1="{y - 3}" x2="{width - right_pad}" y2="{y - 3}" '
                f'stroke="#ede4d5" stroke-width="1"/>'
            )

        om_v = fam["om_median_usd"]
        f1_v = fam["f1_median_usd"]
        if om_v is not None:
            w_om = max(2.0, (om_v / axis_max) * plot_w)
            parts.append(
                f'<rect x="{left_pad}" y="{y + 2}" width="{w_om:.1f}" height="{bar_h}" rx="2" fill="#9a4a22"/>'
            )
            parts.append(
                f'<text x="{left_pad + w_om + 6:.1f}" y="{y + 11}" fill="#9a4a22" '
                f'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="10" font-weight="700">'
                f'${om_v // 1000}k</text>'
            )
        if f1_v is not None:
            w_f1 = max(2.0, (f1_v / axis_max) * plot_w)
            parts.append(
                f'<rect x="{left_pad}" y="{y + 14}" width="{w_f1:.1f}" height="{bar_h}" rx="2" fill="#1f1b18"/>'
            )
            parts.append(
                f'<text x="{left_pad + w_f1 + 6:.1f}" y="{y + 23}" fill="#574e46" '
                f'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="10">'
                f'${f1_v // 1000}k</text>'
            )
        else:
            parts.append(
                f'<text x="{left_pad + 4}" y="{y + 23}" fill="#786d63" '
                f'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="9.5">F1000 n/a</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


def render_html_page(data: dict[str, Any]) -> str:
    """Render zero-CDN Signal Desk Ink-and-Paper interactive comparison page."""
    h = data["headline"]
    embedded = _safe_json_for_html(data)
    pay_svg = _render_pay_gap_svg(data["families"])
    om_ts = data["open_market_generated_at_utc"][:19].replace("T", " ") + " UTC" if data["open_market_generated_at_utc"] else "N/A"
    f1_ts = data["f1000_generated_at_utc"][:19].replace("T", " ") + " UTC" if data["f1000_generated_at_utc"] else "N/A"

    # Pre-render static fallback rows for Work Mode & Seniority so page is readable even without JS
    seniority_bars_html: list[str] = []
    for s in data["seniority"]:
        om_w = min(100.0, s["om_pct"] * 2.1)
        f1_w = min(100.0, s["f1_pct"] * 2.1)
        delta_cls = "delta-om" if s["delta_pp"] > 0 else "delta-f1" if s["delta_pp"] < 0 else "delta-flat"
        seniority_bars_html.append(
            f"""<div class="dual-row">
  <div class="dual-head">
    <span class="dual-label">{html.escape(s["tier"])}</span>
    <span class="dual-meta">
      <span class="tag-om">OM {s["om_pct"]:.1f}% ({s["om_count"]:,})</span>
      <span class="tag-f1">F1000 {s["f1_pct"]:.1f}% ({s["f1_count"]:,})</span>
      <span class="delta-chip {delta_cls}">{html.escape(_fmt_signed_pp(s["delta_pp"]))}</span>
    </span>
  </div>
  <div class="dual-tracks">
    <div class="track-line"><div class="bar-om" style="width:{om_w:.1f}%"></div></div>
    <div class="track-line"><div class="bar-f1" style="width:{f1_w:.1f}%"></div></div>
  </div>
</div>"""
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Signal Desk &middot; Fortune 1000 vs. Open-Market Cross-Census Comparison</title>
<meta name="description" content="Empirical side-by-side comparison of Fortune 1000 ({h['f1_postings']:,} postings, median {_fmt_usd(h['f1_median_usd'])}) vs. Open-Market ({h['om_postings']:,} postings, median {_fmt_usd(h['om_median_usd'])}) AI jobs across JF01-JF12, work modes, cloud/AI stacks, ERP, and compliance mandates.">
<style>
:root {{
  --paper: #f3ede2;
  --card: #faf6ee;
  --card-alt: #ede4d5;
  --ink: #1f1b18;
  --ink-muted: #574e46;
  --ink-faint: #786d63;
  --rule: #d8cebe;
  --rule-strong: #b9ab96;
  --rust: #9a4a22;
  --rust-dark: #783717;
  --rust-soft: #f2e1d5;
  --rust-border: #d4a48a;
  --shadow: 0 1px 2px rgba(31, 27, 24, 0.06), 0 8px 22px rgba(31, 27, 24, 0.05);
  --radius: 8px;
  --font-serif: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "Times New Roman", serif;
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace;
}}

*, *::before, *::after {{ box-sizing: border-box; }}
html {{ scroll-behavior: smooth; }}

body {{
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 14.5px;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}}

a {{ color: var(--rust); text-decoration: none; }}
a:hover {{ color: var(--rust-dark); text-decoration: underline; }}

code {{
  font-family: var(--font-mono);
  font-size: 0.88em;
  background: var(--card-alt);
  padding: 1px 5px;
  border-radius: 4px;
}}

.wrap {{
  max-width: 1180px;
  margin: 0 auto;
  padding: 0 20px;
}}

/* Topbar */
.topbar {{
  position: sticky;
  top: 0;
  z-index: 40;
  background: rgba(243, 237, 226, 0.96);
  backdrop-filter: blur(6px);
  border-bottom: 1px solid var(--rule);
}}

.topbar-inner {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 11px 0;
  flex-wrap: wrap;
}}

.brand {{
  display: flex;
  align-items: baseline;
  gap: 9px;
}}

.brand-mark {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: var(--ink);
  color: var(--card);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
}}

.brand-name {{
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 700;
  color: var(--ink);
  letter-spacing: -0.01em;
}}

.brand-sub {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--rust);
  font-weight: 700;
}}

.top-nav {{
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}}

.nav-link {{
  display: inline-flex;
  align-items: center;
  padding: 5px 10px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink);
  font-size: 12px;
  font-weight: 600;
  font-family: var(--font-sans);
  transition: border-color 0.14s ease, color 0.14s ease, background 0.14s ease;
}}

.nav-link:hover {{
  border-color: var(--rust);
  color: var(--rust);
  text-decoration: none;
}}

.nav-link.active {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

/* Masthead */
.masthead {{
  padding: 28px 0 18px;
  border-bottom: 1px solid var(--rule);
}}

.eyebrow {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.09em;
  color: var(--rust);
  font-weight: 700;
  margin-bottom: 8px;
}}

.masthead h1 {{
  margin: 0 0 10px;
  font-family: var(--font-serif);
  font-size: clamp(26px, 3.4vw, 38px);
  line-height: 1.16;
  letter-spacing: -0.015em;
  color: var(--ink);
}}

.lede {{
  margin: 0;
  max-width: 860px;
  color: var(--ink-muted);
  font-size: 15px;
}}

.legend-strip {{
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
  margin-top: 14px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}}

.legend-item {{
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 4px 10px;
  border-radius: 6px;
  background: var(--card);
  border: 1px solid var(--rule);
}}

.swatch {{
  width: 11px;
  height: 11px;
  border-radius: 2px;
  display: inline-block;
}}

.swatch-om {{ background: var(--rust); }}
.swatch-f1 {{ background: var(--ink); }}

/* KPI Grid */
.kpi-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(215px, 1fr));
  gap: 12px;
  margin: 20px 0 18px;
}}

.kpi-card {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 14px 16px;
  box-shadow: var(--shadow);
}}

.kpi-card.accent {{
  border-color: var(--rust-border);
  background: linear-gradient(180deg, var(--rust-soft) 0%, var(--card) 58%);
}}

.kpi-label {{
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--ink-faint);
  font-weight: 700;
}}

.kpi-val {{
  font-family: var(--font-serif);
  font-size: 27px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.15;
  margin: 5px 0 4px;
}}

.kpi-card.accent .kpi-val {{
  color: var(--rust-dark);
}}

.kpi-sub {{
  font-size: 12px;
  color: var(--ink-muted);
}}

/* Section Navigation Tabs */
.section-tabs {{
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin: 18px 0;
  padding: 10px 12px;
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
}}

.pill-btn {{
  padding: 6px 12px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  cursor: pointer;
}}

.pill-btn:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

.pill-btn.active {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

/* Panels */
.panel {{
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 20px;
  margin-bottom: 18px;
  box-shadow: var(--shadow);
}}

.panel.hidden {{ display: none; }}

.panel-head {{
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
  flex-wrap: wrap;
  margin-bottom: 14px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--rule);
}}

.panel-head h2 {{
  margin: 0 0 4px;
  font-family: var(--font-serif);
  font-size: 21px;
  color: var(--ink);
}}

.panel-desc {{
  margin: 0;
  font-size: 13px;
  color: var(--ink-muted);
  max-width: 760px;
}}

.controls-row {{
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}}

.ctrl-input, .ctrl-select {{
  padding: 6px 10px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 12px;
}}

.ctrl-input:focus, .ctrl-select:focus {{
  outline: 2px solid var(--rust);
  outline-offset: 1px;
}}

/* Tables */
.table-wrap {{
  overflow-x: auto;
  border: 1px solid var(--rule);
  border-radius: 7px;
  background: var(--card);
}}

table.data-table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}}

table.data-table thead th {{
  background: var(--card-alt);
  color: var(--ink-muted);
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  text-align: left;
  padding: 10px 11px;
  border-bottom: 1px solid var(--rule-strong);
  white-space: nowrap;
}}

table.data-table thead th.num,
table.data-table tbody td.num {{
  text-align: right;
  font-variant-numeric: tabular-nums;
  font-family: var(--font-mono);
  white-space: nowrap;
}}

table.data-table tbody td {{
  padding: 9px 11px;
  border-bottom: 1px solid var(--rule);
  vertical-align: middle;
}}

table.data-table tbody tr:last-child td {{ border-bottom: none; }}
table.data-table tbody tr:hover {{ background: var(--paper); }}

/* Dual Comparison Bars */
.two-col {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 16px;
}}

.sub-card {{
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 7px;
  padding: 14px 16px;
}}

.sub-card h3 {{
  margin: 0 0 8px;
  font-family: var(--font-serif);
  font-size: 16.5px;
  color: var(--ink);
}}

.dual-list {{
  display: flex;
  flex-direction: column;
  gap: 10px;
}}

.dual-row {{
  padding: 8px 10px;
  border-radius: 6px;
  background: var(--card);
  border: 1px solid var(--rule);
}}

.dual-head {{
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}}

.dual-label {{
  font-weight: 600;
  font-size: 13px;
  color: var(--ink);
}}

.dual-note {{
  font-size: 11.5px;
  color: var(--ink-faint);
  margin-top: 4px;
}}

.dual-meta {{
  display: inline-flex;
  gap: 6px;
  flex-wrap: wrap;
  align-items: center;
  font-family: var(--font-mono);
  font-size: 11px;
}}

.tag-om {{
  color: var(--rust-dark);
  font-weight: 700;
}}

.tag-f1 {{
  color: var(--ink-muted);
  font-weight: 600;
}}

.delta-chip {{
  display: inline-block;
  padding: 1px 6px;
  border-radius: 4px;
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 700;
}}

.delta-om {{
  background: var(--rust-soft);
  color: var(--rust-dark);
  border: 1px solid var(--rust-border);
}}

.delta-f1 {{
  background: var(--card-alt);
  color: var(--ink);
  border: 1px solid var(--rule-strong);
}}

.delta-flat {{
  background: var(--paper);
  color: var(--ink-faint);
  border: 1px solid var(--rule);
}}

.dual-tracks {{
  display: flex;
  flex-direction: column;
  gap: 4px;
}}

.track-line {{
  width: 100%;
  height: 7px;
  background: var(--card-alt);
  border-radius: 3px;
  overflow: hidden;
}}

.bar-om {{
  height: 100%;
  background: var(--rust);
  border-radius: 3px;
}}

.bar-f1 {{
  height: 100%;
  background: var(--ink);
  border-radius: 3px;
}}

.inline-bars {{
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 110px;
}}

.svg-wrap {{
  border: 1px solid var(--rule);
  border-radius: 7px;
  background: var(--card);
  padding: 10px;
  margin-bottom: 14px;
  overflow-x: auto;
}}

/* Boundary Box */
.boundary-panel {{
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-left: 4px solid var(--rust);
  border-radius: var(--radius);
  padding: 18px 20px;
  margin: 22px 0;
}}

.boundary-panel h2 {{
  margin: 0 0 8px;
  font-family: var(--font-serif);
  font-size: 19px;
  color: var(--ink);
}}

.boundary-list {{
  margin: 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  color: var(--ink-muted);
}}

.boundary-list strong {{ color: var(--ink); }}

/* Footer */
.page-footer {{
  margin: 24px 0 36px;
  padding-top: 16px;
  border-top: 1px solid var(--rule);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-faint);
}}

.footer-links {{
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}}

.footer-pill {{
  padding: 4px 10px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink);
  font-weight: 600;
}}

.footer-pill:hover {{
  border-color: var(--rust);
  color: var(--rust);
  text-decoration: none;
}}
</style>
</head>
<body>

<header class="topbar">
  <div class="wrap topbar-inner">
    <div class="brand">
      <span class="brand-mark">SD</span>
      <span class="brand-name">Signal Desk</span>
      <span class="brand-sub">F1000 vs. Open-Market</span>
    </div>
    <nav class="top-nav" aria-label="Primary Navigation">
      <a class="nav-link" href="index.html">3-Way Web Atlas</a>
      <a class="nav-link" href="digest.html">Market Pulse Digest</a>
      <a class="nav-link" href="interviews.html">12-Track Interviews</a>
      <a class="nav-link" href="comp-benchmark.html">Comp Benchmark</a>
      <a class="nav-link" href="skills.html">Skills Matrix</a>
      <a class="nav-link" href="matcher.html">Profile Matcher</a>
      <a class="nav-link" href="trends.html">Market Trends</a>
      <a class="nav-link" href="open-data.html">Open Data</a>
      <a class="nav-link active" href="cross-census.html" aria-current="page">Cross-Census</a>
    </nav>
  </div>
</header>

<main class="wrap">
  <section class="masthead">
    <div class="eyebrow">Cross-Census Empirical Comparison &middot; Open-Market {html.escape(om_ts)} vs. F1000 {html.escape(f1_ts)} &middot; Zero External CDNs</div>
    <h1>Fortune 1000 vs. Open-Market AI Jobs Census</h1>
    <p class="lede">
      Deterministic side-by-side comparison of <strong>{h["f1_postings"]:,} Fortune 1000 AI postings</strong>
      ({h["f1_full_jd"]:,} full JDs, {h["f1_sal_n"]:,} disclosed salaries, median {_fmt_usd(h["f1_median_usd"])})
      against <strong>{h["om_postings"]:,} Open-Market AI postings</strong>
      ({h["om_full_jd"]:,} full JDs, {h["om_sal_n"]:,} USD salaries, median {_fmt_usd(h["om_median_usd"])})
      across compensation, JF01&ndash;JF12 career tracks, work modes, cloud/AI stacks, enterprise ERP, and regulatory mandates.
    </p>
    <div class="legend-strip">
      <span class="legend-item"><span class="swatch swatch-om"></span> Open-Market Census (n={h["om_postings"]:,}, {h["om_companies"]:,} employers)</span>
      <span class="legend-item"><span class="swatch swatch-f1"></span> Fortune 1000 Census (n={h["f1_postings"]:,}, {h["f1_companies_hiring"]:,}/{h["f1_companies_audited"]:,} hiring)</span>
    </div>
  </section>

  <section class="kpi-grid" aria-label="Headline Cross-Census KPIs">
    <article class="kpi-card accent">
      <div class="kpi-label">Open-Market Median Pay Premium</div>
      <div class="kpi-val">{_fmt_signed_usd(h["median_gap_usd"])}</div>
      <div class="kpi-sub">{h["median_gap_pct"]:+.1f}% over F1000 ({_fmt_usd(h["om_median_usd"])} vs. {_fmt_usd(h["f1_median_usd"])})</div>
    </article>
    <article class="kpi-card">
      <div class="kpi-label">Disclosed Salary Quartiles (P25&ndash;P75)</div>
      <div class="kpi-val">{_fmt_usd(h["om_p25_usd"])}&ndash;{_fmt_usd(h["om_p75_usd"])}</div>
      <div class="kpi-sub">F1000: {_fmt_usd(h["f1_p25_usd"])}&ndash;{_fmt_usd(h["f1_p75_usd"])} (n={h["om_sal_n"]} vs. {h["f1_sal_n"]})</div>
    </article>
    <article class="kpi-card">
      <div class="kpi-label">Deduplicated AI Postings</div>
      <div class="kpi-val">{h["om_postings"]:,} vs. {h["f1_postings"]:,}</div>
      <div class="kpi-sub">Full JD text: {h["om_full_jd"]:,} ({h["om_full_jd_pct"]:.1f}%) vs. {h["f1_full_jd"]:,} ({h["f1_full_jd_pct"]:.1f}%)</div>
    </article>
    <article class="kpi-card">
      <div class="kpi-label">Employer Concentration (Top 10)</div>
      <div class="kpi-val">{h["om_top10_pct"]:.1f}% vs. {h["f1_top10_pct"]:.1f}%</div>
      <div class="kpi-sub">Open-Market long tail: {h["om_long_tail_pct"]:.1f}% single-role firms; F1000: {h["f1_companies_zero"]} at zero roles</div>
    </article>
  </section>

  <nav class="section-tabs" aria-label="Comparison Sections">
    <button type="button" class="pill-btn active" data-section="all">All Sections</button>
    <button type="button" class="pill-btn" data-section="families">Pay &amp; Job Families (JF01&ndash;JF12)</button>
    <button type="button" class="pill-btn" data-section="workmode">Work Mode &amp; Seniority</button>
    <button type="button" class="pill-btn" data-section="stacks">Stack, ERP &amp; Compliance</button>
  </nav>

  <section class="panel" id="sec-families" data-sec="families">
    <div class="panel-head">
      <div>
        <h2>Job Family Share &amp; Median Base Salary (JF01&ndash;JF12)</h2>
        <p class="panel-desc">
          Rust bars denote Open-Market; ink bars denote Fortune 1000. Applied AI (JF03) absorbs 60.8% of F1000 AI demand versus 39.1% in Open-Market, while Frontier Agents (JF04) and Applied AI (JF03) carry wide Open-Market base-salary premiums.
        </p>
      </div>
      <div class="controls-row">
        <input id="familySearch" class="ctrl-input" type="search" placeholder="Filter JF01-JF12..." aria-label="Filter job families">
        <select id="familySort" class="ctrl-select" aria-label="Sort job families">
          <option value="code">Sort: JF01&ndash;JF12 Order</option>
          <option value="pay_gap">Sort: Largest Pay Gap</option>
          <option value="om_share">Sort: Open-Market Share</option>
          <option value="f1_share">Sort: F1000 Share</option>
          <option value="share_delta">Sort: Share Divergence</option>
        </select>
      </div>
    </div>

    <div class="svg-wrap">
      {pay_svg}
    </div>

    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>Code</th>
            <th>Job Family</th>
            <th>Share Comparison (OM vs. F1000)</th>
            <th class="num">Open-Market</th>
            <th class="num">F1000</th>
            <th class="num">Share Delta</th>
            <th class="num">OM Median (n)</th>
            <th class="num">F1000 Median (n)</th>
            <th class="num">Pay Gap</th>
          </tr>
        </thead>
        <tbody id="familyTbody"></tbody>
      </table>
    </div>
  </section>

  <section class="panel" id="sec-workmode" data-sec="workmode">
    <div class="panel-head">
      <div>
        <h2>Work Mode Split &amp; Seniority Structure</h2>
        <p class="panel-desc">
          Toggle work-mode denominators between explicitly specified postings ({h["om_wm_specified"]:,} Open-Market vs. {h["f1_wm_specified"]:,} F1000) and all postings. Notice the seniority paradox: F1000 skews more heavily toward Staff/Principal and Exec titles yet pays {_fmt_usd(h["median_gap_usd"])} less at the median.
        </p>
      </div>
      <div class="controls-row">
        <button type="button" class="pill-btn active" data-wm-mode="specified">Specified Only ({h["om_wm_specified"]} vs. {h["f1_wm_specified"]})</button>
        <button type="button" class="pill-btn" data-wm-mode="all">All Postings ({h["om_postings"]:,} vs. {h["f1_postings"]:,})</button>
      </div>
    </div>

    <div class="two-col">
      <div class="sub-card">
        <h3>Work Mode Split (Remote / Hybrid / Onsite)</h3>
        <div id="workModeList" class="dual-list"></div>
      </div>
      <div class="sub-card">
        <h3>Seniority Mix (% of All Postings)</h3>
        <div class="dual-list">
          {"".join(seniority_bars_html)}
        </div>
      </div>
    </div>
  </section>

  <section class="panel" id="sec-stacks" data-sec="stacks">
    <div class="panel-head">
      <div>
        <h2>Cloud / AI Stack, Legacy ERP &amp; Compliance Mandate Divergence</h2>
        <p class="panel-desc">
          Mention intensity normalized per full-JD posting ({h["om_full_jd"]:,} Open-Market vs. {h["f1_full_jd"]:,} F1000). Compare enterprise cloud/ERP/governance mandates (Azure, RAG, SharePoint, SAP, FedRAMP, SR 11-7) against open-market model and systems stacks (Anthropic, CUDA, Fine-Tuning/LoRA, HIPAA biotech).
        </p>
      </div>
      <div class="controls-row">
        <button type="button" class="pill-btn active" data-stack-tab="cloud_stack">Cloud &amp; AI Stack</button>
        <button type="button" class="pill-btn" data-stack-tab="legacy_erp">Legacy Enterprise ERP</button>
        <button type="button" class="pill-btn" data-stack-tab="compliance">Compliance Mandates</button>
        <select id="stackSort" class="ctrl-select" aria-label="Sort stack rows">
          <option value="delta_desc">Sort: Open-Market Lead</option>
          <option value="delta_asc">Sort: F1000 Lead</option>
          <option value="combined">Sort: Combined Mentions</option>
        </select>
      </div>
    </div>

    <div id="stackList" class="dual-list"></div>
  </section>

  <section class="boundary-panel" aria-label="What This Does Not Show">
    <h2>What This Does Not Show</h2>
    <ul class="boundary-list">
      <li><strong>Base Salary Only (No Equity, RSUs, or Cash Bonus):</strong> Reported figures are annual USD base-salary midpoints. Total compensation at frontier AI labs and public Fortune 1000 firms can diverge substantially once equity and annual bonuses are included.</li>
      <li><strong>Partial &amp; Geographically Skewed Salary Disclosure:</strong> Disclosed USD bands cover {h["om_sal_n"]:,} Open-Market postings ({h["om_sal_disclosure_pct"]:.1f}%) and {h["f1_sal_n"]:,} Fortune 1000 postings ({h["f1_sal_disclosure_pct"]:.1f}%), over-representing US pay-transparency jurisdictions.</li>
      <li><strong>Small-Sample Job Family Medians:</strong> Cells with fewer than 10 salary observations (such as F1000 JF02 n=4, JF08 n=4, JF09 n=6, and Open-Market JF06 n=9) carry wide confidence intervals.</li>
      <li><strong>Work-Mode Disclosure Asymmetry:</strong> 92.4% of Fortune 1000 postings omit a structured work-mode tag compared to 44.3% in Open-Market; specified-only percentages reflect disclosed subsets rather than the full corpus.</li>
      <li><strong>Overlapping Employer Frames:</strong> Some Fortune 1000 enterprises also post on public boards indexed by the Open-Market census; the two datasets are distinct sampling frames rather than strictly disjoint employer lists.</li>
      <li><strong>Lexical Mentions vs. Core Ownership:</strong> Stack, ERP, and compliance shares measure keyword occurrence in full job descriptions, not whether a skill is a primary daily requirement or a secondary preference.</li>
    </ul>
  </section>

  <footer class="page-footer">
    <span>Signal Desk &middot; Cross-Census Empirical Comparison &middot; F1000 mode: {html.escape(data["f1000_source_mode"])}</span>
    <div class="footer-links">
      <a class="footer-pill" href="index.html">3-Way Web Atlas</a>
      <a class="footer-pill" href="comp-benchmark.html">Comp Benchmark</a>
      <a class="footer-pill" href="skills.html">Skills Matrix</a>
      <a class="footer-pill" href="open-data.html">Open Data</a>
    </div>
  </footer>
</main>

<script id="crossCensusData" type="application/json">{embedded}</script>
<script>
(function () {{
  "use strict";
  const rawEl = document.getElementById("crossCensusData");
  if (!rawEl) return;
  const DATA = JSON.parse(rawEl.textContent || "{{}}");

  function esc(str) {{
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }}

  function fmtUsd(val) {{
    if (val === null || val === undefined) return "\u2014";
    return "$" + Math.round(val).toLocaleString("en-US");
  }}

  function fmtSignedUsd(val) {{
    if (val === null || val === undefined) return "\u2014";
    const n = Math.round(val);
    const sign = n > 0 ? "+" : n < 0 ? "-" : "";
    return sign + "$" + Math.abs(n).toLocaleString("en-US");
  }}

  function fmtSignedPp(val) {{
    if (val === null || val === undefined) return "\u2014";
    const sign = val > 0 ? "+" : "";
    return sign + Number(val).toFixed(1) + " pp";
  }}

  function deltaClass(val) {{
    if (val === null || val === undefined || val === 0) return "delta-flat";
    return val > 0 ? "delta-om" : "delta-f1";
  }}

  // 1. Section tabs
  const secBtns = Array.from(document.querySelectorAll("[data-section]"));
  const secPanels = Array.from(document.querySelectorAll("[data-sec]"));
  secBtns.forEach(function (btn) {{
    btn.addEventListener("click", function () {{
      const target = btn.getAttribute("data-section");
      secBtns.forEach(function (b) {{ b.classList.toggle("active", b === btn); }});
      secPanels.forEach(function (p) {{
        const show = target === "all" || p.getAttribute("data-sec") === target;
        p.classList.toggle("hidden", !show);
      }});
    }});
  }});

  // 2. Job Family Table
  const familyTbody = document.getElementById("familyTbody");
  const familySearch = document.getElementById("familySearch");
  const familySort = document.getElementById("familySort");

  function renderFamilies() {{
    const q = (familySearch.value || "").trim().toLowerCase();
    const mode = familySort.value;
    let rows = (DATA.families || []).slice();
    if (q) {{
      rows = rows.filter(function (r) {{
        return (r.full_name || "").toLowerCase().indexOf(q) !== -1;
      }});
    }}
    rows.sort(function (a, b) {{
      if (mode === "pay_gap") {{
        return (b.pay_gap_usd === null ? -999999 : b.pay_gap_usd) - (a.pay_gap_usd === null ? -999999 : a.pay_gap_usd);
      }}
      if (mode === "om_share") return b.om_share - a.om_share;
      if (mode === "f1_share") return b.f1_share - a.f1_share;
      if (mode === "share_delta") return Math.abs(b.share_delta_pp) - Math.abs(a.share_delta_pp);
      return a.code.localeCompare(b.code);
    }});

    const maxShare = Math.max(
      1,
      ...rows.map(function (r) {{ return Math.max(r.om_share, r.f1_share); }})
    );

    familyTbody.innerHTML = rows.map(function (r) {{
      const omW = (r.om_share / maxShare) * 100;
      const f1W = (r.f1_share / maxShare) * 100;
      const omMed = r.om_median_usd !== null ? fmtUsd(r.om_median_usd) + " (n=" + r.om_sal_n + ")" : "\u2014";
      const f1Med = r.f1_median_usd !== null ? fmtUsd(r.f1_median_usd) + " (n=" + r.f1_sal_n + ")" : "\u2014";
      const payGap = r.pay_gap_usd !== null
        ? '<span class="delta-chip ' + deltaClass(r.pay_gap_usd) + '">' + esc(fmtSignedUsd(r.pay_gap_usd)) + "</span>"
        : '<span class="delta-chip delta-flat">\u2014</span>';
      return (
        "<tr>" +
        '<td><code>' + esc(r.code) + "</code></td>" +
        "<td><strong>" + esc(r.name) + "</strong></td>" +
        '<td><div class="inline-bars">' +
          '<div class="track-line" title="Open-Market ' + r.om_share + '%"><div class="bar-om" style="width:' + omW.toFixed(1) + '%"></div></div>' +
          '<div class="track-line" title="F1000 ' + r.f1_share + '%"><div class="bar-f1" style="width:' + f1W.toFixed(1) + '%"></div></div>' +
        "</div></td>" +
        '<td class="num">' + r.om_count.toLocaleString("en-US") + " (" + r.om_share.toFixed(1) + "%)</td>" +
        '<td class="num">' + r.f1_count.toLocaleString("en-US") + " (" + r.f1_share.toFixed(1) + "%)</td>" +
        '<td class="num"><span class="delta-chip ' + deltaClass(r.share_delta_pp) + '">' + esc(fmtSignedPp(r.share_delta_pp)) + "</span></td>" +
        '<td class="num">' + esc(omMed) + "</td>" +
        '<td class="num">' + esc(f1Med) + "</td>" +
        '<td class="num">' + payGap + "</td>" +
        "</tr>"
      );
    }}).join("");
  }}

  familySearch.addEventListener("input", renderFamilies);
  familySort.addEventListener("change", renderFamilies);
  renderFamilies();

  // 3. Work Mode Split
  const wmList = document.getElementById("workModeList");
  const wmBtns = Array.from(document.querySelectorAll("[data-wm-mode]"));
  let wmMode = "specified";

  function renderWorkModes() {{
    const rows = (DATA.work_modes || []).filter(function (r) {{
      return wmMode === "all" || r.mode !== "Unspecified";
    }});
    wmList.innerHTML = rows.map(function (r) {{
      const omPct = wmMode === "all" ? r.om_all_pct : r.om_spec_pct;
      const f1Pct = wmMode === "all" ? r.f1_all_pct : r.f1_spec_pct;
      const delta = wmMode === "all" ? r.all_delta_pp : r.spec_delta_pp;
      return (
        '<div class="dual-row">' +
          '<div class="dual-head">' +
            '<span class="dual-label">' + esc(r.mode) + "</span>" +
            '<span class="dual-meta">' +
              '<span class="tag-om">OM ' + omPct.toFixed(1) + "% (" + r.om_count.toLocaleString("en-US") + ")</span>" +
              '<span class="tag-f1">F1000 ' + f1Pct.toFixed(1) + "% (" + r.f1_count.toLocaleString("en-US") + ")</span>" +
              '<span class="delta-chip ' + deltaClass(delta) + '">' + esc(fmtSignedPp(delta)) + "</span>" +
            "</span>" +
          "</div>" +
          '<div class="dual-tracks">' +
            '<div class="track-line"><div class="bar-om" style="width:' + Math.min(100, omPct).toFixed(1) + '%"></div></div>' +
            '<div class="track-line"><div class="bar-f1" style="width:' + Math.min(100, f1Pct).toFixed(1) + '%"></div></div>' +
          "</div>" +
        "</div>"
      );
    }}).join("");
  }}

  wmBtns.forEach(function (btn) {{
    btn.addEventListener("click", function () {{
      wmMode = btn.getAttribute("data-wm-mode") || "specified";
      wmBtns.forEach(function (b) {{ b.classList.toggle("active", b === btn); }});
      renderWorkModes();
    }});
  }});
  renderWorkModes();

  // 4. Stack / Legacy ERP / Compliance Divergence
  const stackList = document.getElementById("stackList");
  const stackBtns = Array.from(document.querySelectorAll("[data-stack-tab]"));
  const stackSort = document.getElementById("stackSort");
  let activeStackTab = "cloud_stack";

  function renderStacks() {{
    const rows = (DATA[activeStackTab] || []).slice();
    const sortKey = stackSort.value;
    rows.sort(function (a, b) {{
      if (sortKey === "delta_asc") return a.delta_pp - b.delta_pp;
      if (sortKey === "combined") return b.combined_count - a.combined_count;
      return b.delta_pp - a.delta_pp;
    }});
    const maxPct = Math.max(
      1,
      ...rows.map(function (r) {{ return Math.max(r.om_pct, r.f1_pct); }})
    );
    stackList.innerHTML = rows.map(function (r) {{
      const omW = (r.om_pct / maxPct) * 100;
      const f1W = (r.f1_pct / maxPct) * 100;
      const omText = r.om_tracked ? ("OM " + r.om_pct.toFixed(1) + "% (" + r.om_count.toLocaleString("en-US") + ")") : "OM not tracked";
      const f1Text = r.f1_tracked ? ("F1000 " + r.f1_pct.toFixed(1) + "% (" + r.f1_count.toLocaleString("en-US") + ")") : "F1000 not tracked";
      const deltaBadge = (r.om_tracked && r.f1_tracked)
        ? '<span class="delta-chip ' + deltaClass(r.delta_pp) + '">' + esc(fmtSignedPp(r.delta_pp)) + "</span>"
        : '<span class="delta-chip delta-flat">1-sided</span>';
      const noteHtml = r.note ? '<div class="dual-note">' + esc(r.note) + "</div>" : "";
      return (
        '<div class="dual-row">' +
          '<div class="dual-head">' +
            '<span class="dual-label">' + esc(r.label) + "</span>" +
            '<span class="dual-meta">' +
              '<span class="tag-om">' + esc(omText) + "</span>" +
              '<span class="tag-f1">' + esc(f1Text) + "</span>" +
              deltaBadge +
            "</span>" +
          "</div>" +
          '<div class="dual-tracks">' +
            '<div class="track-line"><div class="bar-om" style="width:' + omW.toFixed(1) + '%"></div></div>' +
            '<div class="track-line"><div class="bar-f1" style="width:' + f1W.toFixed(1) + '%"></div></div>' +
          "</div>" +
          noteHtml +
        "</div>"
      );
    }}).join("");
  }}

  stackBtns.forEach(function (btn) {{
    btn.addEventListener("click", function () {{
      activeStackTab = btn.getAttribute("data-stack-tab") || "cloud_stack";
      stackBtns.forEach(function (b) {{ b.classList.toggle("active", b === btn); }});
      renderStacks();
    }});
  }});
  stackSort.addEventListener("change", renderStacks);
  renderStacks();
}})();
</script>
</body>
</html>
"""


def build_cross_census(
    open_market_path: Path = DEFAULT_OPEN_MARKET,
    f1000_live_path: Path = DEFAULT_SIBLING_F1000,
    f1000_snapshot_path: Path = DEFAULT_F1000_SNAPSHOT,
    report_out: Path = DEFAULT_REPORT_OUT,
    html_out: Path = DEFAULT_HTML_OUT,
) -> dict[str, Any]:
    """Run full cross-census comparison and emit Markdown + HTML outputs."""
    open_market, f1000, source_mode = load_inputs(
        open_market_path=open_market_path,
        f1000_live_path=f1000_live_path,
        f1000_snapshot_path=f1000_snapshot_path,
        refresh_snapshot=True,
    )
    data = compute_cross_census(open_market, f1000, source_mode)

    md_text = render_markdown_report(data)
    report_out.parent.mkdir(parents=True, exist_ok=True)
    report_out.write_text(md_text, encoding="utf-8", newline="\n")

    html_text = render_html_page(data)
    html_out.parent.mkdir(parents=True, exist_ok=True)
    html_out.write_text(html_text, encoding="utf-8", newline="\n")

    h = data["headline"]
    print(
        f"[OK] Cross-Census ({source_mode}): "
        f"OM {h['om_postings']:,} ({_fmt_usd(h['om_median_usd'])}) vs. "
        f"F1000 {h['f1_postings']:,} ({_fmt_usd(h['f1_median_usd'])}), "
        f"gap {_fmt_signed_usd(h['median_gap_usd'])}"
    )
    print(f"[OK] Wrote {report_out} ({len(md_text):,} bytes)")
    print(f"[OK] Wrote {html_out} ({len(html_text):,} bytes)")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description="Build F1000 vs. Open-Market Cross-Census Comparison.")
    parser.add_argument("--open-market", type=Path, default=DEFAULT_OPEN_MARKET)
    parser.add_argument("--f1000", type=Path, default=DEFAULT_SIBLING_F1000)
    parser.add_argument("--f1000-snapshot", type=Path, default=DEFAULT_F1000_SNAPSHOT)
    parser.add_argument("--report-out", type=Path, default=DEFAULT_REPORT_OUT)
    parser.add_argument("--html-out", type=Path, default=DEFAULT_HTML_OUT)
    args = parser.parse_args()
    build_cross_census(
        open_market_path=args.open_market,
        f1000_live_path=args.f1000,
        f1000_snapshot_path=args.f1000_snapshot,
        report_out=args.report_out,
        html_out=args.html_out,
    )


if __name__ == "__main__":
    main()
