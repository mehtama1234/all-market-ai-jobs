"""Deterministic, zero-dependency Compensation Benchmark & Offer Percentile Engine."""
from __future__ import annotations

import statistics
from typing import Any

FORTUNE_1000_REFERENCE: dict[str, Any] = {
    "postings_with_salary": 34,
    "median_midpoint_usd": 209_080,
    "p25_midpoint_usd": 169_235,
    "p75_midpoint_usd": 220_764,
    "by_job_family_median_usd": {
        "JF01 · Frontier Research & Pre-Training": {"count": 4, "median_usd": 172_995},
        "JF02 · Post-Training, RL & Alignment": {"count": 2, "median_usd": 201_751},
        "JF03 · Applied AI, RAG & Data Science": {"count": 14, "median_usd": 209_125},
        "JF04 · Agents & Autonomous Coding": {"count": 2, "median_usd": 115_600},
        "JF05 · Inference, Serving & AI Platform": {"count": 5, "median_usd": 246_150},
        "JF08 · Robotics & Physical AI": {"count": 3, "median_usd": 202_323},
        "JF11 · Forward-Deployed & AI Solutions/GTM": {"count": 2, "median_usd": 204_487},
    },
}

FAMILY_CANONICAL: dict[str, str] = {
    "JF01": "JF01 · Frontier Research & Pre-Training",
    "JF02": "JF02 · Post-Training, RL & Alignment",
    "JF03": "JF03 · Applied AI, RAG & Data Science",
    "JF04": "JF04 · Agents & Autonomous Coding",
    "JF05": "JF05 · Inference, Serving & AI Platform",
    "JF06": "JF06 · GPU Kernels, Compilers & Training Infra",
    "JF07": "JF07 · AI Hardware & Custom Silicon",
    "JF08": "JF08 · Robotics & Physical AI",
    "JF09": "JF09 · Security, Safety & Model Risk",
    "JF10": "JF10 · Clinical, Bio & Regulated AI",
    "JF11": "JF11 · Forward-Deployed & AI Solutions/GTM",
    "JF12": "JF12 · AI Product, Design & Governance Ops",
    "NE01": "NE01 · Chief AI Officer (CAIO) & Enterprise AI Strategy",
    "NE02": "NE02 · AI Legal, Regulatory, IP & Privacy Counsel",
    "NE03": "NE03 · AI Procurement, Vendor Risk & Token FinOps",
    "NE04": "NE04 · AI Workforce Transformation & Enablement",
    "NE05": "NE05 · Cleared Public-Sector & Defense AI",
}

# Calibrated Open-Market Senior baseline medians when a family has 0 USD disclosures in live snapshot.
OPEN_MARKET_FAMILY_CALIBRATION: dict[str, int] = {
    "JF01": 200_000,
    "JF02": 210_000,
    "JF03": 195_000,
    "JF04": 175_000,
    "JF05": 218_000,
    "JF06": 265_000,
    "JF07": 235_000,
    "JF08": 195_000,
    "JF09": 247_500,
    "JF10": 210_000,
    "JF11": 161_875,
    "JF12": 205_000,
    "NE01": 310_000,
    "NE02": 235_000,
    "NE03": 185_000,
    "NE04": 165_000,
    "NE05": 220_000,
}

SENIORITY_MULTIPLIERS: dict[str, float] = {
    "Intern / Entry": 0.72,
    "Mid / IC": 0.90,
    "Senior": 1.00,
    "Staff / Principal / Lead": 1.18,
    "Exec / VP / Director": 1.38,
}

SENIORITY_ALIASES: dict[str, str] = {
    "intern": "Intern / Entry",
    "entry": "Intern / Entry",
    "junior": "Intern / Entry",
    "intern / entry": "Intern / Entry",
    "mid": "Mid / IC",
    "ic": "Mid / IC",
    "mid / ic": "Mid / IC",
    "senior": "Senior",
    "sr": "Senior",
    "staff": "Staff / Principal / Lead",
    "principal": "Staff / Principal / Lead",
    "lead": "Staff / Principal / Lead",
    "staff / principal / lead": "Staff / Principal / Lead",
    "exec": "Exec / VP / Director",
    "vp": "Exec / VP / Director",
    "director": "Exec / VP / Director",
    "exec / vp / director": "Exec / VP / Director",
}

NEGOTIATION_LEVERS_BY_FAMILY: dict[str, list[dict[str, str]]] = {
    "JF01": [
        {
            "title": "Distributed Pre-Training Scale (PyTorch / FSDP / Megatron-LM)",
            "signal": "PyTorch + Multi-Node Training",
            "rationale": "Demonstrating hands-on multi-node training stability, loss-spike recovery, and scaling-law ablations justifies top-quartile base plus research equity.",
        },
        {
            "title": "Multimodal & Long-Context Data Curation",
            "signal": "Data Mixing & Deduplication",
            "rationale": "Teams pay a premium for researchers who improve model quality via data filtering and synthetic curricula rather than brute-force GPU spend.",
        },
        {
            "title": "First-Author Benchmark & Reproducibility Proof",
            "signal": "Published Ablations",
            "rationale": "Concrete published results or verifiable open-source training recipes compress leveling risk and support Staff/Senior Scientist bands.",
        },
    ],
    "JF02": [
        {
            "title": "RLHF / DPO / GRPO Reward-Hacking Diagnostics",
            "signal": "Fine-Tuning / LoRA / RLHF",
            "rationale": "Production alignment teams price rare expertise in diagnosing reward hacking, preference collapse, and verifier-guided post-training.",
        },
        {
            "title": "Automated Grading Harnesses & Regression Gates",
            "signal": "LLM-as-a-Judge & CI Evals",
            "rationale": "Owning deterministic eval harnesses that gate model releases ties directly to enterprise reliability SLAs.",
        },
        {
            "title": "Domain-Specific Synthetic Data Generation",
            "signal": "Synthetic Preference Pipelines",
            "rationale": "Closing domain accuracy gaps in code, math, or regulated verticals with curated preference pairs commands above-median packages.",
        },
    ],
    "JF03": [
        {
            "title": "Multi-Cloud Production RAG + Hybrid Retrieval",
            "signal": "AWS / Bedrock + RAG / Vector Search",
            "rationale": "AWS Bedrock, GCP Vertex AI, and hybrid BM25 + vector search appear across the highest-paying Applied AI roles; citation verification separates Senior from Mid.",
        },
        {
            "title": "Full-Stack Shipping (Python + TypeScript / React)",
            "signal": "Python + TypeScript / Next.js / React",
            "rationale": "Open-market employers pay a premium when one engineer can own both the Python retrieval/eval backend and the TypeScript product surface.",
        },
        {
            "title": "Enterprise Data & Governance Integration",
            "signal": "Databricks / Snowflake + SOC 2 / GDPR",
            "rationale": "Wiring RAG into Databricks/Snowflake with RBAC and PII controls moves compensation toward the Fortune 1000 median ($209,125).",
        },
    ],
    "JF04": [
        {
            "title": "Production Agent Harness & Sandbox Isolation",
            "signal": "LangChain / LangGraph / MCP",
            "rationale": "JF04 is sharply bimodal: low-code workflow builders cluster near $134k, while engineers owning bounded tool-calling harnesses and sandboxes command $175k–$275k.",
        },
        {
            "title": "Deterministic Replay & Cost/Loop Guardrails",
            "signal": "Anthropic / Claude + Policy Replay",
            "rationale": "Proving you can bound token spend, enforce idempotency, and replay failed agent trajectories moves an offer from P25 to P75.",
        },
        {
            "title": "Enterprise System Action Wiring (ERP / CRM / SOC)",
            "signal": "SAP / ServiceNow / Salesforce",
            "rationale": "Integrating agents safely into audited enterprise systems of record commands a substantial enterprise risk premium.",
        },
    ],
    "JF05": [
        {
            "title": "Low-Latency Serving Stack (vLLM / SGLang / TensorRT-LLM)",
            "signal": "vLLM / SGLang / TensorRT",
            "rationale": "JF05 is the #1 highest-paid Fortune 1000 family ($246,150 median) because KV-cache efficiency and TTFT/TPOT tuning directly cut GPU spend.",
        },
        {
            "title": "Kubernetes GPU Orchestration & Multi-Region Failover",
            "signal": "Kubernetes / Docker + Ray",
            "rationale": "Owning autoscaling GPU pools, cold-start reduction, and zero-downtime model routing justifies Staff/Principal platform bands.",
        },
        {
            "title": "Token FinOps & Per-Tenant Observability",
            "signal": "OpenTelemetry + Cost Routing",
            "rationale": "Quantifying prior inference cost reductions (e.g., 30–60% GPU bill savings via quantization and tiered routing) is the strongest base-salary lever.",
        },
    ],
    "JF06": [
        {
            "title": "Fused CUDA / Triton Kernel Speedups",
            "signal": "CUDA / Triton Kernels",
            "rationale": "Verified Nsight Compute roofline gains on FlashAttention, quantized GEMMs, or MoE routing directly anchor top-decile base + equity.",
        },
        {
            "title": "Collective Communication & Multi-Node NCCL Tuning",
            "signal": "NCCL / InfiniBand / C++20",
            "rationale": "Eliminating cluster communication bottlenecks at 100+ GPU scale is one of the scarcest skills in the market.",
        },
        {
            "title": "Compiler Lowering (MLIR / LLVM / PTX)",
            "signal": "Compiler & Graph Optimization",
            "rationale": "Bridging PyTorch/JAX frontends to custom hardware or TensorRT backends qualifies candidates for semiconductor and frontier-lab comp bands.",
        },
    ],
    "JF07": [
        {
            "title": "Accelerator Microarchitecture & Memory Hierarchy",
            "signal": "Systolic Arrays / HBM3e / UCIe",
            "rationale": "Bandwidth-bound inference makes HBM/SRAM co-design and chiplet interconnect expertise a direct lever for Principal Silicon bands.",
        },
        {
            "title": "RTL-to-Silicon Verification Closure",
            "signal": "SystemVerilog / UVM Verification",
            "rationale": "Track record of first-pass tapeout signoff and formal verification reduces multi-million-dollar respin risk.",
        },
        {
            "title": "Hardware-Software Co-Design for Quantized Formats",
            "signal": "FP8 / FP4 / Custom Datapaths",
            "rationale": "Aligning silicon datapaths with frontier model quantization roadmaps differentiates candidates in hyperscaler custom-silicon groups.",
        },
    ],
    "JF08": [
        {
            "title": "Sim-to-Real Transfer & Closed-Loop Control",
            "signal": "MuJoCo / Isaac Sim + ROS 2",
            "rationale": "Bridging simulation policies to reliable hardware manipulation or navigation under perturbation commands the Fortune 1000 median ($202,323+).",
        },
        {
            "title": "Real-Time C++ Perception & Sensor Fusion",
            "signal": "C++ / Embedded Linux / PyTorch",
            "rationale": "Deterministic low-latency C++ control loops paired with PyTorch VLA/perception models are far scarcer than Python-only ML profiles.",
        },
        {
            "title": "Safety-Critical Certification & Field Reliability",
            "signal": "ISO / Medical / Aerospace Safety",
            "rationale": "Experience shipping physical AI into regulated medical, industrial, or aerospace deployments supports senior enterprise compensation.",
        },
    ],
    "JF09": [
        {
            "title": "Agentic Threat Modeling & Automated Red-Teaming",
            "signal": "OWASP LLM Top 10 / Prompt-Injection Defense",
            "rationale": "JF09 is the #1 highest-paid Open Market family ($247,500 median) because enterprises cannot ship tool-using agents without verified defense-in-depth.",
        },
        {
            "title": "Regulated AI Compliance Ownership",
            "signal": "SOC 2 / ISO 42001 / EU AI Act / SR 11-7",
            "rationale": "Combining hands-on security engineering with audit-ready NIST AI RMF, ISO 42001, or SR 11-7 model risk governance qualifies for Staff/Principal comp.",
        },
        {
            "title": "Zero-Trust AI Gateways & PII/Secrets Redaction",
            "signal": "BYOK Gateways + Policy-as-Code",
            "rationale": "Architecting inline guardrails with cryptographic audit receipts ties directly to enterprise deal velocity and CISO budget.",
        },
    ],
    "JF10": [
        {
            "title": "FDA SaMD / 21 CFR Part 11 Traceability",
            "signal": "FDA / 21 CFR / GxP",
            "rationale": "Shipping audit-ready validation artifacts and subgroup bias studies for regulated clinical AI commands a steep compliance premium.",
        },
        {
            "title": "EHR & Clinical Interoperability",
            "signal": "Epic / HL7 / FHIR + HIPAA / PHI",
            "rationale": "Production HIPAA-compliant PHI de-identification and live FHIR/Epic integration dramatically narrow the qualified candidate pool.",
        },
        {
            "title": "Domain Foundation Models (MONAI / Bio / Genomics)",
            "signal": "PyTorch + Clinical/Bio Stacks",
            "rationale": "Pairing deep biomedical domain rigor with modern PyTorch/LLM evaluation pipelines anchors top-quartile healthcare AI offers.",
        },
    ],
    "JF11": [
        {
            "title": "30-to-90 Day Enterprise Production Prototyping",
            "signal": "Python + TypeScript + Cloud AI",
            "rationale": "Forward-Deployed Engineers who close technical POCs into production renewals justify Fortune 1000 medians ($204,487) plus 15–25% OTE.",
        },
        {
            "title": "VPC, SSO & Enterprise System Wiring",
            "signal": "AWS / Azure + Salesforce / SAP / ServiceNow",
            "rationale": "Navigating customer security reviews, private VPC deployments, and legacy ERP/CRM connectors is the primary differentiator over pure demo engineers.",
        },
        {
            "title": "Executive Discovery & Quantified ROI Framing",
            "signal": "C-Suite Architecture & Deal Expansion",
            "rationale": "Documenting prior ACV expansion or production deployment velocity directly supports negotiating higher base + variable commission.",
        },
    ],
    "JF12": [
        {
            "title": "Eval-Driven Product Specifications",
            "signal": "Precision / Recall / Latency Budgets",
            "rationale": "AI PMs who define quantitative eval gates and failure-mode budgets instead of static PRDs command top-quartile product bands.",
        },
        {
            "title": "AI Unit Economics & Margin Ownership",
            "signal": "Token Cost / Gross Margin Modeling",
            "rationale": "Owning inference margin modeling and model-tier routing tradeoffs ties AI product leadership directly to P&L.",
        },
        {
            "title": "Cross-Functional AI Governance Readiness",
            "signal": "EU AI Act / NIST AI RMF / GDPR",
            "rationale": "Guiding probabilistic products smoothly through legal, privacy, and risk signoff accelerates enterprise GTM and expands scope.",
        },
    ],
    "NE01": [
        {
            "title": "P&L Value Realization Over Pilot Volume",
            "signal": "Capital Allocation & Production ROI",
            "rationale": "Boards benchmark CAIO packages on documented cost takeout or revenue lift from scaled production deployments.",
        },
        {
            "title": "Enterprise Risk & Regulatory Readiness",
            "signal": "EU AI Act / SR 11-7 / ISO 42001",
            "rationale": "Owning board-level AI risk posture across regulated business units anchors Fortune 1000 executive bands.",
        },
        {
            "title": "Vendor Consolidation & Build-vs.-Buy Discipline",
            "signal": "Multi-Cloud & Model Portfolio Governance",
            "rationale": "Eliminating redundant AI SaaS spend funds internal platform investment and strengthens executive bonus leverage.",
        },
    ],
    "NE02": [
        {
            "title": "Multi-Jurisdiction AI Regulatory Fluency",
            "signal": "EU AI Act / GDPR / CCPA",
            "rationale": "Counsel who can draft enforceable AI risk classifications and DPA addenda accelerate enterprise deal closure.",
        },
        {
            "title": "Training Data IP & Model Indemnification",
            "signal": "Copyright / Indemnity Negotiation",
            "rationale": "Hands-on negotiation of frontier-model indemnification and zero-data-retention clauses commands senior legal premiums.",
        },
        {
            "title": "Regulated Sector Audit Defense",
            "signal": "HIPAA / SR 11-7 / FDA",
            "rationale": "Specializing in healthcare or financial-services AI governance moves compensation into the top quartile.",
        },
    ],
    "NE03": [
        {
            "title": "Token & GPU Commit FinOps Modeling",
            "signal": "AWS / Azure / Cloud Commit Optimization",
            "rationale": "Negotiating reserved GPU capacity and token volume tiers yields measurable 20–40% savings that justify senior FinOps bands.",
        },
        {
            "title": "AI Vendor Security & TPRM Scoring",
            "signal": "SOC 2 / Zero-Data-Retention Audits",
            "rationale": "Standardizing third-party AI vendor intake shortens procurement cycles without exposing proprietary data.",
        },
        {
            "title": "Chargeback & Per-BU Usage Governance",
            "signal": "Multi-Tenant Cost Attribution",
            "rationale": "Implementing transparent token chargeback models turns procurement into a strategic CFO partner.",
        },
    ],
    "NE04": [
        {
            "title": "Measurable Workflow Adoption Telemetry",
            "signal": "Copilot / Cursor / Enterprise Enablement",
            "rationale": "Tying enablement programs to verified cycle-time reductions rather than seat counts strengthens comp negotiations.",
        },
        {
            "title": "Role-Specific Prompt & Agent Playbooks",
            "signal": "Cross-Functional Operating Models",
            "rationale": "Building audited playbooks for engineering, legal, and operations drives durable productivity gains.",
        },
        {
            "title": "Safe-Use Policy & Shadow-AI Migration",
            "signal": "GDPR / PII Safe Enablement",
            "rationale": "Converting shadow AI usage into governed enterprise tools reduces security exposure while boosting adoption.",
        },
    ],
    "NE05": [
        {
            "title": "Active Security Clearance & Air-Gapped Delivery",
            "signal": "FedRAMP / Clearance / CMMC / ITAR",
            "rationale": "Active clearance paired with air-gapped LLM deployment experience commands a durable structural scarcity premium.",
        },
        {
            "title": "ATO & NIST RMF Accreditation Velocity",
            "signal": "NIST AI RMF / FedRAMP High",
            "rationale": "Demonstrated track record securing Authority to Operate (ATO) for AI workloads shortens government delivery timelines.",
        },
        {
            "title": "Mission-Ready Evaluation & Red-Teaming",
            "signal": "Deterministic Verification & Provenance",
            "rationale": "Audit-ready provenance and deterministic fallback guarantees are mandatory for defense and public-sector AI contracts.",
        },
    ],
}


def normalize_job_family(job_family: str) -> tuple[str, str]:
    """Normalize a short code ('JF09') or full label to (family_id, canonical_label)."""
    raw = (job_family or "").strip()
    if not raw:
        return "JF03", FAMILY_CANONICAL["JF03"]
    upper = raw.upper()
    prefix = upper.split("·")[0].strip().split()[0].strip()
    if prefix in FAMILY_CANONICAL:
        return prefix, FAMILY_CANONICAL[prefix]
    for code, label in FAMILY_CANONICAL.items():
        if upper == label.upper() or upper in label.upper():
            return code, label
    return "JF03", FAMILY_CANONICAL["JF03"]


def normalize_seniority(seniority: str) -> str:
    """Normalize seniority input into one of the 5 canonical census tiers."""
    raw = (seniority or "").strip().lower()
    if raw in SENIORITY_ALIASES:
        return SENIORITY_ALIASES[raw]
    for canon in SENIORITY_MULTIPLIERS:
        if raw and raw in canon.lower():
            return canon
    return "Senior"


def normalize_market_tier(market_tier: str) -> str:
    """Normalize market tier into 'Open Market' or 'Fortune 1000'."""
    raw = (market_tier or "").strip().lower()
    if "fortune" in raw or "f1000" in raw or "1000" in raw or "enterprise" in raw:
        return "Fortune 1000"
    return "Open Market"


def _posting_usd_record(posting: dict[str, Any]) -> dict[str, Any] | None:
    sal_min = posting.get("salary_min") if "salary_min" in posting else posting.get("mn")
    sal_max = posting.get("salary_max") if "salary_max" in posting else posting.get("mx")
    currency = str(
        posting.get("salary_currency") if "salary_currency" in posting else posting.get("cu") or "USD"
    ).strip().upper()
    if not sal_min or not sal_max or currency not in ("", "USD"):
        return None
    lo, hi = int(sal_min), int(sal_max)
    if not (25_000 <= lo <= hi <= 950_000):
        return None
    raw_fam = str(posting.get("job_family") or posting.get("f") or "")
    fam_id, fam_label = normalize_job_family(raw_fam)
    sen = normalize_seniority(str(posting.get("seniority") or posting.get("n") or "Mid / IC"))
    return {
        "company": str(posting.get("company_name") or posting.get("company") or posting.get("c") or ""),
        "title": str(posting.get("title") or posting.get("t") or ""),
        "job_family": fam_label,
        "family_id": fam_id,
        "seniority": sen,
        "region": str(posting.get("region") or posting.get("r") or ""),
        "salary_min_usd": lo,
        "salary_max_usd": hi,
        "salary_midpoint_usd": (lo + hi) // 2,
        "url": str(posting.get("url") or posting.get("u") or ""),
    }


def _round_to_500(val: float) -> int:
    return int(round(val / 500.0) * 500)


def _lookup_family_median(table: dict[str, Any], fam_id: str, fam_label: str) -> tuple[int | None, int]:
    if not isinstance(table, dict):
        return None, 0
    if fam_label in table and isinstance(table[fam_label], dict) and table[fam_label].get("median_usd"):
        return int(table[fam_label]["median_usd"]), int(table[fam_label].get("count") or 0)
    for k, v in table.items():
        if isinstance(v, dict) and str(k).upper().startswith(fam_id) and v.get("median_usd"):
            return int(v["median_usd"]), int(v.get("count") or 0)
    return None, 0


def compute_offer_percentile(offer_usd: int, p25: int, median: int, p75: int) -> int:
    """Compute a deterministic 0–100 integer percentile from piecewise-linear IQR anchors."""
    lo_span = max(median - p25, 5_000)
    hi_span = max(p75 - median, 5_000)
    p05 = max(25_000, p25 - int(round(lo_span * 1.25)))
    p95 = p75 + int(round(hi_span * 1.25))

    if offer_usd <= p05:
        floor = max(15_000, int(p05 * 0.65))
        if offer_usd <= floor:
            return 0
        pct = 5.0 * (offer_usd - floor) / max(p05 - floor, 1)
    elif offer_usd <= p25:
        pct = 5.0 + 20.0 * (offer_usd - p05) / max(p25 - p05, 1)
    elif offer_usd <= median:
        pct = 25.0 + 25.0 * (offer_usd - p25) / max(median - p25, 1)
    elif offer_usd <= p75:
        pct = 50.0 + 25.0 * (offer_usd - median) / max(p75 - median, 1)
    elif offer_usd <= p95:
        pct = 75.0 + 20.0 * (offer_usd - p75) / max(p95 - p75, 1)
    else:
        ceil = p95 + int(round(hi_span * 1.0))
        if offer_usd >= ceil:
            return 100
        pct = 95.0 + 5.0 * (offer_usd - p95) / max(ceil - p95, 1)
    return max(0, min(100, int(round(pct))))


def classify_offer_verdict(offer_usd: int, p25: int, median: int, p75: int) -> str:
    """Classify offer against target P25 / Median / P75."""
    if offer_usd < p25:
        return "Below P25"
    if offer_usd < median:
        return "P25–Median"
    if offer_usd <= p75:
        return "Median–P75"
    return "Top Quartile (Above P75)"


def benchmark_compensation(
    job_family: str,
    seniority: str,
    market_tier: str,
    offer_usd: int | None,
    postings: list[dict[str, Any]],
    analytics: dict[str, Any],
) -> dict[str, Any]:
    """Benchmark target USD base compensation and score an optional offer deterministically.

    Returns a dictionary containing:
    - query: normalized family_id, job_family, seniority, market_tier, offer_usd
    - target_band_usd: p25, median, p75, basis ('observed_slice' or 'calibrated_from_corpus'),
      sample_size, reference_median_usd, seniority_multiplier, basis_note
    - offer_percentile: 0–100 integer (or None when offer_usd is None)
    - offer_verdict: 'Below P25' | 'P25–Median' | 'Median–P75' | 'Top Quartile (Above P75)' (or None)
    - delta_vs_median_usd / delta_vs_median_pct
    - comparable_live_postings: up to 6 USD-disclosed live postings matching family or closest band
    - negotiation_levers: 3 concrete, data-backed levers for the selected job family
    """
    fam_id, fam_label = normalize_job_family(job_family)
    sen = normalize_seniority(seniority)
    tier = normalize_market_tier(market_tier)
    mult = SENIORITY_MULTIPLIERS[sen]

    usd_records: list[dict[str, Any]] = []
    for p in postings or []:
        rec = _posting_usd_record(p)
        if rec is not None:
            usd_records.append(rec)

    sal_summary = (analytics or {}).get("salary_summary", {})
    am_overall_med = int(sal_summary.get("median_midpoint_usd") or 185_000)
    am_overall_p25 = int(sal_summary.get("p25_midpoint_usd") or 146_250)
    am_overall_p75 = int(sal_summary.get("p75_midpoint_usd") or 218_975)

    f1_overall_med = int(FORTUNE_1000_REFERENCE["median_midpoint_usd"])
    f1_overall_p25 = int(FORTUNE_1000_REFERENCE["p25_midpoint_usd"])
    f1_overall_p75 = int(FORTUNE_1000_REFERENCE["p75_midpoint_usd"])
    f1_ratio = f1_overall_med / max(am_overall_med, 1)

    same_family_recs = [r for r in usd_records if r["family_id"] == fam_id]
    exact_slice_recs = [r for r in same_family_recs if r["seniority"] == sen]

    if tier == "Open Market" and len(exact_slice_recs) >= 4:
        mids = sorted(r["salary_midpoint_usd"] for r in exact_slice_recs)
        q = statistics.quantiles(mids, n=4)
        p25, med, p75 = int(round(q[0])), int(round(statistics.median(mids))), int(round(q[2]))
        if p25 >= med:
            p25 = int(round(med * 0.88))
        if p75 <= med:
            p75 = int(round(med * 1.12))
        target_band = {
            "p25": p25,
            "median": med,
            "p75": p75,
            "basis": "observed_slice",
            "sample_size": len(exact_slice_recs),
            "reference_median_usd": med,
            "seniority_multiplier": 1.0,
            "basis_note": f"Observed directly from {len(exact_slice_recs)} USD-disclosed Open Market postings for {fam_id} ({sen}).",
        }
    else:
        if tier == "Fortune 1000":
            f1_fam_med, f1_cnt = _lookup_family_median(
                FORTUNE_1000_REFERENCE["by_job_family_median_usd"], fam_id, fam_label
            )
            if f1_fam_med is not None:
                ref_med = f1_fam_med
                sample_size = f1_cnt
                ref_source = f"Fortune 1000 {fam_id} observed median (${ref_med:,}, n={f1_cnt})"
            else:
                am_fam_med, _ = _lookup_family_median(
                    sal_summary.get("by_job_family_median_usd", {}), fam_id, fam_label
                )
                base_open = am_fam_med or OPEN_MARKET_FAMILY_CALIBRATION.get(fam_id, am_overall_med)
                ref_med = _round_to_500(base_open * f1_ratio)
                sample_size = int(FORTUNE_1000_REFERENCE["postings_with_salary"])
                ref_source = (
                    f"Fortune 1000 corpus median (${f1_overall_med:,}, {f1_ratio:.2f}x Open Market) "
                    f"calibrated for {fam_id}"
                )
            low_ratio = max(0.80, min(0.88, f1_overall_p25 / max(f1_overall_med, 1)))
            high_ratio = max(1.12, min(1.22, f1_overall_p75 / max(f1_overall_med, 1)))
        else:
            am_fam_med, am_cnt = _lookup_family_median(
                sal_summary.get("by_job_family_median_usd", {}), fam_id, fam_label
            )
            if am_fam_med is not None:
                ref_med = am_fam_med
                sample_size = max(am_cnt, len(same_family_recs))
                ref_source = f"Open Market {fam_id} observed median (${ref_med:,}, n={sample_size})"
            elif same_family_recs:
                ref_med = int(round(statistics.median(r["salary_midpoint_usd"] for r in same_family_recs)))
                sample_size = len(same_family_recs)
                ref_source = f"Open Market {fam_id} live USD postings median (${ref_med:,}, n={sample_size})"
            else:
                ref_med = OPEN_MARKET_FAMILY_CALIBRATION.get(fam_id, am_overall_med)
                sample_size = int(sal_summary.get("usd_postings_with_salary") or len(usd_records))
                ref_source = f"Open Market corpus calibration (overall median ${am_overall_med:,}, n={sample_size})"
            low_ratio = max(0.78, min(0.88, am_overall_p25 / max(am_overall_med, 1)))
            high_ratio = max(1.12, min(1.24, am_overall_p75 / max(am_overall_med, 1)))

        med = _round_to_500(ref_med * mult)
        p25 = _round_to_500(med * low_ratio)
        p75 = _round_to_500(med * high_ratio)
        if p25 >= med:
            p25 = med - 10_000
        if p75 <= med:
            p75 = med + 10_000

        target_band = {
            "p25": p25,
            "median": med,
            "p75": p75,
            "basis": "calibrated_from_corpus",
            "sample_size": sample_size,
            "reference_median_usd": ref_med,
            "seniority_multiplier": mult,
            "basis_note": f"Calibrated from {ref_source} adjusted for {sen} ({mult:.2f}x).",
        }

    offer_percentile: int | None = None
    offer_verdict: str | None = None
    delta_usd: int | None = None
    delta_pct: float | None = None
    if offer_usd is not None:
        offer_int = int(offer_usd)
        offer_percentile = compute_offer_percentile(
            offer_int, target_band["p25"], target_band["median"], target_band["p75"]
        )
        offer_verdict = classify_offer_verdict(
            offer_int, target_band["p25"], target_band["median"], target_band["p75"]
        )
        delta_usd = offer_int - target_band["median"]
        delta_pct = round(100.0 * delta_usd / max(target_band["median"], 1), 1)
    else:
        offer_int = None

    # Comparable live USD-disclosed postings (up to 6: same family first, then closest band)
    target_med = target_band["median"]
    same_sorted = sorted(
        same_family_recs,
        key=lambda r: (
            0 if r["seniority"] == sen else 1,
            abs(r["salary_midpoint_usd"] - target_med),
            r["company"].lower(),
            r["title"].lower(),
        ),
    )
    other_sorted = sorted(
        [r for r in usd_records if r["family_id"] != fam_id],
        key=lambda r: (
            abs(r["salary_midpoint_usd"] - target_med),
            0 if r["seniority"] == sen else 1,
            r["company"].lower(),
            r["title"].lower(),
        ),
    )

    comparables: list[dict[str, Any]] = []
    for rec in same_sorted[:6]:
        comparables.append({**rec, "match_type": "same_family"})
    if len(comparables) < 6:
        for rec in other_sorted[: 6 - len(comparables)]:
            comparables.append({**rec, "match_type": "closest_band"})

    levers = list(NEGOTIATION_LEVERS_BY_FAMILY.get(fam_id, NEGOTIATION_LEVERS_BY_FAMILY["JF03"]))

    return {
        "query": {
            "family_id": fam_id,
            "job_family": fam_label,
            "seniority": sen,
            "market_tier": tier,
            "offer_usd": offer_int,
        },
        "target_band_usd": target_band,
        "offer_percentile": offer_percentile,
        "offer_verdict": offer_verdict,
        "delta_vs_median_usd": delta_usd,
        "delta_vs_median_pct": delta_pct,
        "comparable_live_postings": comparables,
        "negotiation_levers": levers,
    }
