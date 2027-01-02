"""Generate a self-contained, zero-CDN 3-Way AI Jobs & 17-Profile Master Atlas Web Explorer."""
from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.comp import (
    FORTUNE_1000_REFERENCE,
    NEGOTIATION_LEVERS_BY_FAMILY,
    OPEN_MARKET_FAMILY_CALIBRATION,
    SENIORITY_MULTIPLIERS,
)
from all_market_ai_jobs.extractor import (
    CLOUD_AI_PATTERNS,
    COMPLIANCE_PATTERNS,
    LEGACY_ENTERPRISE_PATTERNS,
)
from all_market_ai_jobs.interviews import (
    DEFAULT_FAMILY_STACKS,
    INTERVIEW_BANK,
    SENIORITY_CALIBRATION,
    TECHNICAL_FAMILY_IDS,
)
from all_market_ai_jobs.matcher import CATEGORY_WEIGHTS, extract_all_skill_tags

ANALYTICS_PATH = REPO_ROOT / "data" / "all_market_analytics.json"
TRENDS_PATH = REPO_ROOT / "data" / "trend_deltas.json"
COOCCURRENCE_PATH = REPO_ROOT / "data" / "stack_cooccurrence.json"
DB_PATH = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
MANIFEST_PATH = REPO_ROOT / "docs" / "exports" / "feed_manifest.json"
F1000_CANDIDATES = [
    Path(r"C:\Users\mehta\.gemini\antigravity\scratch\fortune-1000-ai-jobs\data\fortune1000_analytics.json"),
    REPO_ROOT.parent / "fortune-1000-ai-jobs" / "data" / "fortune1000_analytics.json",
]
OUT_HTML = REPO_ROOT / "docs" / "index.html"

# Canonical 17-Profile Master AI Job Profiles Atlas (12 Technical JF01-JF12 + 5 Non-Engineering NE01-NE05)
PROFILES_CATALOG: list[dict[str, Any]] = [
    {
        "id": "JF01",
        "group": "technical",
        "family_key": "JF01 · Frontier Research & Pre-Training",
        "title": "Frontier Research & Pre-Training",
        "summary": "Invents new model architectures, scaling laws, multimodal representations, and pre-training recipes on large GPU clusters.",
        "market_split": "Tiny share of total headcount (2.5% open market, 3.9% Fortune 1000), concentrated in frontier labs and select corporate research divisions.",
        "employers": "OpenAI, Anthropic, Google DeepMind, xAI, Mistral.ai, Salesforce AI Research, Varian/Siemens Healthineers, FutureSearch",
        "stack": ["PyTorch", "JAX", "Megatron-LM", "FSDP", "NCCL", "Custom Attention/MoE", "Distributed Data Curation"],
        "comp": "$173k–$200k median outside frontier labs; $250k–$450k+ base + equity at frontier labs",
        "interview": "Paper deep-dive, live PyTorch architecture implementation, scaling/math derivation, research taste.",
        "portfolio": "Reproducible training/ablation notebooks, interpretability probes, or published benchmarks with clear negative controls.",
    },
    {
        "id": "JF02",
        "group": "technical",
        "family_key": "JF02 · Post-Training, RL & Alignment",
        "title": "Post-Training, RL & Alignment",
        "summary": "Turns raw base models into reliable, domain-specialized assistants using SFT, RLHF, DPO/GRPO, synthetic data, and automated grading harnesses.",
        "market_split": "Fast-growing niche (1.6% Fortune 1000, 2.0% open market, higher inside AI labs). Enterprise roles center on domain evals and reward modeling.",
        "employers": "Frontier labs, Varian Medical Systems, Salesforce, applied model labs",
        "stack": ["PyTorch", "TRL", "OpenRLHF / Verl", "LoRA / QLoRA", "Hugging Face", "LLM-as-a-Judge", "Synthetic Preferences"],
        "comp": "$201,751 F1000 median midpoint ($155k–$260k typical senior range)",
        "interview": "Eval harness design, reward-hacking diagnosis, preference dataset curation, live Python/PyTorch debugging.",
        "portfolio": "Deterministic preference dataset pipeline, DPO/LoRA recipes, and regression-blocking eval harness.",
    },
    {
        "id": "JF03",
        "group": "technical",
        "family_key": "JF03 · Applied AI, RAG & Data Science",
        "title": "Applied AI, RAG & Data Science",
        "summary": "Workhorse of the AI economy — builds retrieval-augmented generation (RAG), search, forecasting, classification, and LLM features shipped to users.",
        "market_split": "#1 job family in every market (66.7% of Fortune 1000 AI roles, 38.9% of open-market roles). Open-market single-role employers often expect full-stack TypeScript + Python.",
        "employers": "Capital One, McKesson, Reddit, CrowdStrike, Descript, Ford, Cummins, Dollar General, Hormel Foods",
        "stack": ["Python", "AWS Bedrock", "Azure OpenAI", "GCP Vertex AI", "Claude / OpenAI", "Hybrid BM25 + Vector", "Databricks", "TypeScript / React"],
        "comp": "$195,000 open-market median; $209,125 Fortune 1000 median",
        "interview": "RAG failure-mode diagnosis (chunking, hallucination, reranking), SQL/Python coding, product metrics & A/B testing.",
        "portfolio": "Hybrid retrieval system with sentence-level citation verification, abstention on unsupported claims, and deterministic evals.",
    },
    {
        "id": "JF04",
        "group": "technical",
        "family_key": "JF04 · Agents & Autonomous Coding",
        "title": "Agents & Autonomous Coding",
        "summary": "Builds multi-step tool-using AI agents, execution sandboxes, context managers, and automated workflow orchestrators that act inside software, SOCs, or ERPs.",
        "market_split": "#2 family in the open market (15.1%) and 9.3% in Fortune 1000. Splits into workflow automation (n8n/Zapier) and production agent harness engineering (MCP/LangGraph/sandboxes).",
        "employers": "TRM Labs, Clera, Joulent, Nordstrom, McKesson, Bayer/Monsanto, Honeywell, Chubb",
        "stack": ["Python", "TypeScript", "Anthropic Claude", "MCP", "LangGraph", "Tool Sandboxing", "Deterministic Replay", "SAP BTP / ServiceNow"],
        "comp": "$133,750 open-market median (bimodal); $175k–$275k for senior agent harness engineers",
        "interview": "Design a bounded tool-calling loop with retries, idempotency, permissions, cost caps, and automated trajectory evals.",
        "portfolio": "Multi-step agent control plane with deterministic policy replay, CI release gates, and per-tenant budget guardrails.",
    },
    {
        "id": "JF05",
        "group": "technical",
        "family_key": "JF05 · Inference, Serving & AI Platform",
        "title": "Inference, Serving & AI Platform",
        "summary": "Owns the hosting plane that serves models reliably at low latency and controlled GPU cost — routing, batching, caching, observability, and failover.",
        "market_split": "5.9% open market, 9.3% Fortune 1000 — and #1 highest-paid family in the Fortune 1000 ($246,150 median base) because downtime or runaway token bills hit the P&L directly.",
        "employers": "Capital One, Nebius, Reddit, Honeywell, Ocwen, Nordstrom",
        "stack": ["vLLM", "SGLang", "TensorRT-LLM", "Kubernetes", "Ray", "Docker", "OpenTelemetry", "GPU FinOps Routing"],
        "comp": "$246,150 Fortune 1000 median ($200k–$300k senior/staff range)",
        "interview": "KV-cache math, TTFT vs. TPOT tradeoffs, continuous batching, autoscaling GPU pools, incident postmortem debugging.",
        "portfolio": "Live TTFT/throughput benchmarking suite, quantization tradeoffs, and per-tenant FinOps guardrails.",
    },
    {
        "id": "JF06",
        "group": "technical",
        "family_key": "JF06 · GPU Kernels, Compilers & Training Infra",
        "title": "GPU Kernels, Compilers & Training Infra",
        "summary": "Writes low-level CUDA, Triton, MLIR, and C++ kernels plus distributed networking (NCCL/InfiniBand) so training and inference maximize hardware utilization.",
        "market_split": "Ultra-specialized (0.6% open market); concentrated in chipmakers, GPU clouds, inference engines, and frontier labs.",
        "employers": "NVIDIA, Nebius, frontier labs, Modal, Fireworks, Together, Modular",
        "stack": ["CUDA", "CUTLASS", "Triton", "C++20", "MLIR / LLVM", "PTX", "NCCL", "Nsight Compute"],
        "comp": "$220k–$350k+ base ($400k–$800k+ total comp at NVIDIA and frontier labs)",
        "interview": "Roofline analysis, shared-memory bank conflicts, fused FlashAttention/GEMM kernel optimization, live C++/CUDA debugging.",
        "portfolio": "Custom Triton/CUDA kernel benchmarks with verified Nsight roofline speedups over naive PyTorch baselines.",
    },
    {
        "id": "JF07",
        "group": "technical",
        "family_key": "JF07 · AI Hardware & Custom Silicon",
        "title": "AI Hardware & Custom Silicon",
        "summary": "Architects next-generation AI accelerators, chiplets, HBM memory subsystems, optical interconnects, and edge NPUs from RTL to silicon bring-up.",
        "market_split": "0.8% open market; anchored in semiconductor leaders, hyperscaler custom-silicon teams, and European edge-AI hardware groups.",
        "employers": "NVIDIA, AMD, Broadcom, Google TPU, AWS Annapurna, Cerebras, Groq, Tenstorrent",
        "stack": ["SystemVerilog / RTL", "UVM Verification", "Chisel", "Thermal & Power Modeling", "HBM3e / PCIe Gen6 / UCIe", "HW-SW Co-Design"],
        "comp": "$190k–$300k+ base",
        "interview": "Microarchitecture design (systolic arrays, SRAM vs. HBM bandwidth), timing closure, RTL/UVM verification.",
        "portfolio": "Open-source RTL accelerator simulation, systolic-array throughput/power estimator, or hardware-aware quantization study.",
    },
    {
        "id": "JF08",
        "group": "technical",
        "family_key": "JF08 · Robotics & Physical AI",
        "title": "Robotics & Physical AI",
        "summary": "Connects perception, vision-language-action (VLA) policies, simulation, and real-time control loops to physical robots, vehicles, rockets, and medical devices.",
        "market_split": "7.3% of open-market AI roles (strong European & industrial footprint) and 2.3% of Fortune 1000 roles (MedTech and automotive).",
        "employers": "Varian/Siemens Healthineers, Isar Aerospace, Agile Robots SE, Batch Robotics GmbH, Chooch AI, Waymo, Figure",
        "stack": ["C++", "Python", "ROS 2", "MuJoCo / Isaac Sim", "PyTorch", "SLAM", "Sensor Fusion", "Embedded Linux"],
        "comp": "$202,323 Fortune 1000 median midpoint ($160k–$250k senior range)",
        "interview": "Kinematics/control math, sim-to-real failure diagnosis, real-time C++ concurrency, perception pipeline design.",
        "portfolio": "MuJoCo/ROS 2 closed-loop manipulation or perception controller with documented sim-to-real perturbation benchmarks.",
    },
    {
        "id": "JF09",
        "group": "technical",
        "family_key": "JF09 · Security, Safety & Model Risk",
        "title": "Security, Safety & Model Risk",
        "summary": "Defends AI systems against prompt injection, data exfiltration, jailbreaks, and model drift; runs automated red-teaming and enforces SR 11-7 / zero-trust guardrails.",
        "market_split": "8.4% of open-market AI roles — and #1 highest-paid family in the open market ($247,500 median base).",
        "employers": "CrowdStrike, Vercel, Salesforce, Molina Healthcare, Nordstrom, Ford, ON Semiconductor",
        "stack": ["OWASP LLM Top 10", "PII / Secrets Redaction", "BYOK Gateways", "Policy-as-Code", "Red-Teaming", "SR 11-7", "NIST AI RMF", "ISO 42001"],
        "comp": "$247,500 open-market median ($180k–$375k senior-to-VP range)",
        "interview": "Threat-model an agentic app with live tool access, design a defense-in-depth firewall, audit a prompt-injection incident.",
        "portfolio": "Deterministic prompt-injection/PII firewall with cryptographic audit receipts and policy replay diffs.",
    },
    {
        "id": "JF10",
        "group": "technical",
        "family_key": "JF10 · Clinical, Bio & Regulated AI",
        "title": "Clinical, Bio & Regulated AI",
        "summary": "Builds and validates AI models for clinical diagnostics, drug discovery, genomics, radiology, and hospital workflows under FDA, HIPAA, and GxP traceability.",
        "market_split": "Specialized regulated track across medical imaging, pharma R&D, and EHR-integrated clinical decision support.",
        "employers": "Varian/Siemens Healthineers, McKesson, Doctolib, Solace, pharma & biotech labs",
        "stack": ["PyTorch", "MONAI", "AlphaFold / ESM / RDKit", "HL7 / FHIR / Epic", "HIPAA / PHI De-ID", "FDA 21 CFR Part 11 / SaMD"],
        "comp": "$175k–$255k senior/staff range",
        "interview": "Clinical sensitivity/specificity tradeoffs, bias & subgroup validation, HIPAA/FDA audit trail architecture.",
        "portfolio": "Deterministic clinical citation audit, PHI redaction, and reproducible verification receipts.",
    },
    {
        "id": "JF11",
        "group": "technical",
        "family_key": "JF11 · Forward-Deployed & AI Solutions/GTM",
        "title": "Forward-Deployed & AI Solutions / GTM",
        "summary": "Embeds directly with enterprise customers to scope high-ROI use cases, wire AI agents into CRM/ERP/VPC environments, prove value in 30–90 days, and feed gaps back to product.",
        "market_split": "#3 family in the open market (14.0%) and 3.9% in Fortune 1000 — primary bridge between AI vendors/consultancies and non-tech enterprises.",
        "employers": "Salesforce, Provectus, Camunda, CDW, Insight Enterprises, Theodo, SFEIR, Capco, adesso",
        "stack": ["Python", "TypeScript", "REST / GraphQL / SSO / VPC", "Claude / Bedrock / Azure OpenAI", "Salesforce / SAP / ServiceNow", "Executive Prototyping"],
        "comp": "$161,875 open-market median; $204,487 Fortune 1000 median (+15–25% OTE)",
        "interview": "Ambiguous customer discovery role-play, rapid prototyping under 45 minutes, architecture whiteboard with security objections.",
        "portfolio": "Deployed, interactive customer-ready demos with upload-your-own-doc workflows and instant audit receipts.",
    },
    {
        "id": "JF12",
        "group": "technical",
        "family_key": "JF12 · AI Product, Design & Governance Ops",
        "title": "AI Product, Design & Governance Ops",
        "summary": "Decides what AI products to build, how humans interact with probabilistic outputs, and which governance gates must pass before production launch.",
        "market_split": "4.2% open market, 1.6% Fortune 1000 — growing rapidly as enterprises replace static PRDs with eval-driven specs and risk registers.",
        "employers": "Clean Harbors, Marriott, Squarespace, Chubb, Ford",
        "stack": ["Eval-Driven Specs", "Precision / Recall / Latency Budgets", "EU AI Act", "NIST AI RMF", "Human-in-the-Loop UX", "Unit Economics"],
        "comp": "$165k–$280k senior-to-director range",
        "interview": "Define success metrics and failure modes for a probabilistic feature, prioritize build-vs.-buy, design human-override UX.",
        "portfolio": "Product teardown, live eval scorecard, and executive architecture brief.",
    },
    {
        "id": "NE01",
        "group": "non_engineering",
        "family_key": "",
        "title": "Chief AI Officer (CAIO) & Enterprise AI Strategy",
        "summary": "Reports to the CEO/CIO/CTO; sets enterprise AI capital allocation, build-vs.-buy policy, board-level risk posture, and P&L value realization across business units.",
        "market_split": "Executive budget-owner track rarely captured in pure IC engineering filters; governs pilot-to-production discipline.",
        "employers": "Typical titles: Chief AI Officer, VP of Enterprise AI, Head of AI Transformation, SVP AI Strategy",
        "stack": ["Portfolio Governance", "Capital Allocation", "Vendor Consolidation", "EU AI Act / SR 11-7 Readiness", "Cross-BU Operating Models"],
        "comp": "$280k–$500k+ base + bonus/equity in Fortune 1000 ($180k–$250k public sector)",
        "interview": "Board-level ROI defense, killing pilot purgatory, multi-year build-vs.-buy architecture and organizational design.",
        "portfolio": "Multi-market empirical intelligence briefings and executive P&L governance frameworks.",
    },
    {
        "id": "NE02",
        "group": "non_engineering",
        "family_key": "",
        "title": "AI Legal, IP, Privacy & Regulatory Counsel",
        "summary": "Negotiates model vendor DPAs and zero-data-retention clauses, reviews training-data IP indemnification, drafts acceptable-use policies, and enforces GDPR/CCPA/HIPAA/EU AI Act compliance.",
        "market_split": "Gatekeeper track in Fortune 1000 legal departments; controls vendor sign-off and incident privilege.",
        "employers": "Typical titles: AI Product Counsel, Senior Counsel – AI & Data Privacy, Director of AI Regulatory Affairs",
        "stack": ["Vendor DPA Redlining", "IP Indemnity & Training Opt-Outs", "DPIA / FRIA Assessments", "GDPR / CCPA / HIPAA", "FDA / SEC / FINRA Guidance"],
        "comp": "$200k–$360k base in Fortune 1000 & major tech firms",
        "interview": "Contract redlining exercise, cross-border data-transfer risk analysis, regulatory incident response.",
        "portfolio": "Zero-leak BYOK compliance playbooks, model risk registers, and audit-receipt governance templates.",
    },
    {
        "id": "NE03",
        "group": "non_engineering",
        "family_key": "",
        "title": "AI Procurement, Vendor Risk & FinOps / Capacity Planning",
        "summary": "Evaluates third-party AI vendors for lock-in and security, negotiates committed-spend token and GPU reservation contracts, and enforces per-team token/GPU budgets.",
        "market_split": "Commercial and infrastructure-finance track protecting gross margins against runaway inference spend.",
        "employers": "Typical titles: AI FinOps Lead, GPU Capacity & Compute Planner, Third-Party AI Risk Manager, AI Procurement Lead",
        "stack": ["Token Unit Economics", "Reserved vs. Spot GPU Modeling", "Model-Routing Cost Optimization", "SOC 2 / ISO 42001 Audits"],
        "comp": "$145k–$240k base",
        "interview": "Unit-economics modeling for high-volume inference, cloud commitment negotiation, vendor lock-in stress test.",
        "portfolio": "Per-tenant FinOps budget guardrails and latency-vs.-cost model routing benchmarks.",
    },
    {
        "id": "NE04",
        "group": "non_engineering",
        "family_key": "",
        "title": "AI Workforce Enablement, Change Management & AI UX Research",
        "summary": "Drives real adoption across non-technical teams (sales, claims, legal, clinical, store ops) so paid Copilot/Agentforce/internal AI seats save measurable hours.",
        "market_split": "Observed live in Fortune 1000 (e.g., McKesson GenAI Enablement Specialist - Everyday AI); bridges software rollout and human trust.",
        "employers": "Typical titles: GenAI Enablement Lead, AI Change Management Manager, AI Adoption Specialist, AI UX Researcher",
        "stack": ["Workflow Playbooks", "Safe-Use Training", "Adoption Telemetry", "Prompt & Agent Libraries", "Trust / Automation-Bias Research"],
        "comp": "$110k–$185k base",
        "interview": "Rollout plan for 5,000+ non-technical seats, measuring hours saved vs. vanity login metrics, handling resistance.",
        "portfolio": "Role-specific enablement playbooks, adoption scorecards, and human-in-the-loop UX studies.",
    },
    {
        "id": "NE05",
        "group": "non_engineering",
        "family_key": "",
        "title": "Public Sector, Cleared Defense & National Lab AI Tracks",
        "summary": "Deploys air-gapped, FedRAMP High / IL5–IL6, and classified AI systems for intelligence analysis, autonomous defense, cyber defense, DOE supercomputing, and federal services.",
        "market_split": "Operates outside public commercial ATS boards; requires US citizenship, clearance eligibility, and air-gapped open-weight deployment.",
        "employers": "USAJOBS (GS-1560/2210), DOE National Labs (LLNL, Oak Ridge, Sandia, Argonne), RTX, Northrop Grumman, Booz Allen, Anduril, Palantir",
        "stack": ["Secret / TS-SCI", "FedRAMP High / IL5–IL6", "CMMC / ITAR", "Air-Gapped Open-Weight Models", "Deterministic Auditability"],
        "comp": "$130k–$210k federal/national lab; $175k–$300k+ cleared defense-tech",
        "interview": "Air-gapped deployment architecture, strict provenance/audit trail design, mission reliability under adversarial conditions.",
        "portfolio": "Zero-external-CDN, air-gapped inference and deterministic cryptographic audit prototypes.",
    },
]

# Fallback Fortune 1000 snapshot used only if sibling repo file is absent (e.g., GitHub Actions CI)
F1000_FALLBACK: dict[str, Any] = {
    "coverage": {
        "total_companies_audited": 1000,
        "companies_with_verified_public_ats": 216,
        "companies_with_ai_postings": 91,
        "companies_zero_ai_roles": 125,
        "companies_blocked_antibot": 146,
        "companies_unsupported_ats": 172,
        "companies_no_public_ats_found": 466,
        "total_ai_postings": 577,
        "postings_with_full_jd": 420,
    },
    "by_job_family": {
        "JF03 · Applied AI, RAG & Data Science": 350,
        "JF04 · Agents & Autonomous Coding": 70,
        "JF05 · Inference, Serving & AI Platform": 35,
        "JF01 · Frontier Research & Pre-Training": 30,
        "JF11 · Forward-Deployed & AI Solutions/GTM": 28,
        "JF09 · Security, Safety & Model Risk": 19,
        "JF08 · Robotics & Physical AI": 17,
        "JF12 · AI Product, Design & Governance Ops": 12,
        "JF06 · GPU Kernels, Compilers & Training Infra": 6,
        "JF02 · Post-Training, RL & Alignment": 5,
        "JF07 · AI Hardware & Custom Silicon": 3,
        "JF10 · Clinical, Bio & Regulated AI": 2,
    },
    "cloud_ai_stack_mentions": {
        "AWS / Bedrock": 162,
        "RAG / Vector Search": 138,
        "Azure / Azure OpenAI": 133,
        "GCP / Vertex AI": 117,
        "LangChain / LangGraph / MCP": 94,
        "PyTorch": 94,
        "Databricks": 83,
        "TensorFlow / JAX": 72,
        "Kubernetes / Docker": 63,
        "Hugging Face": 36,
        "Anthropic / Claude": 36,
        "OpenAI / GPT": 28,
        "Snowflake": 25,
        "CUDA / Triton Kernels": 22,
        "vLLM / SGLang / TensorRT": 16,
        "Fine-Tuning / LoRA / RLHF": 12,
    },
    "legacy_enterprise_mentions": {
        "Kafka / Spark / Airflow": 45,
        "SharePoint / M365": 28,
        "Salesforce": 14,
        "SAP / S4HANA": 12,
        "Epic / HL7 / FHIR": 12,
        "ServiceNow": 6,
        "SCADA / PLC / OT": 3,
        "Mainframe / COBOL": 1,
    },
    "compliance_mandate_mentions": {
        "GDPR / CCPA / Privacy": 36,
        "FedRAMP / Clearance / CMMC": 23,
        "FDA / 21 CFR Part 11 / GxP": 12,
        "SR 11-7 / Model Risk": 10,
        "SOC 2 / ISO 27001": 10,
        "NIST AI RMF": 8,
        "HIPAA / PHI": 6,
        "EU AI Act": 5,
        "PCI-DSS / SOX": 1,
    },
    "salary_summary": {
        "postings_with_salary": 98,
        "median_midpoint_usd": 168750,
        "p25_midpoint_usd": 137188,
        "p75_midpoint_usd": 211112,
        "by_job_family_median_usd": {
            "JF03 · Applied AI, RAG & Data Science": {"count": 51, "median_usd": 157500},
            "JF04 · Agents & Autonomous Coding": {"count": 10, "median_usd": 131150},
            "JF01 · Frontier Research & Pre-Training": {"count": 10, "median_usd": 164620},
            "JF05 · Inference, Serving & AI Platform": {"count": 8, "median_usd": 228675},
            "JF12 · AI Product, Design & Governance Ops": {"count": 6, "median_usd": 163037},
            "JF09 · Security, Safety & Model Risk": {"count": 4, "median_usd": 144800},
            "JF11 · Forward-Deployed & AI Solutions/GTM": {"count": 3, "median_usd": 222775},
            "JF08 · Robotics & Physical AI": {"count": 3, "median_usd": 202323},
            "JF02 · Post-Training, RL & Alignment": {"count": 2, "median_usd": 201751},
        },
    },
}


def load_fortune1000(all_market: dict[str, Any]) -> tuple[dict[str, Any], str]:
    for cand in F1000_CANDIDATES:
        if cand.is_file():
            return json.loads(cand.read_text(encoding="utf-8")), "live_sibling_file"
    # Merge any summary metrics present in all_market cross_market_reference
    fallback = json.loads(json.dumps(F1000_FALLBACK))
    ref = all_market.get("cross_market_reference", {}).get("fortune_1000_audit", {})
    if ref.get("ai_postings"):
        fallback["coverage"]["total_ai_postings"] = ref["ai_postings"]
    if ref.get("median_midpoint_usd"):
        fallback["salary_summary"]["median_midpoint_usd"] = ref["median_midpoint_usd"]
    return fallback, "embedded_snapshot_fallback"


def build_matcher_catalog() -> list[dict[str, Any]]:
    catalog: list[dict[str, Any]] = []
    for cat, patterns in (
        ("cloud_ai", CLOUD_AI_PATTERNS),
        ("legacy", LEGACY_ENTERPRISE_PATTERNS),
        ("compliance", COMPLIANCE_PATTERNS),
    ):
        weight = CATEGORY_WEIGHTS[cat]
        for name, pat in patterns.items():
            catalog.append({"name": name, "cat": cat, "w": weight, "rx": pat.pattern, "cnt": 0})
    return catalog


def load_postings(db_path: Path, skill_to_idx: dict[str, int]) -> tuple[list[dict[str, Any]], Counter[int]]:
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
        ORDER BY
            CASE WHEN salary_min IS NOT NULL AND salary_max IS NOT NULL THEN 0 ELSE 1 END,
            company_name COLLATE NOCASE ASC,
            title COLLATE NOCASE ASC
        """
    ).fetchall()
    conn.close()
    postings: list[dict[str, Any]] = []
    skill_counts: Counter[int] = Counter()
    for r in rows:
        sal_min = r["salary_min"]
        sal_max = r["salary_max"]
        sal_cur = (r["salary_currency"] or "").strip()
        sal_mid = (int(sal_min) + int(sal_max)) // 2 if sal_min and sal_max else None
        url = (r["url"] or "").strip()
        if not (url.startswith("http://") or url.startswith("https://")):
            url = ""
        title = r["title"] or ""
        desc = r["description_text"] or ""
        tags = extract_all_skill_tags(f"{title}\n{desc}")
        sk_indices = [skill_to_idx[t] for t in tags if t in skill_to_idx]
        for idx in sk_indices:
            skill_counts[idx] += 1
        postings.append(
            {
                "id": r["posting_hash"][:10],
                "s": r["source_name"] or "",
                "c": r["company_name"] or "",
                "t": title,
                "l": r["location"] or "",
                "r": r["region"] or "",
                "w": r["work_mode"] or "",
                "v": r["vertical"] or "",
                "f": r["job_family"] or "",
                "n": r["seniority"] or "",
                "mn": sal_min,
                "mx": sal_max,
                "cu": sal_cur,
                "md": sal_mid,
                "d": (r["posted_at"] or "")[:10],
                "u": url,
                "sk": sk_indices,
            }
        )
    return postings, skill_counts


def build_payload() -> dict[str, Any]:
    all_market = json.loads(ANALYTICS_PATH.read_text(encoding="utf-8"))
    f1000, f1000_mode = load_fortune1000(all_market)
    matcher_catalog = build_matcher_catalog()
    skill_to_idx = {item["name"]: i for i, item in enumerate(matcher_catalog)}
    postings, skill_counts = load_postings(DB_PATH, skill_to_idx)
    for i, item in enumerate(matcher_catalog):
        item["cnt"] = int(skill_counts.get(i, 0))

    am_fam = all_market.get("by_job_family", {})
    f1_fam = f1000.get("by_job_family", {})
    am_total = max(int(all_market.get("coverage", {}).get("deduplicated_ai_postings", 1)), 1)
    f1_total = max(int(f1000.get("coverage", {}).get("total_ai_postings", 1)), 1)

    enriched_profiles = []
    for p in PROFILES_CATALOG:
        fk = p["family_key"]
        am_cnt = int(am_fam.get(fk, 0)) if fk else None
        f1_cnt = int(f1_fam.get(fk, 0)) if fk else None
        enriched_profiles.append(
            {
                **p,
                "am_count": am_cnt,
                "am_pct": round(100.0 * am_cnt / am_total, 1) if am_cnt is not None else None,
                "f1_count": f1_cnt,
                "f1_pct": round(100.0 * f1_cnt / f1_total, 1) if f1_cnt is not None else None,
            }
        )

    startup_ref = all_market.get("cross_market_reference", {}).get("startup_ats_baseline", {})
    trends_data = json.loads(TRENDS_PATH.read_text(encoding="utf-8")) if TRENDS_PATH.is_file() else None
    cooccurrence_data = (
        json.loads(COOCCURRENCE_PATH.read_text(encoding="utf-8")) if COOCCURRENCE_PATH.is_file() else None
    )

    return {
        "built_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "analytics_generated_at": all_market.get("generated_at_utc", ""),
        "f1000_source_mode": f1000_mode,
        "all_market": {
            "coverage": all_market.get("coverage", {}),
            "source_receipts": all_market.get("source_receipts", []),
            "by_source": all_market.get("by_source", {}),
            "by_job_family": am_fam,
            "by_seniority": all_market.get("by_seniority", {}),
            "by_work_mode": all_market.get("by_work_mode", {}),
            "by_region": all_market.get("by_region", {}),
            "by_vertical": all_market.get("by_vertical", {}),
            "cloud_ai_stack_mentions": all_market.get("cloud_ai_stack_mentions", {}),
            "legacy_enterprise_mentions": all_market.get("legacy_enterprise_mentions", {}),
            "compliance_mandate_mentions": all_market.get("compliance_mandate_mentions", {}),
            "salary_summary": all_market.get("salary_summary", {}),
            "top_hiring_companies": all_market.get("top_hiring_companies", [])[:15],
        },
        "fortune_1000": {
            "coverage": f1000.get("coverage", {}),
            "by_job_family": f1_fam,
            "cloud_ai_stack_mentions": f1000.get("cloud_ai_stack_mentions", {}),
            "legacy_enterprise_mentions": f1000.get("legacy_enterprise_mentions", {}),
            "compliance_mandate_mentions": f1000.get("compliance_mandate_mentions", {}),
            "salary_summary": f1000.get("salary_summary", {}),
        },
        "startup_ats": {
            "baseline_postings": startup_ref.get("baseline_postings", 3341),
            "baseline_companies": startup_ref.get("baseline_companies", 389),
            "wave5_live_postings": startup_ref.get("wave5_live_postings", 21328),
            "wave5_boards": startup_ref.get("wave5_boards", 346),
            "expansion_sqlite_sha256": startup_ref.get("expansion_sqlite_sha256", ""),
            "expansion_sqlite_unmodified": startup_ref.get("expansion_sqlite_unmodified", False),
        },
        "profiles": enriched_profiles,
        "postings": postings,
        "matcher_catalog": matcher_catalog,
        "comp_engine": {
            "fortune_1000_reference": FORTUNE_1000_REFERENCE,
            "open_market_family_calibration": OPEN_MARKET_FAMILY_CALIBRATION,
            "seniority_multipliers": SENIORITY_MULTIPLIERS,
            "negotiation_levers": NEGOTIATION_LEVERS_BY_FAMILY,
        },
        "interview_engine": {
            "family_ids": list(TECHNICAL_FAMILY_IDS),
            "bank": INTERVIEW_BANK,
            "seniority_calibration": SENIORITY_CALIBRATION,
            "default_family_stacks": DEFAULT_FAMILY_STACKS,
        },
        "cooccurrence": cooccurrence_data,
        "trends": trends_data,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Signal Desk · 3-Way AI Jobs Census &amp; 17-Profile Master Atlas</title>
<meta name="description" content="Zero-CDN empirical explorer comparing the All-Market AI Jobs Census, Fortune 1000 Live Audit, and Startup ATS Universe across all 17 AI job profiles.">
<link rel="alternate" type="application/atom+xml" title="All-Market AI Jobs Live Feed (Atom 1.0)" href="exports/ai_jobs_feed.xml">
<style>
:root {
  --bg: #f6f4ef;
  --surface: #ffffff;
  --surface-2: #efece4;
  --ink: #16181d;
  --ink-muted: #525966;
  --ink-faint: #78808f;
  --border: #dcd7cc;
  --border-strong: #bfb8a8;
  --accent: #0f4c5c;
  --accent-soft: #e3eff2;
  --accent-2: #b85028;
  --accent-2-soft: #f9eae3;
  --accent-3: #3b5249;
  --accent-3-soft: #e6efe9;
  --ok: #1f6f43;
  --ok-soft: #e4f3ea;
  --warn: #9a3412;
  --warn-soft: #fceae3;
  --shadow: 0 1px 2px rgba(22, 24, 29, 0.05), 0 8px 24px rgba(22, 24, 29, 0.04);
  --radius: 10px;
  --font-serif: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "Times New Roman", serif;
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace;
}

[data-theme="dark"] {
  --bg: #0f1217;
  --surface: #171b22;
  --surface-2: #1f252f;
  --ink: #eceff4;
  --ink-muted: #a6b0bf;
  --ink-faint: #768193;
  --border: #2a313d;
  --border-strong: #3d4656;
  --accent: #56b4c9;
  --accent-soft: #162e36;
  --accent-2: #e3855d;
  --accent-2-soft: #332019;
  --accent-3: #78b79d;
  --accent-3-soft: #1a2d26;
  --ok: #5ec287;
  --ok-soft: #162d20;
  --warn: #f08a65;
  --warn-soft: #351d17;
  --shadow: 0 1px 2px rgba(0, 0, 0, 0.35), 0 10px 28px rgba(0, 0, 0, 0.25);
}

*, *::before, *::after { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 15px;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}

a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }

.wrap { max-width: 1280px; margin: 0 auto; padding: 0 22px; }

/* Top Masthead */
.topbar {
  position: sticky;
  top: 0;
  z-index: 40;
  background: color-mix(in srgb, var(--bg) 90%, transparent);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border);
}
.topbar-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-height: 58px;
  flex-wrap: wrap;
  padding: 8px 0;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 700;
  letter-spacing: -0.01em;
}
.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: var(--accent);
  color: #fff;
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
}
[data-theme="dark"] .brand-mark { color: #0b1216; }
.brand-sub {
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  border-left: 1px solid var(--border-strong);
  padding-left: 10px;
}
.nav-links {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
  font-size: 13px;
  font-weight: 600;
}
.nav-links a { color: var(--ink-muted); }
.nav-links a:hover { color: var(--ink); text-decoration: none; }

.theme-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 1px solid var(--border-strong);
  background: var(--surface);
  color: var(--ink);
  border-radius: 999px;
  padding: 6px 12px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  font-family: var(--font-mono);
}
.theme-btn:hover { border-color: var(--accent); }

/* Hero */
.hero {
  padding: 38px 0 28px;
  border-bottom: 1px solid var(--border);
}
.eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: var(--accent);
  font-weight: 700;
  margin-bottom: 10px;
}
.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--ok);
  display: inline-block;
}
h1 {
  margin: 0 0 12px;
  font-family: var(--font-serif);
  font-size: clamp(28px, 4vw, 44px);
  line-height: 1.12;
  letter-spacing: -0.02em;
  font-weight: 700;
}
.lede {
  margin: 0 0 22px;
  max-width: 78ch;
  color: var(--ink-muted);
  font-size: 16px;
}
.hero-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-muted);
}
.meta-pill {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 4px 11px;
}

/* Sections */
section {
  padding: 34px 0;
  border-bottom: 1px solid var(--border);
}
.sec-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 20px;
}
.sec-kicker {
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: var(--accent);
  font-weight: 700;
  margin-bottom: 4px;
}
h2 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: clamp(22px, 2.6vw, 30px);
  line-height: 1.18;
  letter-spacing: -0.015em;
}
.sec-note {
  margin: 4px 0 0;
  color: var(--ink-muted);
  font-size: 14px;
  max-width: 72ch;
}

/* 3-Way KPI Grid */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}
@media (max-width: 920px) { .kpi-grid { grid-template-columns: 1fr; } }

.kpi-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-top: 3px solid var(--accent);
  border-radius: var(--radius);
  padding: 20px;
  box-shadow: var(--shadow);
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.kpi-card.f1000 { border-top-color: var(--accent-2); }
.kpi-card.startup { border-top-color: var(--accent-3); }

.kpi-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
}
.kpi-title {
  font-weight: 700;
  font-size: 15px;
  letter-spacing: -0.01em;
}
.kpi-tag {
  font-family: var(--font-mono);
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 700;
}
.kpi-card.f1000 .kpi-tag { background: var(--accent-2-soft); color: var(--accent-2); }
.kpi-card.startup .kpi-tag { background: var(--accent-3-soft); color: var(--accent-3); }

.kpi-big {
  font-family: var(--font-serif);
  font-size: 36px;
  font-weight: 700;
  line-height: 1.05;
  font-variant-numeric: tabular-nums;
}
.kpi-big-label {
  font-size: 12px;
  color: var(--ink-muted);
  margin-top: 3px;
}
.kpi-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
}
.stat-item .stat-val {
  font-family: var(--font-mono);
  font-size: 15px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.stat-item .stat-lbl {
  font-size: 11.5px;
  color: var(--ink-muted);
}

/* Open Data Downloads Bar */
.open-data-bar {
  margin-top: 20px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: var(--radius);
  padding: 14px 18px;
  box-shadow: var(--shadow);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
}
.open-data-head {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.open-data-kicker {
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.09em;
  color: var(--accent);
  font-weight: 700;
}
.open-data-title {
  font-weight: 700;
  font-size: 14.5px;
  color: var(--ink);
}
.open-data-sub {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-muted);
}
.open-data-links {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: stretch;
}
.dl-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  background: var(--surface-2);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  color: var(--ink);
  text-decoration: none;
  transition: border-color 0.14s ease, background 0.14s ease;
}
.dl-card:hover {
  border-color: var(--accent);
  background: var(--accent-soft);
  text-decoration: none;
}
.dl-badge {
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 700;
  padding: 3px 7px;
  border-radius: 5px;
  background: var(--accent);
  color: #fff;
  letter-spacing: 0.04em;
}
[data-theme="dark"] .dl-badge { color: #0b1216; }
.dl-badge.json { background: var(--accent-2); }
.dl-badge.rss { background: #b45309; }
[data-theme="dark"] .dl-badge.rss { background: #f59e0b; color: #0b1216; }
.dl-badge.sha { background: var(--accent-3); }
.dl-info {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}
.dl-name {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--ink);
}
.dl-meta {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--ink-muted);
}

/* Controls & Tabs */
.controls {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-bottom: 18px;
}
.seg-group {
  display: inline-flex;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 3px;
  gap: 3px;
  flex-wrap: wrap;
}
.seg-btn {
  border: none;
  background: transparent;
  color: var(--ink-muted);
  padding: 7px 12px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}
.seg-btn.active {
  background: var(--surface);
  color: var(--ink);
  box-shadow: 0 1px 2px rgba(0,0,0,0.08);
}
.input, .select {
  background: var(--surface);
  color: var(--ink);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  padding: 8px 12px;
  font-size: 13.5px;
  font-family: var(--font-sans);
}
.input:focus, .select:focus {
  outline: 2px solid color-mix(in srgb, var(--accent) 35%, transparent);
  border-color: var(--accent);
}
.search-grow { flex: 1 1 240px; min-width: 200px; }

/* 17-Profile Atlas Grid */
.profiles-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
  gap: 16px;
}
.profile-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 18px;
  box-shadow: var(--shadow);
  display: flex;
  flex-direction: column;
  gap: 11px;
  transition: border-color 0.15s ease, transform 0.15s ease;
}
.profile-card:hover {
  border-color: var(--accent);
  transform: translateY(-1px);
}
.profile-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.pid-badge {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  padding: 3px 9px;
  border-radius: 6px;
  background: var(--accent-soft);
  color: var(--accent);
}
.profile-card.non-eng .pid-badge {
  background: var(--accent-2-soft);
  color: var(--accent-2);
}
.track-pill {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-muted);
}
.profile-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 19px;
  line-height: 1.24;
}
.profile-summary {
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-muted);
}
.profile-metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-family: var(--font-mono);
  font-size: 11.5px;
}
.metric-chip {
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 3px 8px;
  color: var(--ink);
}
.stack-list {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.stack-tag {
  font-family: var(--font-mono);
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 4px;
  background: var(--surface-2);
  color: var(--ink-muted);
}
.profile-details {
  border-top: 1px solid var(--border);
  padding-top: 10px;
  font-size: 12.5px;
  color: var(--ink-muted);
}
.profile-details summary {
  cursor: pointer;
  font-weight: 600;
  color: var(--ink);
  user-select: none;
}
.profile-details p { margin: 7px 0 0; }
.profile-details strong { color: var(--ink); }
.profile-foot {
  margin-top: auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--border);
  font-size: 12px;
}
.comp-text {
  font-family: var(--font-mono);
  font-weight: 600;
  color: var(--ink);
  font-size: 11.5px;
}
.jump-btn {
  border: 1px solid var(--border-strong);
  background: var(--surface-2);
  color: var(--ink);
  border-radius: 6px;
  padding: 4px 9px;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}
.jump-btn:hover { border-color: var(--accent); color: var(--accent); }

/* Head-to-Head Track Comparator */
.compare-controls {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  gap: 12px;
  align-items: end;
  margin-bottom: 18px;
}
@media (max-width: 760px) {
  .compare-controls { grid-template-columns: 1fr; }
}
.compare-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.compare-label {
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  font-weight: 700;
}
.compare-label.track-a { color: var(--accent); }
.compare-label.track-b { color: var(--accent-2); }
.compare-select {
  width: 100%;
  font-weight: 600;
}
.compare-table th.col-dim { width: 18%; }
.compare-table th.col-a {
  width: 41%;
  border-top: 3px solid var(--accent);
  color: var(--ink);
  text-transform: none;
  font-size: 13px;
  letter-spacing: 0;
  cursor: default;
}
.compare-table th.col-b {
  width: 41%;
  border-top: 3px solid var(--accent-2);
  color: var(--ink);
  text-transform: none;
  font-size: 13px;
  letter-spacing: 0;
  cursor: default;
}
.compare-dim-cell {
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-muted);
  background: color-mix(in srgb, var(--surface-2) 55%, transparent);
}
.compare-metric-big {
  font-family: var(--font-serif);
  font-size: 22px;
  font-weight: 700;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}
.compare-metric-sub {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
  margin-top: 3px;
}
.compare-emp-chip {
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 4px;
  background: var(--accent-soft);
  color: var(--accent);
  margin: 0 5px 5px 0;
  font-weight: 600;
}
.compare-emp-chip.b {
  background: var(--accent-2-soft);
  color: var(--accent-2);
}

/* Charts Grid */
.charts-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}
@media (max-width: 960px) { .charts-grid { grid-template-columns: 1fr; } }

.panel {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px;
  box-shadow: var(--shadow);
}
.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}
.panel-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 19px;
}
.panel-sub {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-muted);
}

.legend {
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--ink-muted);
  margin-bottom: 12px;
}
.leg-item { display: inline-flex; align-items: center; gap: 6px; }
.leg-swatch { width: 10px; height: 10px; border-radius: 2px; display: inline-block; }

.bar-list { display: flex; flex-direction: column; gap: 10px; }
.bar-row { display: flex; flex-direction: column; gap: 4px; }
.bar-label-line {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  font-size: 12.5px;
}
.bar-name { font-weight: 600; color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.bar-val {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.bar-track {
  height: 9px;
  background: var(--surface-2);
  border-radius: 999px;
  overflow: hidden;
  position: relative;
}
.bar-fill {
  height: 100%;
  border-radius: 999px;
  background: var(--accent);
}
.bar-fill.f1000 { background: var(--accent-2); }
.bar-fill.vert { background: var(--accent-3); }

.dual-tracks { display: flex; flex-direction: column; gap: 3px; }
.bar-track.slim { height: 7px; }

/* Salary SVG Panel */
.salary-svg { width: 100%; height: auto; display: block; }
.mini-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-top: 16px;
}
@media (max-width: 640px) { .mini-grid { grid-template-columns: 1fr; } }
.mini-box {
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px 14px;
}
.mini-box h4 {
  margin: 0 0 8px;
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
}
.kv-row {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  font-size: 12.5px;
  padding: 3px 0;
  border-bottom: 1px dashed var(--border);
}
.kv-row:last-child { border-bottom: none; }
.kv-num { font-family: var(--font-mono); font-weight: 700; font-variant-numeric: tabular-nums; }

/* Longitudinal Velocity & Snapshot History */
.velocity-grid {
  display: grid;
  grid-template-columns: 1.35fr 1fr;
  gap: 18px;
}
@media (max-width: 960px) { .velocity-grid { grid-template-columns: 1fr; } }
.delta-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 18px;
}
@media (max-width: 820px) { .delta-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.delta-tile {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 14px 16px;
  box-shadow: var(--shadow);
}
.delta-lbl {
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
}
.delta-val {
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 700;
  line-height: 1.15;
  margin-top: 4px;
  font-variant-numeric: tabular-nums;
}
.delta-sub {
  font-family: var(--font-mono);
  font-size: 11.5px;
  margin-top: 4px;
  color: var(--ink-muted);
}
.delta-pos { color: var(--ok); font-weight: 700; }
.delta-neg { color: var(--warn); font-weight: 700; }
.delta-flat { color: var(--accent); font-weight: 700; }
.spark-svg { width: 100%; height: auto; display: block; margin-bottom: 12px; }

/* Skill & Resume Matcher */
.matcher-layout {
  display: grid;
  grid-template-columns: 1.05fr 1.25fr;
  gap: 18px;
  align-items: start;
}
@media (max-width: 980px) { .matcher-layout { grid-template-columns: 1fr; } }
.chip-pool {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 10px 0 14px;
}
.skill-chip {
  border: 1px solid var(--border-strong);
  background: var(--surface-2);
  color: var(--ink);
  border-radius: 999px;
  padding: 5px 10px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  transition: background 0.12s ease, border-color 0.12s ease, color 0.12s ease;
}
.skill-chip:hover { border-color: var(--accent); }
.skill-chip.active {
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}
[data-theme="dark"] .skill-chip.active { color: #0b1216; }
.skill-chip .chip-cnt {
  font-family: var(--font-mono);
  font-size: 10.5px;
  opacity: 0.78;
}
.matcher-textarea {
  width: 100%;
  min-height: 92px;
  resize: vertical;
  background: var(--bg);
  color: var(--ink);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  padding: 10px 12px;
  font-family: var(--font-sans);
  font-size: 13.5px;
  line-height: 1.45;
}
.matcher-textarea:focus {
  outline: 2px solid color-mix(in srgb, var(--accent) 35%, transparent);
  border-color: var(--accent);
}
.preset-row {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-bottom: 10px;
}
.preset-btn {
  border: 1px solid var(--border-strong);
  background: var(--surface);
  color: var(--ink-muted);
  border-radius: 6px;
  padding: 4px 9px;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}
.preset-btn:hover { border-color: var(--accent); color: var(--accent); }
.band-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 14px;
}
.band-box {
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px;
}
.band-box.med {
  background: var(--accent-soft);
  border-color: var(--accent);
}
.band-lbl {
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
}
.band-num {
  font-family: var(--font-serif);
  font-size: 22px;
  font-weight: 700;
  margin-top: 2px;
  font-variant-numeric: tabular-nums;
}
.roi-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  padding: 6px 0;
  border-bottom: 1px dashed var(--border);
  font-size: 12.5px;
}
.roi-row:last-child { border-bottom: none; }
.add-skill-btn {
  border: 1px solid var(--border-strong);
  background: var(--surface);
  color: var(--accent);
  border-radius: 5px;
  padding: 2px 7px;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
}
.add-skill-btn:hover { background: var(--accent-soft); border-color: var(--accent); }
.match-pill-ok {
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--ok-soft);
  color: var(--ok);
  margin: 1px 3px 1px 0;
}
.match-pill-miss {
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--warn-soft);
  color: var(--warn);
  margin: 1px 3px 1px 0;
}

/* Offer & Compensation Benchmark Calculator */
.comp-controls {
  display: grid;
  grid-template-columns: 1.5fr 1fr 1fr 1.15fr;
  gap: 12px;
  margin-bottom: 16px;
}
@media (max-width: 960px) { .comp-controls { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 560px) { .comp-controls { grid-template-columns: 1fr; } }
.comp-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.comp-label {
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  font-weight: 700;
}
.comp-grid {
  display: grid;
  grid-template-columns: 1.25fr 1fr;
  gap: 18px;
  align-items: start;
}
@media (max-width: 960px) { .comp-grid { grid-template-columns: 1fr; } }
.pct-meter-wrap {
  margin: 14px 0 10px;
  padding: 14px 14px 12px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 8px;
}
.pct-meter-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.pct-score {
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.pct-track {
  position: relative;
  height: 14px;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--warn-soft) 0%, var(--accent-soft) 50%, var(--ok-soft) 100%);
  border: 1px solid var(--border-strong);
  margin: 10px 0 8px;
}
.pct-fill {
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  border-radius: 999px;
  background: var(--accent);
  opacity: 0.35;
}
.pct-tick {
  position: absolute;
  top: -4px;
  bottom: -4px;
  width: 2px;
  background: var(--border-strong);
}
.pct-pin {
  position: absolute;
  top: 50%;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: var(--accent-2);
  border: 2px solid var(--surface);
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.25);
  transform: translate(-50%, -50%);
}
.pct-scale {
  display: flex;
  justify-content: space-between;
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--ink-muted);
}
.verdict-pill {
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  padding: 4px 10px;
  border-radius: 999px;
  display: inline-block;
}
.verdict-top { background: var(--ok-soft); color: var(--ok); }
.verdict-mid { background: var(--accent-soft); color: var(--accent); }
.verdict-low { background: var(--warn-soft); color: var(--warn); }
.lever-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.lever-card {
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: 8px;
  padding: 10px 12px;
}
.lever-title {
  font-weight: 700;
  font-size: 13.5px;
  color: var(--ink);
  margin-bottom: 3px;
}
.lever-signal {
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--accent);
  background: var(--accent-soft);
  padding: 1px 6px;
  border-radius: 4px;
  margin-bottom: 5px;
}
.lever-rationale {
  font-size: 12.5px;
  color: var(--ink-muted);
  margin: 0;
}

/* Live JD-Backed Interview Simulator */
.interview-controls {
  display: grid;
  grid-template-columns: 1.6fr 1fr auto auto;
  gap: 12px;
  align-items: end;
  margin-bottom: 16px;
}
@media (max-width: 960px) {
  .interview-controls { grid-template-columns: 1fr 1fr; }
}
@media (max-width: 560px) {
  .interview-controls { grid-template-columns: 1fr; }
}
.interview-context-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 18px;
}
@media (max-width: 900px) {
  .interview-context-grid { grid-template-columns: 1fr; }
}
.interview-ctx-box {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 14px 16px;
  box-shadow: var(--shadow);
}
.interview-ctx-lbl {
  font-family: var(--font-mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  font-weight: 700;
  margin-bottom: 8px;
}
.interview-chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.interview-chip {
  font-family: var(--font-mono);
  font-size: 11.5px;
  padding: 3px 8px;
  border-radius: 6px;
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 600;
}
.interview-chip.co {
  background: var(--accent-2-soft);
  color: var(--accent-2);
}
.interview-rounds {
  display: grid;
  grid-template-columns: 1fr;
  gap: 14px;
}
.round-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 4px solid var(--accent);
  border-radius: var(--radius);
  padding: 18px 20px;
  box-shadow: var(--shadow);
}
.round-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.round-badge {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--accent);
  background: var(--accent-soft);
  padding: 3px 8px;
  border-radius: 999px;
}
.round-time {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
  background: var(--surface-2);
  border: 1px solid var(--border);
  padding: 2px 9px;
  border-radius: 999px;
  font-weight: 600;
}
.round-title {
  margin: 6px 0 8px;
  font-family: var(--font-serif);
  font-size: 19px;
  line-height: 1.25;
}
.round-prompt {
  margin: 0 0 12px;
  font-size: 14.5px;
  color: var(--ink);
  line-height: 1.6;
}
.rubric-toggle {
  border-top: 1px dashed var(--border);
  padding-top: 10px;
}
.rubric-toggle summary {
  cursor: pointer;
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--accent);
  user-select: none;
  list-style: none;
}
.rubric-toggle summary::-webkit-details-marker { display: none; }
.rubric-toggle summary::before {
  content: "+ ";
  font-weight: 700;
}
.rubric-toggle[open] summary::before {
  content: "− ";
}
.rubric-body {
  margin-top: 10px;
  display: grid;
  grid-template-columns: 1.6fr 1fr;
  gap: 14px;
}
@media (max-width: 780px) {
  .rubric-body { grid-template-columns: 1fr; }
}
.rubric-signals {
  background: var(--ok-soft);
  border: 1px solid color-mix(in srgb, var(--ok) 25%, var(--border));
  border-radius: 8px;
  padding: 12px 14px;
}
.rubric-signals h4, .rubric-redflag h4 {
  margin: 0 0 6px;
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}
.rubric-signals h4 { color: var(--ok); }
.rubric-signals ul {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  color: var(--ink);
}
.rubric-signals li { margin-bottom: 4px; }
.rubric-redflag {
  background: var(--warn-soft);
  border: 1px solid color-mix(in srgb, var(--warn) 25%, var(--border));
  border-radius: 8px;
  padding: 12px 14px;
}
.rubric-redflag h4 { color: var(--warn); }
.rubric-redflag p {
  margin: 0;
  font-size: 13px;
  color: var(--ink);
}
.btn-primary {
  border: 1px solid var(--accent);
  background: var(--accent);
  color: #fff;
  border-radius: 8px;
  padding: 8px 14px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}
[data-theme="dark"] .btn-primary { color: #0b1216; }
.btn-primary:hover { opacity: 0.92; }

/* Postings Table */
.table-controls {
  display: grid;
  grid-template-columns: 2fr repeat(4, minmax(130px, 1fr)) auto;
  gap: 10px;
  margin-bottom: 14px;
}
@media (max-width: 1024px) {
  .table-controls { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 560px) {
  .table-controls { grid-template-columns: 1fr; }
}
.check-toggle {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  padding: 7px 11px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}
.table-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 10px;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-muted);
}
.table-wrap {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow-x: auto;
  box-shadow: var(--shadow);
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
}
th, td {
  text-align: left;
  padding: 11px 13px;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
}
th {
  background: var(--surface-2);
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  white-space: nowrap;
  cursor: pointer;
  user-select: none;
}
th:hover { color: var(--ink); }
tbody tr:hover { background: color-mix(in srgb, var(--accent-soft) 35%, transparent); }
.co-name { font-weight: 700; color: var(--ink); }
.src-tag {
  display: inline-block;
  margin-top: 3px;
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--ink-faint);
}
.job-link { font-weight: 600; color: var(--accent); }
.fam-code {
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  background: var(--accent-soft);
  color: var(--accent);
  padding: 2px 6px;
  border-radius: 4px;
  display: inline-block;
  margin-bottom: 2px;
}
.sal-cell {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.sal-empty { color: var(--ink-faint); font-weight: 400; }

.pager {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-top: 14px;
  flex-wrap: wrap;
}
.btn {
  border: 1px solid var(--border-strong);
  background: var(--surface);
  color: var(--ink);
  border-radius: 8px;
  padding: 7px 14px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}
.btn:hover:not(:disabled) { border-color: var(--accent); color: var(--accent); }
.btn:disabled { opacity: 0.45; cursor: not-allowed; }

/* Coverage & Negative Evidence Footer */
.receipt-grid {
  display: grid;
  grid-template-columns: 1.5fr 1fr;
  gap: 18px;
}
@media (max-width: 960px) { .receipt-grid { grid-template-columns: 1fr; } }

.status-pill {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 999px;
  display: inline-block;
}
.status-ok { background: var(--ok-soft); color: var(--ok); }
.status-err { background: var(--warn-soft); color: var(--warn); }

/* Stack Co-Occurrence Matrix */
.matrix-layout {
  display: grid;
  grid-template-columns: 1.55fr 1fr;
  gap: 18px;
  align-items: start;
}
@media (max-width: 1080px) { .matrix-layout { grid-template-columns: 1fr; } }

.matrix-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}
.matrix-scroll {
  overflow-x: auto;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--surface);
}
.matrix-table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 2px;
  font-size: 11.5px;
  min-width: 640px;
}
.matrix-table th {
  background: var(--surface-2);
  color: var(--ink-muted);
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 700;
  padding: 6px 5px;
  text-align: center;
  border: none;
  cursor: default;
  white-space: nowrap;
}
.matrix-table th.row-hdr {
  text-align: left;
  padding: 6px 8px;
  color: var(--ink);
  position: sticky;
  left: 0;
  z-index: 2;
  background: var(--surface-2);
  max-width: 155px;
  overflow: hidden;
  text-overflow: ellipsis;
}
.matrix-cell {
  text-align: center;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  padding: 7px 4px;
  border-radius: 4px;
  cursor: pointer;
  border: 1px solid transparent;
  transition: transform 0.08s ease, border-color 0.08s ease;
  user-select: none;
}
.matrix-cell:hover {
  border-color: var(--ink);
  transform: scale(1.04);
  position: relative;
  z-index: 3;
}
.matrix-cell.diag {
  background: var(--surface-2) !important;
  color: var(--ink-muted) !important;
  font-weight: 700;
}
.matrix-cell.pinned {
  outline: 2px solid var(--accent-2);
  outline-offset: -1px;
  position: relative;
  z-index: 4;
}
.matrix-inspector {
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: 8px;
  padding: 12px 14px;
  margin-bottom: 14px;
}
.insp-title {
  font-weight: 700;
  font-size: 13.5px;
  margin-bottom: 6px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.insp-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}
@media (max-width: 640px) { .insp-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.insp-stat {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 7px 9px;
}
.insp-k {
  font-family: var(--font-mono);
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-muted);
}
.insp-v {
  font-family: var(--font-mono);
  font-size: 15px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  margin-top: 2px;
}
.pair-row { cursor: pointer; }
.pair-row:hover td { background: var(--accent-soft); }
.lift-badge {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  display: inline-block;
}
.lift-badge.strong {
  background: var(--accent-2-soft);
  color: var(--accent-2);
}

footer.site-foot {
  padding: 28px 0 44px;
  font-size: 13px;
  color: var(--ink-muted);
}
.sha-code {
  font-family: var(--font-mono);
  font-size: 11px;
  word-break: break-all;
  background: var(--surface-2);
  padding: 2px 6px;
  border-radius: 4px;
}
</style>
</head>
<body>

<header class="topbar">
  <div class="wrap topbar-inner">
    <div class="brand">
      <span class="brand-mark">SD</span>
      <span>Signal Desk</span>
      <span class="brand-sub">AI Jobs Census · 17-Profile Atlas</span>
    </div>
    <nav class="nav-links" aria-label="Sections">
      <a href="#overview">3-Way Census</a>
      <a href="#atlas">17-Profile Atlas</a>
      <a href="#compare">Track Comparator</a>
      <a href="#matcher">Skill Matcher</a>
      <a href="#comp">Offer Benchmark</a>
      <a href="#interview">Interview Simulator</a>
      <a href="#charts">Market Telemetry</a>
      <a href="#stacks-matrix">Stack Matrix</a>
      <a href="#velocity">Velocity &amp; History</a>
      <a href="#postings">Live Postings</a>
      <a href="#coverage">Coverage &amp; Receipts</a>
      <a href="matcher.html">Profile Matcher</a>
      <a href="skills.html">Skills Matrix</a>
      <a href="comp-benchmark.html">Comp Benchmark</a>
      <a href="interviews.html">12-Track Interview Simulator</a>
      <a href="trends.html">Market Trends</a>
      <a href="open-data.html">Open Data</a>
      <a href="cross-census.html">Cross-Census</a>
      <a href="negotiation.html">Negotiation Planner</a>
      <a href="employers.html">Employer Directory</a>
      <a href="digest.html">Market Pulse Digest</a>
      <button id="themeToggle" class="theme-btn" type="button" aria-label="Toggle color theme">Theme: Light</button>
    </nav>
  </div>
</header>

<main class="wrap">
  <section class="hero" id="overview">
    <div class="eyebrow"><span class="dot"></span> Live Empirical Intelligence · Zero External CDNs</div>
    <h1>3-Way AI Jobs Census &amp; 17-Profile Master Atlas</h1>
    <p class="lede">
      Side-by-side telemetry across the company-agnostic All-Market Open Census, the Fortune 1000 Live ATS Audit,
      and the Startup ATS Universe — mapped onto all 17 AI career tracks (12 technical engineering families and 5 executive,
      legal, FinOps, enablement, and cleared public-sector tracks), with every deduplicated live posting searchable below.
    </p>
    <div class="hero-meta" id="heroMeta"></div>

    <div class="kpi-grid" style="margin-top:24px" id="kpiGrid"></div>

    __OPEN_DATA_BAR__
  </section>

  <section id="atlas">
    <div class="sec-head">
      <div>
        <div class="sec-kicker">Part I &amp; II · Unified Taxonomy</div>
        <h2>Interactive 17-Profile Master Atlas</h2>
        <p class="sec-note">
          Filter between the 12 directly measured Technical &amp; Engineering families (<code>JF01</code>–<code>JF12</code>)
          and the 5 Non-Engineering, Executive &amp; Public-Sector tracks (<code>NE01</code>–<code>NE05</code>).
        </p>
      </div>
    </div>

    <div class="controls">
      <div class="seg-group" role="tablist" aria-label="Profile group filter">
        <button class="seg-btn active" type="button" data-group="all">All 17 Profiles</button>
        <button class="seg-btn" type="button" data-group="technical">Technical (JF01–JF12)</button>
        <button class="seg-btn" type="button" data-group="non_engineering">Non-Engineering &amp; Exec (NE01–NE05)</button>
      </div>
      <input id="profileSearch" class="input search-grow" type="search" placeholder="Filter profiles by ID, skill, employer, or compliance term (e.g. vLLM, SR 11-7, MCP, NE05)..." aria-label="Search profiles">
      <span id="profileCount" class="meta-pill" style="font-family:var(--font-mono);font-size:12px">17 / 17 shown</span>
    </div>

    <div class="profiles-grid" id="profilesGrid"></div>
  </section>

  <section id="compare">
    <div class="sec-head">
      <div>
        <div class="sec-kicker">Interactive Head-to-Head Analysis</div>
        <h2>Compare Any 2 AI Career Tracks Head-to-Head</h2>
        <p class="sec-note">
          Select any two of the 17 canonical tracks (<code>JF01</code>–<code>JF12</code> and <code>NE01</code>–<code>NE05</code>)
          to inspect live market share, Fortune 1000 demand, disclosed USD base bands, stacks, hiring employers, and portfolio proof side by side.
        </p>
      </div>
    </div>

    <div class="compare-controls">
      <div class="compare-field">
        <label class="compare-label track-a" for="compareTrackA">Track A</label>
        <select id="compareTrackA" class="select compare-select" aria-label="Select first AI career track"></select>
      </div>
      <button id="compareSwapBtn" class="btn" type="button" title="Swap Track A and Track B">&#8644; Swap</button>
      <div class="compare-field">
        <label class="compare-label track-b" for="compareTrackB">Track B</label>
        <select id="compareTrackB" class="select compare-select" aria-label="Select second AI career track"></select>
      </div>
    </div>

    <div class="table-wrap">
      <table class="compare-table">
        <thead>
          <tr>
            <th class="col-dim" style="cursor:default">Dimension</th>
            <th class="col-a" id="compareHeadA">Track A</th>
            <th class="col-b" id="compareHeadB">Track B</th>
          </tr>
        </thead>
        <tbody id="compareTableBody"></tbody>
      </table>
    </div>
  </section>

  <section id="matcher">
    <div class="sec-head">
      <div>
        <div class="sec-kicker">Client-Side Career Gap &amp; Salary Estimator</div>
        <h2>Skill &amp; Resume Matcher</h2>
        <p class="sec-note">
          Click skill chips or paste resume text to score your profile against all 357 embedded live AI postings
          directly in your browser — zero server calls, zero external scripts.
        </p>
      </div>
      <span id="matcherDetectedCount" class="meta-pill" style="font-family:var(--font-mono);font-size:12px">0 skills active</span>
    </div>

    <div class="matcher-layout">
      <div class="panel">
        <div class="panel-head">
          <h3 class="panel-title">1. Select Skills or Paste Resume</h3>
          <span class="panel-sub">Instant client-side regex match</span>
        </div>
        <div class="preset-row" id="matcherPresets">
          <button class="preset-btn" type="button" data-preset="Python, PyTorch, AWS, RAG, Kubernetes">Preset: Applied AI / RAG</button>
          <button class="preset-btn" type="button" data-preset="Python, TypeScript, Anthropic Claude, LangGraph, MCP, AWS">Preset: Agentic Full-Stack</button>
          <button class="preset-btn" type="button" data-preset="Python, PyTorch, vLLM, CUDA, Kubernetes, AWS">Preset: Inference &amp; GPU Infra</button>
          <button class="preset-btn" type="button" data-preset="Python, Azure OpenAI, Databricks, SOC 2, GDPR, HIPAA">Preset: Regulated Enterprise</button>
          <button class="preset-btn" type="button" data-preset="">Clear all</button>
        </div>
        <textarea id="matcherInput" class="matcher-textarea" placeholder="Paste resume bullets or comma-separated skills (e.g. Python, PyTorch, AWS Bedrock, RAG, Kubernetes, Claude, SOC 2)..." aria-label="Paste resume text or skills"></textarea>
        <div style="margin-top:12px;font-family:var(--font-mono);font-size:11px;text-transform:uppercase;letter-spacing:0.06em;color:var(--ink-muted)">
          Toggle Corpus Skills (ordered by live posting demand)
        </div>
        <div class="chip-pool" id="matcherChipPool"></div>
        <div style="border-top:1px solid var(--border);padding-top:10px;margin-top:6px">
          <div style="font-family:var(--font-mono);font-size:11px;text-transform:uppercase;letter-spacing:0.06em;color:var(--ink-muted);margin-bottom:6px">Active Detected Stack</div>
          <div class="stack-list" id="matcherDetectedTags"></div>
        </div>
      </div>

      <div style="display:flex;flex-direction:column;gap:18px">
        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">2. Estimated USD Base Band &amp; Top Job Families</h3>
            <span class="panel-sub" id="matcherBandSource">Live matched postings</span>
          </div>
          <div class="band-row" id="matcherSalaryBand"></div>
          <div class="bar-list" id="matcherFamilies"></div>
        </div>

        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">3. Highest-ROI Missing Skills</h3>
            <span class="panel-sub">Click + Add to simulate upside</span>
          </div>
          <div id="matcherMissingSkills"></div>
        </div>
      </div>
    </div>

    <div class="panel" style="margin-top:18px">
      <div class="panel-head">
        <h3 class="panel-title">4. Top Matching Live Postings</h3>
        <span class="panel-sub" id="matcherJobsSub">Top 10 by weighted stack overlap</span>
      </div>
      <div class="table-wrap" style="box-shadow:none">
        <table>
          <thead>
            <tr>
              <th>Company</th>
              <th>Role Title</th>
              <th>Family &amp; Region</th>
              <th>Score / Overlap</th>
              <th>Matched &amp; Missing Skills</th>
            </tr>
          </thead>
          <tbody id="matcherJobsTbody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section id="comp">
    <div class="sec-head">
      <div>
        <div class="sec-kicker">Deterministic Offer &amp; Band Calculator</div>
        <h2>Offer &amp; Compensation Benchmark Calculator</h2>
        <p class="sec-note">
          Benchmark any base salary offer against verified Open Market USD disclosures and the Fortune 1000 reference
          corpus (<code>$209,080</code> median; <code>$246,150</code> for <code>JF05</code>). Runs 100% locally in your browser.
        </p>
      </div>
      <span id="compBasisPill" class="meta-pill" style="font-family:var(--font-mono);font-size:12px">Calibrated from corpus</span>
    </div>

    <div class="comp-controls">
      <div class="comp-field">
        <label class="comp-label" for="compFamily">AI Career Track</label>
        <select id="compFamily" class="select" aria-label="Select AI career track"></select>
      </div>
      <div class="comp-field">
        <label class="comp-label" for="compSeniority">Seniority Tier</label>
        <select id="compSeniority" class="select" aria-label="Select seniority tier">
          <option value="Intern / Entry">Intern / Entry (0.72x)</option>
          <option value="Mid / IC">Mid / IC (0.90x)</option>
          <option value="Senior" selected>Senior (1.00x)</option>
          <option value="Staff / Principal / Lead">Staff / Principal / Lead (1.18x)</option>
          <option value="Exec / VP / Director">Exec / VP / Director (1.38x)</option>
        </select>
      </div>
      <div class="comp-field">
        <label class="comp-label" for="compMarket">Market Tier</label>
        <select id="compMarket" class="select" aria-label="Select market tier">
          <option value="Open Market" selected>Open Market</option>
          <option value="Fortune 1000">Fortune 1000</option>
        </select>
      </div>
      <div class="comp-field">
        <label class="comp-label" for="compOffer">Base Offer USD (Optional)</label>
        <input id="compOffer" class="input" type="number" min="30000" max="950000" step="5000" value="220000" placeholder="e.g. 220000" aria-label="Base salary offer in USD">
      </div>
    </div>

    <div class="preset-row" id="compPresets" style="margin-bottom:16px">
      <button class="preset-btn" type="button" data-offer="165000">Offer: $165k</button>
      <button class="preset-btn" type="button" data-offer="220000">Offer: $220k</button>
      <button class="preset-btn" type="button" data-offer="275000">Offer: $275k</button>
      <button class="preset-btn" type="button" data-offer="325000">Offer: $325k</button>
      <button class="preset-btn" type="button" data-offer="">Band Only (No Offer)</button>
    </div>

    <div class="comp-grid">
      <div class="panel">
        <div class="panel-head">
          <h3 class="panel-title">Target USD Base Band &amp; Offer Percentile</h3>
          <span class="panel-sub" id="compTrackMeta">JF09 · Senior · Open Market</span>
        </div>
        <div class="band-row" id="compBandCards"></div>
        <div class="pct-meter-wrap" id="compPercentileBox"></div>
        <p id="compBasisNote" style="margin:8px 0 0;font-size:12px;color:var(--ink-muted)"></p>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h3 class="panel-title">Data-Backed Negotiation Levers</h3>
          <span class="panel-sub">Top 3 stack &amp; compliance signals</span>
        </div>
        <div class="lever-list" id="compLeversList"></div>
      </div>
    </div>

    <div class="panel" style="margin-top:18px">
      <div class="panel-head">
        <h3 class="panel-title">Comparable Live USD-Disclosed Postings</h3>
        <span class="panel-sub" id="compComparablesSub">Up to 6 real USD postings</span>
      </div>
      <div class="table-wrap" style="box-shadow:none">
        <table>
          <thead>
            <tr>
              <th>Company</th>
              <th>Role Title</th>
              <th>Track &amp; Seniority</th>
              <th>Match Basis</th>
              <th>Disclosed USD Range</th>
            </tr>
          </thead>
          <tbody id="compComparablesTbody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section id="interview">
    <div class="sec-head">
      <div>
        <div class="sec-kicker">Deterministic Mock Loop Generator</div>
        <h2>Live JD-Backed Interview Simulator &amp; Question Pack</h2>
        <p class="sec-note">
          Select any technical career track (<code>JF01</code>–<code>JF12</code>) and seniority tier to generate a tailored
          5-round interview loop anchored to the track's live observed stacks and hiring employers in SQLite. Runs 100% locally.
        </p>
      </div>
      <span id="interviewDurationPill" class="meta-pill" style="font-family:var(--font-mono);font-size:12px">5 Rounds · 225 min</span>
    </div>

    <div class="interview-controls">
      <div class="comp-field">
        <label class="comp-label" for="interviewFamily">Technical Track (JF01–JF12)</label>
        <select id="interviewFamily" class="select" aria-label="Select technical track for interview pack"></select>
      </div>
      <div class="comp-field">
        <label class="comp-label" for="interviewSeniority">Seniority Tier</label>
        <select id="interviewSeniority" class="select" aria-label="Select seniority tier for interview pack">
          <option value="Intern / Entry">Intern / Entry</option>
          <option value="Mid / IC">Mid / IC</option>
          <option value="Senior" selected>Senior</option>
          <option value="Staff / Principal / Lead">Staff / Principal / Lead</option>
          <option value="Exec / VP / Director">Exec / VP / Director</option>
        </select>
      </div>
      <button id="toggleAllRubrics" class="btn" type="button">Expand All Rubrics</button>
      <button id="downloadInterviewMd" class="btn-primary" type="button">Download Interview Pack (.md)</button>
      <a class="btn" href="interviews.html">Open Standalone 12-Track Simulator &rarr;</a>
    </div>

    <div class="interview-context-grid" id="interviewContextGrid"></div>
    <div class="interview-rounds" id="interviewRounds"></div>
  </section>

  <section id="charts">
    <div class="sec-head">
      <div>
        <div class="sec-kicker">Empirical Telemetry</div>
        <h2>Families, Stacks, Verticals &amp; Disclosed USD Compensation</h2>
        <p class="sec-note">
          Pure CSS and inline SVG charts generated deterministically from verified SQLite receipts and analytics JSON.
        </p>
      </div>
    </div>

    <div class="charts-grid">
      <div class="panel">
        <div class="panel-head">
          <h3 class="panel-title">Job Families Share: Open Market vs. Fortune 1000</h3>
          <span class="panel-sub">% of AI postings</span>
        </div>
        <div class="legend">
          <span class="leg-item"><span class="leg-swatch" style="background:var(--accent)"></span>All-Market Open Census</span>
          <span class="leg-item"><span class="leg-swatch" style="background:var(--accent-2)"></span>Fortune 1000 Live Audit</span>
        </div>
        <div class="bar-list" id="familyChart"></div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h3 class="panel-title">Cloud &amp; AI Stack Mentions</h3>
          <span class="panel-sub">Toggle corpus view</span>
        </div>
        <div class="seg-group" style="margin-bottom:14px" id="stackSwitch">
          <button class="seg-btn active" type="button" data-corpus="all_market">All-Market Open Census</button>
          <button class="seg-btn" type="button" data-corpus="fortune_1000">Fortune 1000 Live Audit</button>
        </div>
        <div class="bar-list" id="stackChart"></div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h3 class="panel-title">All-Market Industry Verticals</h3>
          <span class="panel-sub">Deduplicated AI postings</span>
        </div>
        <div class="bar-list" id="verticalChart"></div>
        <div class="mini-grid" id="enterpriseGovernanceBoxes"></div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h3 class="panel-title">Disclosed USD Base Salary Midpoints</h3>
          <span class="panel-sub">P25 · Median · P75 (USD)</span>
        </div>
        <div id="salarySvgWrap"></div>
        <div class="mini-grid" id="salaryFamilyBoxes"></div>
      </div>
    </div>
  </section>

  <section id="stacks-matrix">
    <div class="sec-head">
      <div>
        <div class="sec-kicker">Empirical Stack Architecture · Co-Occurrence &amp; Lift</div>
        <h2>Stack Co-Occurrence Matrix &amp; Top Skill Pairings</h2>
        <p class="sec-note">
          Hover or click any cell to inspect exact co-mentions, directional conditional probability
          <code>P(col | row)</code>, and statistical lift across the live deduplicated AI postings corpus.
        </p>
      </div>
      <span id="matrixCoveragePill" class="meta-pill" style="font-family:var(--font-mono);font-size:12px">12 &times; 12 top skills</span>
    </div>

    <div class="matrix-layout">
      <div class="panel">
        <div class="matrix-toolbar">
          <div>
            <h3 class="panel-title" style="margin:0">Interactive N &times; N Skill Co-Occurrence Heatmap</h3>
            <span class="panel-sub">Rows = given skill A · Columns = paired skill B</span>
          </div>
          <div class="seg-group" id="matrixMetricSwitch" role="tablist" aria-label="Matrix display metric">
            <button class="seg-btn active" type="button" data-metric="cond">P(col | row) %</button>
            <button class="seg-btn" type="button" data-metric="count">Co-Mentions</button>
            <button class="seg-btn" type="button" data-metric="lift">Lift (x)</button>
          </div>
        </div>

        <div class="matrix-inspector" id="matrixInspector" aria-live="polite"></div>

        <div class="matrix-scroll">
          <table class="matrix-table" id="matrixTable" aria-label="Skill co-occurrence heatmap"></table>
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h3 class="panel-title">Top 10 Strongest Skill Pairings</h3>
          <span class="panel-sub">Click any pair to pin in matrix</span>
        </div>
        <div class="table-wrap" style="box-shadow:none">
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Skill Pair (A + B)</th>
                <th>Co-Mentions</th>
                <th>P(B | A)</th>
                <th>P(A | B)</th>
                <th>Lift</th>
              </tr>
            </thead>
            <tbody id="topPairsTbody"></tbody>
          </table>
        </div>
      </div>
    </div>
  </section>

  <section id="velocity">
    <div class="sec-head">
      <div>
        <div class="sec-kicker">Longitudinal Time-Series Tracker</div>
        <h2>Longitudinal Market Velocity &amp; Snapshot History</h2>
        <p class="sec-note">
          Weekly dated snapshots archived under <code>data/history/YYYY-MM-DD.json</code> with deterministic
          week-over-week deltas computed automatically on every Monday cron refresh.
        </p>
      </div>
      <div id="velocityBadges" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center"></div>
    </div>

    <div class="delta-grid" id="velocityDeltaGrid"></div>

    <div class="velocity-grid">
      <div class="panel">
        <div class="panel-head">
          <h3 class="panel-title">Recorded Snapshot Series</h3>
          <span class="panel-sub" id="velocityScheduleSub">Every Monday at 14:00 UTC</span>
        </div>
        <div id="velocitySparkWrap"></div>
        <div class="table-wrap" style="box-shadow:none">
          <table>
            <thead>
              <tr>
                <th>Snapshot Date</th>
                <th>AI Postings</th>
                <th>Unique Employers</th>
                <th>Median USD</th>
                <th>Top Stacks</th>
              </tr>
            </thead>
            <tbody id="velocityHistoryTbody"></tbody>
          </table>
        </div>
      </div>

      <div class="panel" id="velocityMoversPanel"></div>
    </div>
  </section>

  <section id="postings">
    <div class="sec-head">
      <div>
        <div class="sec-kicker">Verified Corpus Explorer</div>
        <h2>Live Searchable AI Postings</h2>
        <p class="sec-note">
          Every deduplicated live AI role captured in <code>data/all_market_ai_jobs.sqlite</code> with direct source links.
        </p>
      </div>
    </div>

    <div class="table-controls">
      <input id="jobSearch" class="input" type="search" placeholder="Search company, title, location, or source..." aria-label="Search live postings">
      <select id="filterFamily" class="select" aria-label="Filter by job family"><option value="">All Job Families</option></select>
      <select id="filterVertical" class="select" aria-label="Filter by vertical"><option value="">All Verticals</option></select>
      <select id="filterRegion" class="select" aria-label="Filter by region"><option value="">All Regions</option></select>
      <select id="filterWorkMode" class="select" aria-label="Filter by work mode"><option value="">All Work Modes</option></select>
      <label class="check-toggle"><input id="filterSalaryOnly" type="checkbox"> Salary only</label>
    </div>

    <div class="table-meta">
      <span id="tableCount">Loading postings...</span>
      <button id="resetFilters" class="btn" type="button" style="padding:4px 10px;font-size:12px">Reset filters</button>
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th data-sort="c">Company / Source</th>
            <th data-sort="t">Role Title</th>
            <th data-sort="f">Job Family</th>
            <th data-sort="v">Vertical</th>
            <th data-sort="r">Region &amp; Mode</th>
            <th data-sort="md">Disclosed Salary</th>
          </tr>
        </thead>
        <tbody id="jobsTbody"></tbody>
      </table>
    </div>

    <div class="pager">
      <span id="pagerInfo" class="panel-sub"></span>
      <div style="display:flex;gap:8px">
        <button id="prevPage" class="btn" type="button">Previous</button>
        <button id="nextPage" class="btn" type="button">Next</button>
      </div>
    </div>
  </section>

  <section id="coverage">
    <div class="sec-head">
      <div>
        <div class="sec-kicker">Auditability &amp; Methodological Honesty</div>
        <h2>Coverage Receipts &amp; Negative Evidence</h2>
        <p class="sec-note">
          Every source probed is logged verbatim — including HTTP 403 anti-bot blocks, unsupported enterprise ATS platforms,
          and verified zero-AI-role companies. No blocked source is silently omitted.
        </p>
      </div>
    </div>

    <div class="receipt-grid">
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Public Source API</th>
              <th>Status</th>
              <th>Scanned</th>
              <th>AI Matched</th>
              <th>Full JDs</th>
              <th>Latency</th>
            </tr>
          </thead>
          <tbody id="receiptsTbody"></tbody>
        </table>
      </div>

      <div class="panel" id="negativeEvidencePanel"></div>
    </div>
  </section>
</main>

<footer class="wrap site-foot">
  <div style="display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap;align-items:center">
    <div>
      <strong>All-Market AI Jobs Census</strong> · Self-contained static HTML (zero external scripts, stylesheets, or font CDNs).
    </div>
    <div id="footerBuildInfo" style="font-family:var(--font-mono);font-size:11.5px"></div>
  </div>
</footer>

<script id="atlas-data" type="application/json">__ATLAS_JSON__</script>
<script>
(function () {
  "use strict";

  const DATA = JSON.parse(document.getElementById("atlas-data").textContent);

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtNum(n) {
    return n == null ? "—" : Number(n).toLocaleString("en-US");
  }

  function fmtUsd(n) {
    return n == null ? "—" : "$" + Number(n).toLocaleString("en-US");
  }

  // Theme toggle
  const root = document.documentElement;
  const themeBtn = document.getElementById("themeToggle");
  function applyTheme(t) {
    root.setAttribute("data-theme", t);
    themeBtn.textContent = t === "dark" ? "Theme: Dark" : "Theme: Light";
    try { localStorage.setItem("signal_desk_theme", t); } catch (_) {}
  }
  const savedTheme = (function () {
    try { return localStorage.getItem("signal_desk_theme"); } catch (_) { return null; }
  })();
  if (savedTheme === "dark" || savedTheme === "light") {
    applyTheme(savedTheme);
  }
  themeBtn.addEventListener("click", function () {
    applyTheme(root.getAttribute("data-theme") === "dark" ? "light" : "dark");
  });

  // Hero meta & 3-Way KPI Cards
  const amCov = DATA.all_market.coverage;
  const amSal = DATA.all_market.salary_summary;
  const f1Cov = DATA.fortune_1000.coverage;
  const f1Sal = DATA.fortune_1000.salary_summary;
  const st = DATA.startup_ats;

  document.getElementById("heroMeta").innerHTML = [
    '<span class="meta-pill">Built: ' + esc(DATA.built_at_utc) + '</span>',
    '<span class="meta-pill">Open Census: ' + fmtNum(amCov.deduplicated_ai_postings) + ' live AI roles</span>',
    '<span class="meta-pill">Fortune 1000: ' + fmtNum(f1Cov.total_companies_audited) + ' audited</span>',
    '<span class="meta-pill">Startup ATS: ' + fmtNum(st.wave5_live_postings) + ' Wave 5 roles</span>',
    '<span class="meta-pill">17 Canonical Profiles (JF01–JF12 · NE01–NE05)</span>'
  ].join("");

  document.getElementById("kpiGrid").innerHTML = [
    '<article class="kpi-card">',
      '<div class="kpi-header"><span class="kpi-title">All-Market Open Census</span><span class="kpi-tag">8 Public APIs</span></div>',
      '<div><div class="kpi-big">' + fmtNum(amCov.deduplicated_ai_postings) + '</div><div class="kpi-big-label">Deduplicated live AI postings (100% full JDs)</div></div>',
      '<div class="kpi-stats">',
        '<div class="stat-item"><div class="stat-val">' + fmtNum(amCov.unique_companies_hiring_ai) + '</div><div class="stat-lbl">Unique employers</div></div>',
        '<div class="stat-item"><div class="stat-val">' + esc(amCov.long_tail_company_share_pct) + '%</div><div class="stat-lbl">Single-role long tail</div></div>',
        '<div class="stat-item"><div class="stat-val">' + fmtUsd(amSal.median_midpoint_usd) + '</div><div class="stat-lbl">Median USD base (n=' + fmtNum(amSal.usd_postings_with_salary) + ')</div></div>',
        '<div class="stat-item"><div class="stat-val">' + fmtNum(amCov.raw_items_scanned) + '</div><div class="stat-lbl">Raw live jobs scanned</div></div>',
      '</div>',
    '</article>',

    '<article class="kpi-card f1000">',
      '<div class="kpi-header"><span class="kpi-title">Fortune 1000 Live Audit</span><span class="kpi-tag">Enterprise ATS</span></div>',
      '<div><div class="kpi-big">' + fmtNum(f1Cov.total_ai_postings) + '</div><div class="kpi-big-label">Live AI postings across ' + fmtNum(f1Cov.companies_with_verified_public_ats) + ' verified public ATS boards</div></div>',
      '<div class="kpi-stats">',
        '<div class="stat-item"><div class="stat-val">' + fmtNum(f1Cov.total_companies_audited) + '</div><div class="stat-lbl">F1000 companies audited</div></div>',
        '<div class="stat-item"><div class="stat-val">' + fmtNum(f1Cov.companies_with_ai_postings) + ' / ' + fmtNum(f1Cov.companies_zero_ai_roles) + '</div><div class="stat-lbl">Hiring AI / Verified 0 AI</div></div>',
        '<div class="stat-item"><div class="stat-val">' + fmtUsd(f1Sal.median_midpoint_usd) + '</div><div class="stat-lbl">Median USD base (n=' + fmtNum(f1Sal.postings_with_salary) + ')</div></div>',
        '<div class="stat-item"><div class="stat-val">' + fmtNum(f1Cov.postings_with_full_jd) + '</div><div class="stat-lbl">Postings with full JD</div></div>',
      '</div>',
    '</article>',

    '<article class="kpi-card startup">',
      '<div class="kpi-header"><span class="kpi-title">Startup ATS Universe</span><span class="kpi-tag">Ashby · GH · Lever</span></div>',
      '<div><div class="kpi-big">' + fmtNum(st.wave5_live_postings) + '</div><div class="kpi-big-label">Wave 5 live ATS postings across ' + fmtNum(st.wave5_boards) + ' boards</div></div>',
      '<div class="kpi-stats">',
        '<div class="stat-item"><div class="stat-val">' + fmtNum(st.baseline_postings) + '</div><div class="stat-lbl">Baseline canonical roles</div></div>',
        '<div class="stat-item"><div class="stat-val">' + fmtNum(st.baseline_companies) + '</div><div class="stat-lbl">Baseline startup boards</div></div>',
        '<div class="stat-item"><div class="stat-val">' + (st.expansion_sqlite_unmodified ? "Verified" : "Baseline") + '</div><div class="stat-lbl">SHA-256 DB integrity</div></div>',
        '<div class="stat-item"><div class="stat-val">17 Tracks</div><div class="stat-lbl">Unified career taxonomy</div></div>',
      '</div>',
    '</article>'
  ].join("");

  // 17-Profile Atlas
  let activeProfileGroup = "all";
  let profileQuery = "";

  function renderProfiles() {
    const q = profileQuery.trim().toLowerCase();
    const filtered = DATA.profiles.filter(function (p) {
      if (activeProfileGroup !== "all" && p.group !== activeProfileGroup) return false;
      if (!q) return true;
      const hay = [
        p.id, p.title, p.summary, p.market_split, p.employers,
        p.comp, p.interview, p.portfolio, (p.stack || []).join(" ")
      ].join(" ").toLowerCase();
      return hay.indexOf(q) !== -1;
    });

    document.getElementById("profileCount").textContent = filtered.length + " / " + DATA.profiles.length + " shown";
    const grid = document.getElementById("profilesGrid");
    if (!filtered.length) {
      grid.innerHTML = '<div class="panel" style="grid-column:1/-1;color:var(--ink-muted)">No profiles match that filter.</div>';
      return;
    }

    grid.innerHTML = filtered.map(function (p) {
      const isTech = p.group === "technical";
      const metricsHtml = isTech
        ? '<span class="metric-chip">Open Market: ' + fmtNum(p.am_count) + ' (' + esc(p.am_pct) + '%)</span>' +
          '<span class="metric-chip">Fortune 1000: ' + fmtNum(p.f1_count) + ' (' + esc(p.f1_pct) + '%)</span>'
        : '<span class="metric-chip">Executive / Governance / Public Track</span>';

      const jumpHtml = (isTech && p.am_count > 0)
        ? '<button class="jump-btn" type="button" data-jump-family="' + esc(p.family_key) + '">View ' + fmtNum(p.am_count) + ' live jobs &rarr;</button>'
        : '<span class="track-pill">' + (isTech ? "0 open-market rows" : "Non-ATS / Exec") + '</span>';

      return [
        '<article class="profile-card ' + (isTech ? "" : "non-eng") + '" id="profile-' + esc(p.id) + '">',
          '<div class="profile-top">',
            '<span class="pid-badge">' + esc(p.id) + '</span>',
            '<span class="track-pill">' + (isTech ? "Technical Engineering" : "Non-Engineering / Exec") + '</span>',
          '</div>',
          '<h3 class="profile-title">' + esc(p.title) + '</h3>',
          '<p class="profile-summary">' + esc(p.summary) + '</p>',
          '<div class="profile-metrics">' + metricsHtml + '</div>',
          '<div class="stack-list">' + p.stack.map(function (s) { return '<span class="stack-tag">' + esc(s) + '</span>'; }).join("") + '</div>',
          '<details class="profile-details">',
            '<summary>Market split, employers, interview &amp; proof</summary>',
            '<p><strong>Market Split:</strong> ' + esc(p.market_split) + '</p>',
            '<p><strong>Employers / Titles:</strong> ' + esc(p.employers) + '</p>',
            '<p><strong>Interview Loop:</strong> ' + esc(p.interview) + '</p>',
            '<p><strong>Portfolio Proof:</strong> ' + esc(p.portfolio) + '</p>',
          '</details>',
          '<div class="profile-foot">',
            '<span class="comp-text">' + esc(p.comp) + '</span>',
            jumpHtml,
          '</div>',
        '</article>'
      ].join("");
    }).join("");
  }

  document.querySelectorAll("[data-group]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.querySelectorAll("[data-group]").forEach(function (b) { b.classList.remove("active"); });
      btn.classList.add("active");
      activeProfileGroup = btn.getAttribute("data-group");
      renderProfiles();
    });
  });

  document.getElementById("profileSearch").addEventListener("input", function (e) {
    profileQuery = e.target.value;
    renderProfiles();
  });

  document.getElementById("profilesGrid").addEventListener("click", function (e) {
    const btn = e.target.closest("[data-jump-family]");
    if (!btn) return;
    const fam = btn.getAttribute("data-jump-family");
    document.getElementById("filterFamily").value = fam;
    currentPage = 1;
    renderJobsTable();
    document.getElementById("postings").scrollIntoView({ behavior: "smooth" });
  });

  renderProfiles();

  // Interactive Head-to-Head Track Comparator (all 17 tracks)
  (function initTrackComparator() {
    const selA = document.getElementById("compareTrackA");
    const selB = document.getElementById("compareTrackB");
    const swapBtn = document.getElementById("compareSwapBtn");
    const headA = document.getElementById("compareHeadA");
    const headB = document.getElementById("compareHeadB");
    const tbody = document.getElementById("compareTableBody");
    const profiles = DATA.profiles || [];
    const postings = DATA.postings || [];
    const amFamMed = (DATA.all_market.salary_summary && DATA.all_market.salary_summary.by_job_family_median_usd) || {};
    const f1FamMed = (DATA.fortune_1000.salary_summary && DATA.fortune_1000.salary_summary.by_job_family_median_usd) || {};

    profiles.forEach(function (p) {
      const label = p.id + " · " + p.title;
      const optA = document.createElement("option");
      optA.value = p.id;
      optA.textContent = label;
      selA.appendChild(optA);

      const optB = document.createElement("option");
      optB.value = p.id;
      optB.textContent = label;
      selB.appendChild(optB);
    });

    selA.value = "JF09";
    selB.value = "JF05";

    function liveEmployersFor(p) {
      if (!p.family_key) return [];
      const counts = {};
      postings.forEach(function (row) {
        if (row.f === p.family_key && row.c) {
          counts[row.c] = (counts[row.c] || 0) + 1;
        }
      });
      return Object.entries(counts)
        .sort(function (a, b) { return (b[1] - a[1]) || a[0].localeCompare(b[0]); })
        .slice(0, 6);
    }

    function renderShareCell(p, kind) {
      const isTech = p.group === "technical";
      if (!isTech) {
        return '<div class="compare-metric-big">Non-ATS Track</div>' +
          '<div class="compare-metric-sub">Executive / Governance / Public-Sector track</div>';
      }
      const cnt = kind === "am" ? p.am_count : p.f1_count;
      const pct = kind === "am" ? p.am_pct : p.f1_pct;
      return '<div class="compare-metric-big">' + esc(pct) + '%</div>' +
        '<div class="compare-metric-sub">' + fmtNum(cnt) + ' live ' + (kind === "am" ? "open-market" : "Fortune 1000") + ' postings</div>';
    }

    function renderSalaryCell(p) {
      const lines = [];
      const amInfo = p.family_key ? amFamMed[p.family_key] : null;
      const f1Info = p.family_key ? f1FamMed[p.family_key] : null;
      if (amInfo && amInfo.median_usd) {
        lines.push('<span class="metric-chip">Open Market Median: ' + fmtUsd(amInfo.median_usd) + ' (n=' + fmtNum(amInfo.count) + ')</span>');
      }
      if (f1Info && f1Info.median_usd) {
        lines.push('<span class="metric-chip">Fortune 1000 Median: ' + fmtUsd(f1Info.median_usd) + ' (n=' + fmtNum(f1Info.count) + ')</span>');
      }
      const chipsHtml = lines.length ? '<div class="profile-metrics" style="margin-bottom:6px">' + lines.join("") + '</div>' : '';
      return chipsHtml + '<div style="font-size:13px;color:var(--ink)">' + esc(p.comp) + '</div>';
    }

    function renderEmployersCell(p, cls) {
      const live = liveEmployersFor(p);
      const liveHtml = live.length
        ? '<div style="margin-bottom:6px">' + live.map(function (kv) {
            return '<span class="compare-emp-chip' + (cls ? " " + cls : "") + '">' + esc(kv[0]) + ' (' + fmtNum(kv[1]) + ')</span>';
          }).join("") + '</div>'
        : '';
      return liveHtml + '<div style="font-size:12.5px;color:var(--ink-muted)"><strong>Reference employers:</strong> ' + esc(p.employers) + '</div>';
    }

    function renderCompare() {
      const pA = profiles.find(function (p) { return p.id === selA.value; }) || profiles[0];
      const pB = profiles.find(function (p) { return p.id === selB.value; }) || profiles[1];
      if (!pA || !pB) return;

      headA.innerHTML = '<span class="pid-badge" style="margin-right:6px">' + esc(pA.id) + '</span>' + esc(pA.title);
      headB.innerHTML = '<span class="pid-badge" style="background:var(--accent-2-soft);color:var(--accent-2);margin-right:6px">' + esc(pB.id) + '</span>' + esc(pB.title);

      const rows = [
        {
          dim: "Open-Market Share",
          a: renderShareCell(pA, "am"),
          b: renderShareCell(pB, "am")
        },
        {
          dim: "Fortune 1000 Share",
          a: renderShareCell(pA, "f1"),
          b: renderShareCell(pB, "f1")
        },
        {
          dim: "Disclosed USD Base Band",
          a: renderSalaryCell(pA),
          b: renderSalaryCell(pB)
        },
        {
          dim: "Dominant Stacks",
          a: '<div class="stack-list">' + (pA.stack || []).map(function (s) { return '<span class="stack-tag">' + esc(s) + '</span>'; }).join("") + '</div>',
          b: '<div class="stack-list">' + (pB.stack || []).map(function (s) { return '<span class="stack-tag">' + esc(s) + '</span>'; }).join("") + '</div>'
        },
        {
          dim: "Live Hiring Employers",
          a: renderEmployersCell(pA, ""),
          b: renderEmployersCell(pB, "b")
        },
        {
          dim: "Primary Portfolio Proof",
          a: '<div>' + esc(pA.portfolio) + '</div><div class="compare-metric-sub" style="margin-top:6px"><strong>Interview focus:</strong> ' + esc(pA.interview) + '</div>',
          b: '<div>' + esc(pB.portfolio) + '</div><div class="compare-metric-sub" style="margin-top:6px"><strong>Interview focus:</strong> ' + esc(pB.interview) + '</div>'
        }
      ];

      tbody.innerHTML = rows.map(function (r) {
        return '<tr>' +
          '<td class="compare-dim-cell">' + esc(r.dim) + '</td>' +
          '<td>' + r.a + '</td>' +
          '<td>' + r.b + '</td>' +
        '</tr>';
      }).join("");
    }

    selA.addEventListener("change", renderCompare);
    selB.addEventListener("change", renderCompare);
    swapBtn.addEventListener("click", function () {
      const tmp = selA.value;
      selA.value = selB.value;
      selB.value = tmp;
      renderCompare();
    });
    renderCompare();
  })();

  // Interactive Skill & Resume Matcher (client-side over all embedded postings)
  (function initSkillMatcher() {
    const CATALOG = (DATA.matcher_catalog || []).map(function (item, idx) {
      return {
        idx: idx,
        name: item.name,
        cat: item.cat,
        w: item.w || 1.0,
        cnt: item.cnt || 0,
        re: new RegExp(item.rx, "i")
      };
    });
    const BY_DEMAND = CATALOG.slice().sort(function (a, b) {
      return (b.cnt - a.cnt) || a.name.localeCompare(b.name);
    });
    const POSTINGS_LIST = DATA.postings || [];
    const FAM_MEDIANS = (DATA.all_market.salary_summary && DATA.all_market.salary_summary.by_job_family_median_usd) || {};
    const CORPUS_MEDIAN = DATA.all_market.salary_summary ? DATA.all_market.salary_summary.median_midpoint_usd : null;

    const selectedChips = new Set();
    const inputEl = document.getElementById("matcherInput");
    const poolEl = document.getElementById("matcherChipPool");

    // Pre-populate a representative default stack so visitors see live results immediately
    ["Python", "PyTorch", "AWS / Bedrock", "RAG / Vector Search", "Kubernetes / Docker"].forEach(function (nm) {
      const hit = CATALOG.find(function (c) { return c.name === nm; });
      if (hit) selectedChips.add(hit.idx);
    });

    function renderChips(activeSet) {
      poolEl.innerHTML = BY_DEMAND.map(function (c) {
        const isActive = activeSet.has(c.idx);
        return '<button type="button" class="skill-chip' + (isActive ? " active" : "") + '" data-skill-idx="' + c.idx + '">' +
          esc(c.name) + ' <span class="chip-cnt">' + fmtNum(c.cnt) + '</span></button>';
      }).join("");
    }

    function quantileSorted(sorted, q) {
      if (!sorted.length) return null;
      if (sorted.length === 1) return sorted[0];
      const pos = (sorted.length - 1) * q;
      const base = Math.floor(pos);
      const rest = pos - base;
      if (sorted[base + 1] !== undefined) {
        return Math.round(sorted[base] + rest * (sorted[base + 1] - sorted[base]));
      }
      return Math.round(sorted[base]);
    }

    function computeAndRender() {
      const rawText = inputEl.value || "";
      const activeSet = new Set(selectedChips);
      if (rawText.trim()) {
        CATALOG.forEach(function (c) {
          if (c.re.test(rawText)) activeSet.add(c.idx);
        });
      }

      renderChips(activeSet);

      const detectedList = Array.from(activeSet).map(function (i) { return CATALOG[i].name; }).sort();
      document.getElementById("matcherDetectedCount").textContent = detectedList.length + " skills active";
      document.getElementById("matcherDetectedTags").innerHTML = detectedList.length
        ? detectedList.map(function (s) { return '<span class="match-pill-ok">' + esc(s) + '</span>'; }).join("")
        : '<span style="font-size:12.5px;color:var(--ink-muted)">Select chips above or paste resume text to begin matching.</span>';

      const candCount = Math.max(activeSet.size, 1);
      const famScores = {};
      const famUsd = {};
      const matchedUsd = [];
      const scored = [];

      POSTINGS_LIST.forEach(function (p) {
        const pSkills = p.sk || [];
        const matched = [];
        const missing = [];
        let matchedW = 0;
        let totalW = 0;

        pSkills.forEach(function (idx) {
          const w = CATALOG[idx] ? CATALOG[idx].w : 1.0;
          totalW += w;
          if (activeSet.has(idx)) {
            matched.push(idx);
            matchedW += w;
          } else {
            missing.push(idx);
          }
        });

        let overlapPct = 0;
        let matchScore = 0;
        if (pSkills.length && matched.length) {
          overlapPct = Math.round((1000 * matched.length) / pSkills.length) / 10;
          const weightedOverlap = totalW > 0 ? matchedW / totalW : 0;
          const candCov = matched.length / candCount;
          matchScore = Math.round(1000 * (0.55 * weightedOverlap + 0.45 * candCov)) / 10;
        }

        const fam = p.f || "JF03 · Applied AI, RAG & Data Science";
        if (!famScores[fam]) famScores[fam] = [];
        famScores[fam].push(matchScore);

        const isUsd = p.md && (!p.cu || p.cu.toUpperCase() === "USD");
        if (isUsd) {
          if (!famUsd[fam]) famUsd[fam] = [];
          famUsd[fam].push(p.md);
          if (matchScore > 0) matchedUsd.push(p.md);
        }

        scored.push({
          p: p,
          matched: matched,
          missing: missing,
          overlapPct: overlapPct,
          matchScore: matchScore
        });
      });

      // Top 4 job families
      const famRank = Object.keys(famScores).map(function (fam) {
        const arr = famScores[fam].slice().sort(function (a, b) { return b - a; });
        const topSlice = arr.slice(0, 5);
        const avgTop = topSlice.reduce(function (acc, v) { return acc + v; }, 0) / Math.max(topSlice.length, 1);
        const matchedCnt = arr.filter(function (v) { return v > 0; }).length;
        const score = Math.round(10 * avgTop * (0.85 + 0.15 * (matchedCnt / Math.max(arr.length, 1)))) / 10;
        let medUsd = FAM_MEDIANS[fam] ? FAM_MEDIANS[fam].median_usd : null;
        if (medUsd == null && famUsd[fam] && famUsd[fam].length) {
          const sUsd = famUsd[fam].slice().sort(function (a, b) { return a - b; });
          medUsd = quantileSorted(sUsd, 0.5);
        }
        return {
          fam: fam,
          score: score,
          matchedCnt: matchedCnt,
          totalCnt: arr.length,
          medUsd: medUsd
        };
      }).sort(function (a, b) {
        return (b.score - a.score) || (b.matchedCnt - a.matchedCnt) || a.fam.localeCompare(b.fam);
      }).slice(0, 4);

      // Estimated USD Band
      let p25 = null, med = null, p75 = null, bandNote = "No matched USD postings";
      if (matchedUsd.length >= 4) {
        const s = matchedUsd.slice().sort(function (a, b) { return a - b; });
        p25 = quantileSorted(s, 0.25);
        med = quantileSorted(s, 0.5);
        p75 = quantileSorted(s, 0.75);
        bandNote = "Matched USD postings (n=" + matchedUsd.length + ")";
      } else if (matchedUsd.length >= 2) {
        const s = matchedUsd.slice().sort(function (a, b) { return a - b; });
        p25 = s[0];
        med = quantileSorted(s, 0.5);
        p75 = s[s.length - 1];
        bandNote = "Matched USD postings (n=" + matchedUsd.length + ")";
      } else if (matchedUsd.length === 1) {
        med = matchedUsd[0];
        p25 = Math.round(med * 0.85);
        p75 = Math.round(med * 1.15);
        bandNote = "Matched USD posting (n=1, ±15% band)";
      } else {
        const fbFam = famRank.find(function (f) { return f.medUsd != null; });
        const fbMed = fbFam ? fbFam.medUsd : CORPUS_MEDIAN;
        if (fbMed != null) {
          med = Math.round(fbMed);
          p25 = Math.round(med * 0.85);
          p75 = Math.round(med * 1.15);
          bandNote = fbFam ? "Fallback: top family median" : "Fallback: corpus median";
        }
      }

      document.getElementById("matcherBandSource").textContent = bandNote;
      document.getElementById("matcherSalaryBand").innerHTML = [
        '<div class="band-box"><div class="band-lbl">P25 Base</div><div class="band-num">' + fmtUsd(p25) + '</div></div>',
        '<div class="band-box med"><div class="band-lbl">Median Base</div><div class="band-num">' + fmtUsd(med) + '</div></div>',
        '<div class="band-box"><div class="band-lbl">P75 Base</div><div class="band-num">' + fmtUsd(p75) + '</div></div>'
      ].join("");

      document.getElementById("matcherFamilies").innerHTML = famRank.map(function (f) {
        const w = Math.max(2, Math.min(100, f.score));
        return [
          '<div class="bar-row">',
            '<div class="bar-label-line">',
              '<span class="bar-name">' + esc(f.fam) + '</span>',
              '<span class="bar-val">Score ' + f.score.toFixed(1) + ' · ' + f.matchedCnt + '/' + f.totalCnt + ' jobs · ' + fmtUsd(f.medUsd) + '</span>',
            '</div>',
            '<div class="bar-track"><div class="bar-fill" style="width:' + w.toFixed(1) + '%"></div></div>',
          '</div>'
        ].join("");
      }).join("");

      // Highest-ROI missing skills (top 6)
      const denom = Math.max(POSTINGS_LIST.length, 1);
      const missingTop = BY_DEMAND.filter(function (c) {
        return !activeSet.has(c.idx) && c.cnt > 0;
      }).slice(0, 6);

      document.getElementById("matcherMissingSkills").innerHTML = missingTop.length
        ? missingTop.map(function (c) {
            const share = ((100 * c.cnt) / denom).toFixed(1);
            return '<div class="roi-row">' +
              '<span><strong>' + esc(c.name) + '</strong></span>' +
              '<span style="display:inline-flex;align-items:center;gap:8px">' +
                '<span class="kv-num">' + fmtNum(c.cnt) + ' (' + share + '%)</span>' +
                '<button type="button" class="add-skill-btn" data-add-skill="' + c.idx + '">+ Add</button>' +
              '</span>' +
            '</div>';
          }).join("")
        : '<div style="font-size:13px;color:var(--ink-muted)">All cataloged corpus skills are already in your active stack.</div>';

      // Top 10 matching live postings
      scored.sort(function (a, b) {
        return (b.matchScore - a.matchScore) ||
          (b.matched.length - a.matched.length) ||
          (b.overlapPct - a.overlapPct) ||
          a.p.c.localeCompare(b.p.c) ||
          a.p.t.localeCompare(b.p.t);
      });
      const positive = scored.filter(function (x) { return x.matchScore > 0; });
      const topJobs = (positive.length ? positive : scored).slice(0, 10);
      document.getElementById("matcherJobsSub").textContent = positive.length
        ? "Showing top " + topJobs.length + " of " + fmtNum(positive.length) + " matched live postings"
        : "Select skills or paste a resume to rank live postings";

      const tbody = document.getElementById("matcherJobsTbody");
      if (!activeSet.size) {
        tbody.innerHTML = '<tr><td colspan="5" style="color:var(--ink-muted);padding:16px">Select at least one skill chip or paste resume text to rank matching live postings.</td></tr>';
        return;
      }

      tbody.innerHTML = topJobs.map(function (item) {
        const p = item.p;
        const code = (p.f || "").split("·")[0].trim();
        const titleHtml = p.u
          ? '<a class="job-link" href="' + esc(p.u) + '" target="_blank" rel="noopener noreferrer">' + esc(p.t) + '</a>'
          : '<span>' + esc(p.t) + '</span>';
        const matchedHtml = item.matched.map(function (i) {
          return '<span class="match-pill-ok">' + esc(CATALOG[i].name) + '</span>';
        }).join("");
        const missingHtml = item.missing.slice(0, 4).map(function (i) {
          return '<span class="match-pill-miss">-' + esc(CATALOG[i].name) + '</span>';
        }).join("") + (item.missing.length > 4 ? '<span class="src-tag">+' + (item.missing.length - 4) + ' more</span>' : "");
        return [
          '<tr>',
            '<td><div class="co-name">' + esc(p.c) + '</div><span class="src-tag">' + esc(p.s) + '</span></td>',
            '<td>' + titleHtml + (p.md ? '<div class="src-tag">' + fmtUsd(p.md) + ' mid</div>' : '') + '</td>',
            '<td><span class="fam-code">' + esc(code) + '</span><div class="src-tag">' + esc(p.r) + '</div></td>',
            '<td class="sal-cell">' + item.matchScore.toFixed(1) + '<div class="src-tag">' + item.overlapPct.toFixed(1) + '% overlap</div></td>',
            '<td>' + matchedHtml + missingHtml + '</td>',
          '</tr>'
        ].join("");
      }).join("");
    }

    poolEl.addEventListener("click", function (e) {
      const btn = e.target.closest("[data-skill-idx]");
      if (!btn) return;
      const idx = Number(btn.getAttribute("data-skill-idx"));
      if (selectedChips.has(idx)) {
        selectedChips.delete(idx);
      } else {
        selectedChips.add(idx);
      }
      computeAndRender();
    });

    document.getElementById("matcherMissingSkills").addEventListener("click", function (e) {
      const btn = e.target.closest("[data-add-skill]");
      if (!btn) return;
      selectedChips.add(Number(btn.getAttribute("data-add-skill")));
      computeAndRender();
    });

    document.getElementById("matcherPresets").addEventListener("click", function (e) {
      const btn = e.target.closest("[data-preset]");
      if (!btn) return;
      const preset = btn.getAttribute("data-preset") || "";
      selectedChips.clear();
      inputEl.value = preset;
      if (preset) {
        CATALOG.forEach(function (c) {
          if (c.re.test(preset)) selectedChips.add(c.idx);
        });
      }
      computeAndRender();
    });

    inputEl.addEventListener("input", computeAndRender);
    computeAndRender();
  })();

  // Chart 1: Job Families Dual-Bar Comparison
  (function renderFamilyChart() {
    const techProfiles = DATA.profiles.filter(function (p) { return p.group === "technical"; });
    const rows = techProfiles.slice().sort(function (a, b) {
      return Math.max(b.am_pct || 0, b.f1_pct || 0) - Math.max(a.am_pct || 0, a.f1_pct || 0);
    });
    const maxPct = Math.max.apply(null, rows.map(function (r) { return Math.max(r.am_pct || 0, r.f1_pct || 0); }).concat([1]));

    document.getElementById("familyChart").innerHTML = rows.map(function (r) {
      const amW = Math.max(1.5, ((r.am_pct || 0) / maxPct) * 100);
      const f1W = (r.f1_pct || 0) > 0 ? Math.max(1.5, ((r.f1_pct || 0) / maxPct) * 100) : 0;
      return [
        '<div class="bar-row">',
          '<div class="bar-label-line">',
            '<span class="bar-name">' + esc(r.id + " · " + r.title) + '</span>',
            '<span class="bar-val">Open ' + esc(r.am_pct) + '% (' + fmtNum(r.am_count) + ') · F1000 ' + esc(r.f1_pct) + '% (' + fmtNum(r.f1_count) + ')</span>',
          '</div>',
          '<div class="dual-tracks">',
            '<div class="bar-track slim"><div class="bar-fill" style="width:' + amW.toFixed(1) + '%"></div></div>',
            '<div class="bar-track slim"><div class="bar-fill f1000" style="width:' + f1W.toFixed(1) + '%"></div></div>',
          '</div>',
        '</div>'
      ].join("");
    }).join("");
  })();

  // Chart 2: Cloud & AI Stack Mentions (Toggleable Corpus)
  function renderStackChart(corpus) {
    const sourceMap = corpus === "fortune_1000"
      ? DATA.fortune_1000.cloud_ai_stack_mentions
      : DATA.all_market.cloud_ai_stack_mentions;
    const denom = corpus === "fortune_1000"
      ? Math.max(DATA.fortune_1000.coverage.postings_with_full_jd || 80, 1)
      : Math.max(DATA.all_market.coverage.postings_with_full_jd || 357, 1);
    const entries = Object.entries(sourceMap || {}).slice(0, 14);
    const maxVal = Math.max.apply(null, entries.map(function (kv) { return kv[1]; }).concat([1]));
    const cls = corpus === "fortune_1000" ? "bar-fill f1000" : "bar-fill";

    document.getElementById("stackChart").innerHTML = entries.map(function (kv) {
      const pct = ((kv[1] / denom) * 100).toFixed(1);
      const w = ((kv[1] / maxVal) * 100).toFixed(1);
      return [
        '<div class="bar-row">',
          '<div class="bar-label-line">',
            '<span class="bar-name">' + esc(kv[0]) + '</span>',
            '<span class="bar-val">' + fmtNum(kv[1]) + ' (' + pct + '%)</span>',
          '</div>',
          '<div class="bar-track"><div class="' + cls + '" style="width:' + w + '%"></div></div>',
        '</div>'
      ].join("");
    }).join("");
  }
  renderStackChart("all_market");

  document.querySelectorAll("#stackSwitch .seg-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.querySelectorAll("#stackSwitch .seg-btn").forEach(function (b) { b.classList.remove("active"); });
      btn.classList.add("active");
      renderStackChart(btn.getAttribute("data-corpus"));
    });
  });

  // Chart 3: All-Market Verticals + Legacy/Compliance Summary
  (function renderVerticals() {
    const entries = Object.entries(DATA.all_market.by_vertical || {});
    const total = Math.max(DATA.all_market.coverage.deduplicated_ai_postings || 1, 1);
    const maxVal = Math.max.apply(null, entries.map(function (kv) { return kv[1]; }).concat([1]));

    document.getElementById("verticalChart").innerHTML = entries.map(function (kv) {
      const pct = ((kv[1] / total) * 100).toFixed(1);
      const w = ((kv[1] / maxVal) * 100).toFixed(1);
      return [
        '<div class="bar-row">',
          '<div class="bar-label-line">',
            '<span class="bar-name">' + esc(kv[0]) + '</span>',
            '<span class="bar-val">' + fmtNum(kv[1]) + ' (' + pct + '%)</span>',
          '</div>',
          '<div class="bar-track"><div class="bar-fill vert" style="width:' + w + '%"></div></div>',
        '</div>'
      ].join("");
    }).join("");

    const legEntries = Object.entries(DATA.all_market.legacy_enterprise_mentions || {}).slice(0, 5);
    const compEntries = Object.entries(DATA.all_market.compliance_mandate_mentions || {}).slice(0, 5);
    document.getElementById("enterpriseGovernanceBoxes").innerHTML = [
      '<div class="mini-box"><h4>Legacy Enterprise Hooks (Open Market)</h4>' +
        legEntries.map(function (kv) {
          return '<div class="kv-row"><span>' + esc(kv[0]) + '</span><span class="kv-num">' + fmtNum(kv[1]) + '</span></div>';
        }).join("") +
      '</div>',
      '<div class="mini-box"><h4>Compliance Mandates (Open Market)</h4>' +
        compEntries.map(function (kv) {
          return '<div class="kv-row"><span>' + esc(kv[0]) + '</span><span class="kv-num">' + fmtNum(kv[1]) + '</span></div>';
        }).join("") +
      '</div>'
    ].join("");
  })();

  // Chart 4: Pure SVG Disclosed USD Salary IQR + Family Medians
  // Offer & Compensation Benchmark Calculator (#comp)
  (function initCompBenchmark() {
    const ENGINE = DATA.comp_engine || {};
    const F1000_REF = ENGINE.fortune_1000_reference || {};
    const OM_CAL = ENGINE.open_market_family_calibration || {};
    const SEN_MULT = ENGINE.seniority_multipliers || {
      "Intern / Entry": 0.72,
      "Mid / IC": 0.90,
      "Senior": 1.00,
      "Staff / Principal / Lead": 1.18,
      "Exec / VP / Director": 1.38
    };
    const LEVERS_MAP = ENGINE.negotiation_levers || {};
    const POSTINGS_LIST = DATA.postings || [];
    const AM_SAL = DATA.all_market.salary_summary || {};

    const selFam = document.getElementById("compFamily");
    const selSen = document.getElementById("compSeniority");
    const selMkt = document.getElementById("compMarket");
    const inpOffer = document.getElementById("compOffer");

    (DATA.profiles || []).forEach(function (p) {
      const opt = document.createElement("option");
      opt.value = p.id;
      opt.textContent = p.id + " · " + p.title;
      if (p.id === "JF09") opt.selected = true;
      selFam.appendChild(opt);
    });

    const usdRecords = POSTINGS_LIST.filter(function (p) {
      const cur = String(p.cu || "USD").trim().toUpperCase();
      return p.mn && p.mx && (cur === "" || cur === "USD") && p.mn >= 25000 && p.mx <= 950000 && p.mn <= p.mx;
    }).map(function (p) {
      const famId = String(p.f || "JF03").split("·")[0].trim().toUpperCase();
      return {
        company: p.c || "",
        title: p.t || "",
        job_family: p.f || "",
        family_id: famId,
        seniority: p.n || "Mid / IC",
        region: p.r || "",
        salary_min_usd: Number(p.mn),
        salary_max_usd: Number(p.mx),
        salary_midpoint_usd: Math.floor((Number(p.mn) + Number(p.mx)) / 2),
        url: p.u || ""
      };
    });

    function round500(val) {
      return Math.round(val / 500) * 500;
    }

    function lookupFamilyMedian(table, famId) {
      if (!table) return { med: null, cnt: 0 };
      const entries = Object.entries(table);
      for (let i = 0; i < entries.length; i++) {
        if (entries[i][0].toUpperCase().indexOf(famId) === 0 && entries[i][1] && entries[i][1].median_usd) {
          return { med: Number(entries[i][1].median_usd), cnt: Number(entries[i][1].count || 0) };
        }
      }
      return { med: null, cnt: 0 };
    }

    function quantilesSorted(sorted) {
      const n = sorted.length;
      function at(q) {
        const pos = (n - 1) * q;
        const base = Math.floor(pos);
        const rest = pos - base;
        if (sorted[base + 1] !== undefined) {
          return Math.round(sorted[base] + rest * (sorted[base + 1] - sorted[base]));
        }
        return Math.round(sorted[base]);
      }
      return { p25: at(0.25), med: at(0.5), p75: at(0.75) };
    }

    function computePercentile(offer, p25, med, p75) {
      const loSpan = Math.max(med - p25, 5000);
      const hiSpan = Math.max(p75 - med, 5000);
      const p05 = Math.max(25000, p25 - Math.round(loSpan * 1.25));
      const p95 = p75 + Math.round(hiSpan * 1.25);
      let pct = 50;
      if (offer <= p05) {
        const floor = Math.max(15000, Math.floor(p05 * 0.65));
        pct = offer <= floor ? 0 : 5 * (offer - floor) / Math.max(p05 - floor, 1);
      } else if (offer <= p25) {
        pct = 5 + 20 * (offer - p05) / Math.max(p25 - p05, 1);
      } else if (offer <= med) {
        pct = 25 + 25 * (offer - p25) / Math.max(med - p25, 1);
      } else if (offer <= p75) {
        pct = 50 + 25 * (offer - med) / Math.max(p75 - med, 1);
      } else if (offer <= p95) {
        pct = 75 + 20 * (offer - p75) / Math.max(p95 - p75, 1);
      } else {
        const ceil = p95 + Math.round(hiSpan);
        pct = offer >= ceil ? 100 : 95 + 5 * (offer - p95) / Math.max(ceil - p95, 1);
      }
      return Math.max(0, Math.min(100, Math.round(pct)));
    }

    function renderComp() {
      const famId = selFam.value || "JF09";
      const sen = selSen.value || "Senior";
      const tier = selMkt.value || "Open Market";
      const mult = Number(SEN_MULT[sen] || 1.0);
      const rawOffer = String(inpOffer.value || "").trim();
      const offerUsd = rawOffer && !isNaN(Number(rawOffer)) && Number(rawOffer) > 0 ? Math.round(Number(rawOffer)) : null;

      const amOverallMed = Number(AM_SAL.median_midpoint_usd || 185000);
      const amOverallP25 = Number(AM_SAL.p25_midpoint_usd || 146250);
      const amOverallP75 = Number(AM_SAL.p75_midpoint_usd || 218975);
      const f1OverallMed = Number(F1000_REF.median_midpoint_usd || 209080);
      const f1OverallP25 = Number(F1000_REF.p25_midpoint_usd || 169235);
      const f1OverallP75 = Number(F1000_REF.p75_midpoint_usd || 220764);
      const f1Ratio = f1OverallMed / Math.max(amOverallMed, 1);

      const sameFam = usdRecords.filter(function (r) { return r.family_id === famId; });
      const exactSlice = sameFam.filter(function (r) { return r.seniority === sen; });

      let p25, med, p75, basis, basisNote;
      if (tier === "Open Market" && exactSlice.length >= 4) {
        const mids = exactSlice.map(function (r) { return r.salary_midpoint_usd; }).sort(function (a, b) { return a - b; });
        const q = quantilesSorted(mids);
        p25 = q.p25 >= q.med ? Math.round(q.med * 0.88) : q.p25;
        med = q.med;
        p75 = q.p75 <= q.med ? Math.round(q.med * 1.12) : q.p75;
        basis = "observed_slice";
        basisNote = "Observed directly from " + exactSlice.length + " USD-disclosed Open Market postings for " + famId + " (" + sen + ").";
      } else {
        let refMed, refSource, lowRatio, highRatio;
        if (tier === "Fortune 1000") {
          const hit = lookupFamilyMedian(F1000_REF.by_job_family_median_usd, famId);
          if (hit.med !== null) {
            refMed = hit.med;
            refSource = "Fortune 1000 " + famId + " observed median (" + fmtUsd(refMed) + ", n=" + hit.cnt + ")";
          } else {
            const amHit = lookupFamilyMedian(AM_SAL.by_job_family_median_usd, famId);
            const baseOpen = amHit.med || OM_CAL[famId] || amOverallMed;
            refMed = round500(baseOpen * f1Ratio);
            refSource = "Fortune 1000 corpus median (" + fmtUsd(f1OverallMed) + ", " + f1Ratio.toFixed(2) + "x Open Market) calibrated for " + famId;
          }
          lowRatio = Math.max(0.80, Math.min(0.88, f1OverallP25 / Math.max(f1OverallMed, 1)));
          highRatio = Math.max(1.12, Math.min(1.22, f1OverallP75 / Math.max(f1OverallMed, 1)));
        } else {
          const amHit = lookupFamilyMedian(AM_SAL.by_job_family_median_usd, famId);
          if (amHit.med !== null) {
            refMed = amHit.med;
            refSource = "Open Market " + famId + " observed median (" + fmtUsd(refMed) + ", n=" + Math.max(amHit.cnt, sameFam.length) + ")";
          } else if (sameFam.length) {
            const smids = sameFam.map(function (r) { return r.salary_midpoint_usd; }).sort(function (a, b) { return a - b; });
            refMed = quantilesSorted(smids).med;
            refSource = "Open Market " + famId + " live USD postings median (" + fmtUsd(refMed) + ", n=" + sameFam.length + ")";
          } else {
            refMed = OM_CAL[famId] || amOverallMed;
            refSource = "Open Market corpus calibration (overall median " + fmtUsd(amOverallMed) + ", n=" + (AM_SAL.usd_postings_with_salary || usdRecords.length) + ")";
          }
          lowRatio = Math.max(0.78, Math.min(0.88, amOverallP25 / Math.max(amOverallMed, 1)));
          highRatio = Math.max(1.12, Math.min(1.24, amOverallP75 / Math.max(amOverallMed, 1)));
        }
        med = round500(refMed * mult);
        p25 = round500(med * lowRatio);
        p75 = round500(med * highRatio);
        if (p25 >= med) p25 = med - 10000;
        if (p75 <= med) p75 = med + 10000;
        basis = "calibrated_from_corpus";
        basisNote = "Calibrated from " + refSource + " adjusted for " + sen + " (" + mult.toFixed(2) + "x).";
      }

      document.getElementById("compBasisPill").textContent = basis === "observed_slice" ? "Basis: Observed Slice" : "Basis: Calibrated from Corpus";
      document.getElementById("compTrackMeta").textContent = famId + " · " + sen + " · " + tier;
      document.getElementById("compBasisNote").textContent = basisNote;

      document.getElementById("compBandCards").innerHTML = [
        '<div class="band-box"><div class="band-lbl">P25 Base</div><div class="band-num">' + fmtUsd(p25) + '</div></div>',
        '<div class="band-box med"><div class="band-lbl">Target Median</div><div class="band-num">' + fmtUsd(med) + '</div></div>',
        '<div class="band-box"><div class="band-lbl">P75 Base</div><div class="band-num">' + fmtUsd(p75) + '</div></div>'
      ].join("");

      const pctBox = document.getElementById("compPercentileBox");
      if (offerUsd !== null) {
        const pct = computePercentile(offerUsd, p25, med, p75);
        let verdict = "Top Quartile (Above P75)";
        let vClass = "verdict-top";
        if (offerUsd < p25) { verdict = "Below P25"; vClass = "verdict-low"; }
        else if (offerUsd < med) { verdict = "P25–Median"; vClass = "verdict-mid"; }
        else if (offerUsd <= p75) { verdict = "Median–P75"; vClass = "verdict-mid"; }
        const delta = offerUsd - med;
        const deltaPct = ((100 * delta) / Math.max(med, 1)).toFixed(1);
        const sign = delta >= 0 ? "+" : "-";
        pctBox.innerHTML = [
          '<div class="pct-meter-head">',
            '<div><span class="pct-score">P' + pct + '</span> <span style="font-family:var(--font-mono);font-size:12px;color:var(--ink-muted)">/ 100 · Offer ' + fmtUsd(offerUsd) + ' (' + sign + fmtUsd(Math.abs(delta)) + ' / ' + (delta >= 0 ? "+" : "") + deltaPct + '% vs. median)</span></div>',
            '<span class="verdict-pill ' + vClass + '">' + esc(verdict) + '</span>',
          '</div>',
          '<div class="pct-track" role="img" aria-label="Offer percentile bar at P' + pct + '">',
            '<div class="pct-fill" style="width:' + pct + '%"></div>',
            '<div class="pct-tick" style="left:25%" title="P25"></div>',
            '<div class="pct-tick" style="left:50%" title="Median"></div>',
            '<div class="pct-tick" style="left:75%" title="P75"></div>',
            '<div class="pct-pin" style="left:' + pct + '%"></div>',
          '</div>',
          '<div class="pct-scale"><span>P0</span><span>P25 (' + fmtUsd(p25) + ')</span><span>P50 (' + fmtUsd(med) + ')</span><span>P75 (' + fmtUsd(p75) + ')</span><span>P100</span></div>'
        ].join("");
      } else {
        pctBox.innerHTML = '<div style="font-size:13px;color:var(--ink-muted)">Enter a base salary offer in USD above to calculate your live offer percentile (0–100) and quartile verdict.</div>';
      }

      const levers = LEVERS_MAP[famId] || LEVERS_MAP.JF03 || [];
      document.getElementById("compLeversList").innerHTML = levers.map(function (lv, idx) {
        return '<div class="lever-card">' +
          '<div class="lever-title">' + (idx + 1) + '. ' + esc(lv.title) + '</div>' +
          '<span class="lever-signal">' + esc(lv.signal) + '</span>' +
          '<p class="lever-rationale">' + esc(lv.rationale) + '</p>' +
        '</div>';
      }).join("");

      const sameSorted = sameFam.slice().sort(function (a, b) {
        return ((a.seniority === sen ? 0 : 1) - (b.seniority === sen ? 0 : 1)) ||
          (Math.abs(a.salary_midpoint_usd - med) - Math.abs(b.salary_midpoint_usd - med)) ||
          a.company.localeCompare(b.company);
      });
      const otherSorted = usdRecords.filter(function (r) { return r.family_id !== famId; }).sort(function (a, b) {
        return (Math.abs(a.salary_midpoint_usd - med) - Math.abs(b.salary_midpoint_usd - med)) ||
          ((a.seniority === sen ? 0 : 1) - (b.seniority === sen ? 0 : 1)) ||
          a.company.localeCompare(b.company);
      });
      const comparables = sameSorted.slice(0, 6).map(function (r) { return Object.assign({ match_type: "same_family" }, r); });
      if (comparables.length < 6) {
        otherSorted.slice(0, 6 - comparables.length).forEach(function (r) {
          comparables.push(Object.assign({ match_type: "closest_band" }, r));
        });
      }

      const sameCount = comparables.filter(function (c) { return c.match_type === "same_family"; }).length;
      document.getElementById("compComparablesSub").textContent =
        comparables.length + " live USD postings (" + sameCount + " exact family · " + (comparables.length - sameCount) + " closest band)";

      document.getElementById("compComparablesTbody").innerHTML = comparables.map(function (j) {
        const titleHtml = j.url
          ? '<a class="job-link" href="' + esc(j.url) + '" target="_blank" rel="noopener noreferrer">' + esc(j.title) + '</a>'
          : esc(j.title);
        const matchPill = j.match_type === "same_family"
          ? '<span class="match-pill-ok">Exact family</span>'
          : '<span class="fam-code">Closest band</span>';
        return '<tr>' +
          '<td><div class="co-name">' + esc(j.company) + '</div><span class="src-tag">' + esc(j.region) + '</span></td>' +
          '<td>' + titleHtml + '</td>' +
          '<td><span class="fam-code">' + esc(j.family_id) + '</span> <span class="src-tag">' + esc(j.seniority) + '</span></td>' +
          '<td>' + matchPill + '</td>' +
          '<td class="sal-cell">' + fmtUsd(j.salary_min_usd) + ' – ' + fmtUsd(j.salary_max_usd) + '<div class="src-tag">mid ' + fmtUsd(j.salary_midpoint_usd) + '</div></td>' +
        '</tr>';
      }).join("");
    }

    selFam.addEventListener("change", renderComp);
    selSen.addEventListener("change", renderComp);
    selMkt.addEventListener("change", renderComp);
    inpOffer.addEventListener("input", renderComp);
    document.getElementById("compPresets").addEventListener("click", function (ev) {
      const btn = ev.target.closest("button[data-offer]");
      if (!btn) return;
      inpOffer.value = btn.getAttribute("data-offer") || "";
      renderComp();
    });
    renderComp();
  })();

  // Live JD-Backed Interview Simulator & Question Pack
  (function initInterviewSimulator() {
    const IENG = DATA.interview_engine || {};
    const BANK = IENG.bank || {};
    const CAL_MAP = IENG.seniority_calibration || {};
    const DEFAULT_STACKS = IENG.default_family_stacks || {};
    const FAM_IDS = IENG.family_ids || Object.keys(BANK);
    const CAT = DATA.matcher_catalog || [];
    const POSTS = DATA.postings || [];

    const selFam = document.getElementById("interviewFamily");
    const selSen = document.getElementById("interviewSeniority");
    const ctxGrid = document.getElementById("interviewContextGrid");
    const roundsEl = document.getElementById("interviewRounds");
    const durPill = document.getElementById("interviewDurationPill");
    const toggleBtn = document.getElementById("toggleAllRubrics");
    const dlBtn = document.getElementById("downloadInterviewMd");

    if (!selFam || !selSen || !FAM_IDS.length) return;

    const profById = {};
    (DATA.profiles || []).forEach(function (p) { profById[p.id] = p; });

    FAM_IDS.forEach(function (fid) {
      const p = profById[fid];
      const label = p ? (p.id + " · " + p.title) : fid;
      const opt = document.createElement("option");
      opt.value = fid;
      opt.textContent = label;
      if (fid === "JF05") opt.selected = true;
      selFam.appendChild(opt);
    });

    let currentPack = null;

    function computeInterviewPack(fid, sen) {
      const p = profById[fid];
      const familyLabel = p && p.family_key ? p.family_key : (p ? (p.id + " · " + p.title) : fid);
      const cal = CAL_MAP[sen] || CAL_MAP.Senior || { scope: "a production AI system", focus_note: "", bar_signal: "", time_delta: 0 };

      const matching = POSTS.filter(function (row) {
        return String(row.f || "").split("·")[0].trim().toUpperCase() === fid;
      });

      const stackCounts = {};
      const companyCounts = {};
      matching.forEach(function (row) {
        const co = String(row.c || "").trim();
        if (co) companyCounts[co] = (companyCounts[co] || 0) + 1;
        const seen = {};
        (row.sk || []).forEach(function (idx) {
          const item = CAT[idx];
          if (item && item.name && !seen[item.name]) {
            seen[item.name] = true;
            stackCounts[item.name] = (stackCounts[item.name] || 0) + 1;
          }
        });
      });

      const topStacks = Object.entries(stackCounts)
        .sort(function (a, b) { return (b[1] - a[1]) || a[0].toLowerCase().localeCompare(b[0].toLowerCase()); })
        .slice(0, 4)
        .map(function (kv) { return { stack: kv[0], mentions: kv[1], source: "observed_family_postings" }; });

      const seenStacks = {};
      topStacks.forEach(function (s) { seenStacks[s.stack] = true; });
      if (topStacks.length < 4) {
        (DEFAULT_STACKS[fid] || []).forEach(function (name) {
          if (topStacks.length < 4 && !seenStacks[name]) {
            topStacks.push({ stack: name, mentions: 0, source: "family_canonical_baseline" });
            seenStacks[name] = true;
          }
        });
      }

      const topCompanies = Object.entries(companyCounts)
        .sort(function (a, b) { return (b[1] - a[1]) || a[0].toLowerCase().localeCompare(b[0].toLowerCase()); })
        .slice(0, 3)
        .map(function (kv) { return { company: kv[0], open_roles: kv[1] }; });

      const stackPhrase = topStacks.length
        ? topStacks.slice(0, 3).map(function (s) { return s.stack; }).join(", ")
        : "your target production AI stack";

      const templates = BANK[fid] || [];
      let totalMinutes = 0;
      const rounds = templates.map(function (tpl, idx) {
        const baseQ = String(tpl.question || "").replace(/\{stack_phrase\}/g, stackPhrase);
        const calibratedQ = baseQ + " [" + sen + " calibration: scope this for " + cal.scope + ". " + cal.focus_note + "]";
        const dur = Math.max(30, Number(tpl.time_minutes || 45) + Number(cal.time_delta || 0));
        totalMinutes += dur;
        const sigs = (tpl.strong_hire_signals || []).slice(0, 3);
        if (sigs.length >= 3 && (sen === "Intern / Entry" || sen === "Staff / Principal / Lead" || sen === "Exec / VP / Director")) {
          sigs[2] = sigs[2] + " (" + sen + " bar: " + cal.bar_signal + ")";
        }
        return {
          round_number: idx + 1,
          round_type: tpl.round_type,
          title: tpl.title,
          time_minutes: dur,
          question: calibratedQ,
          strong_hire_signals: sigs,
          common_red_flag: tpl.common_red_flag
        };
      });

      return {
        job_family_id: fid,
        job_family: familyLabel,
        seniority: sen,
        seniority_calibration: cal,
        total_duration_minutes: totalMinutes,
        corpus_context: {
          observed_postings_count: matching.length,
          top_stacks: topStacks,
          top_companies: topCompanies
        },
        rounds: rounds
      };
    }

    function buildMarkdown(pack) {
      const ctx = pack.corpus_context;
      const stacksStr = ctx.top_stacks.map(function (s) {
        return s.mentions > 0 ? (s.stack + " (" + s.mentions + ")") : s.stack;
      }).join(", ");
      const cosStr = ctx.top_companies.length
        ? ctx.top_companies.map(function (c) { return c.company + " (" + c.open_roles + ")"; }).join(", ")
        : "No live open-market postings in current snapshot (using canonical track rubric)";
      const lines = [
        "# Live JD-Backed Interview Pack — " + pack.job_family,
        "",
        "- **Seniority Tier:** " + pack.seniority,
        "- **Total Loop Duration:** " + pack.total_duration_minutes + " minutes (5 rounds)",
        "- **Live Corpus Matches:** " + ctx.observed_postings_count + " postings in `" + pack.job_family_id + "`",
        "- **Top 4 Observed Stacks:** " + stacksStr,
        "- **Top 3 Observed Hiring Companies:** " + cosStr,
        "- **Calibration Scope:** " + pack.seniority_calibration.scope,
        ""
      ];
      pack.rounds.forEach(function (r) {
        lines.push("## Round " + r.round_number + ": " + r.round_type + " — " + r.title + " (" + r.time_minutes + " min)");
        lines.push("");
        lines.push("**Prompt:** " + r.question);
        lines.push("");
        lines.push("**Strong-Hire Signals:**");
        r.strong_hire_signals.forEach(function (sig) { lines.push("- " + sig); });
        lines.push("");
        lines.push("**Common Red Flag:** " + r.common_red_flag);
        lines.push("");
      });
      return lines.join("\n").trim() + "\n";
    }

    function renderInterview() {
      const fid = selFam.value || "JF05";
      const sen = selSen.value || "Senior";
      currentPack = computeInterviewPack(fid, sen);
      const ctx = currentPack.corpus_context;

      durPill.textContent = currentPack.rounds.length + " Rounds · " + currentPack.total_duration_minutes + " min · " + sen;
      toggleBtn.textContent = "Expand All Rubrics";

      const stackChips = ctx.top_stacks.map(function (s) {
        const suffix = s.mentions > 0 ? " (" + s.mentions + ")" : " (baseline)";
        return '<span class="interview-chip">' + esc(s.stack) + suffix + '</span>';
      }).join("");

      const coChips = ctx.top_companies.length
        ? ctx.top_companies.map(function (c) {
            return '<span class="interview-chip co">' + esc(c.company) + ' (' + c.open_roles + ')</span>';
          }).join("")
        : '<span style="font-size:12.5px;color:var(--ink-muted)">0 live open-market rows in current snapshot · canonical track rubric active</span>';

      ctxGrid.innerHTML = [
        '<div class="interview-ctx-box">' +
          '<div class="interview-ctx-lbl">Live Corpus Coverage (' + esc(fid) + ')</div>' +
          '<div style="font-family:var(--font-serif);font-size:24px;font-weight:700;line-height:1.1">' + fmtNum(ctx.observed_postings_count) + ' live JDs</div>' +
          '<div style="font-size:12px;color:var(--ink-muted);margin-top:4px">Scope: ' + esc(currentPack.seniority_calibration.scope) + '</div>' +
        '</div>',
        '<div class="interview-ctx-box">' +
          '<div class="interview-ctx-lbl">Top 4 Observed Stacks in ' + esc(fid) + '</div>' +
          '<div class="interview-chip-row">' + stackChips + '</div>' +
        '</div>',
        '<div class="interview-ctx-box">' +
          '<div class="interview-ctx-lbl">Top 3 Observed Hiring Companies</div>' +
          '<div class="interview-chip-row">' + coChips + '</div>' +
        '</div>'
      ].join("");

      roundsEl.innerHTML = currentPack.rounds.map(function (r) {
        const sigItems = r.strong_hire_signals.map(function (s) { return '<li>' + esc(s) + '</li>'; }).join("");
        return [
          '<article class="round-card">',
            '<div class="round-head">',
              '<span class="round-badge">Round ' + r.round_number + ' · ' + esc(r.round_type) + '</span>',
              '<span class="round-time">' + r.time_minutes + ' min</span>',
            '</div>',
            '<h3 class="round-title">' + esc(r.title) + '</h3>',
            '<p class="round-prompt">' + esc(r.question) + '</p>',
            '<details class="rubric-toggle">',
              '<summary>Reveal Strong-Hire Rubric &amp; Red Flag</summary>',
              '<div class="rubric-body">',
                '<div class="rubric-signals"><h4>Strong-Hire Signals</h4><ul>' + sigItems + '</ul></div>',
                '<div class="rubric-redflag"><h4>Common Red Flag</h4><p>' + esc(r.common_red_flag) + '</p></div>',
              '</div>',
            '</details>',
          '</article>'
        ].join("");
      }).join("");
    }

    selFam.addEventListener("change", renderInterview);
    selSen.addEventListener("change", renderInterview);

    toggleBtn.addEventListener("click", function () {
      const boxes = roundsEl.querySelectorAll("details.rubric-toggle");
      const anyClosed = Array.prototype.some.call(boxes, function (d) { return !d.open; });
      boxes.forEach(function (d) { d.open = anyClosed; });
      toggleBtn.textContent = anyClosed ? "Collapse All Rubrics" : "Expand All Rubrics";
    });

    dlBtn.addEventListener("click", function () {
      if (!currentPack) return;
      const md = buildMarkdown(currentPack);
      const slugSen = currentPack.seniority.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
      const filename = "interview-pack-" + currentPack.job_family_id.toLowerCase() + "-" + slugSen + ".md";
      const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    });

    renderInterview();
  })();

  (function renderSalaries() {
    const maxUsd = 280000;
    function xPos(val) {
      return 126 + Math.min(Math.max(val, 0), maxUsd) / maxUsd * 340;
    }
    const ticks = [0, 70000, 140000, 210000, 280000];
    const rows = [
      {
        label: "All-Market (n=" + (amSal.usd_postings_with_salary || 0) + ")",
        p25: amSal.p25_midpoint_usd || 146250,
        med: amSal.median_midpoint_usd || 185000,
        p75: amSal.p75_midpoint_usd || 218975,
        color: "var(--accent)"
      },
      {
        label: "Fortune 1000 (n=" + (f1Sal.postings_with_salary || 0) + ")",
        p25: f1Sal.p25_midpoint_usd || 169235,
        med: f1Sal.median_midpoint_usd || 209080,
        p75: f1Sal.p75_midpoint_usd || 220764,
        color: "var(--accent-2)"
      }
    ];

    const svgLines = [
      '<svg class="salary-svg" viewBox="0 0 500 148" role="img" aria-label="USD Base Salary IQR comparison">'
    ];
    ticks.forEach(function (t) {
      const x = xPos(t).toFixed(1);
      svgLines.push('<line x1="' + x + '" y1="16" x2="' + x + '" y2="118" stroke="var(--border)" stroke-dasharray="3 3" />');
      svgLines.push('<text x="' + x + '" y="136" text-anchor="middle" fill="var(--ink-faint)" font-family="var(--font-mono)" font-size="10">$' + (t / 1000) + 'k</text>');
    });
    rows.forEach(function (r, idx) {
      const y = idx === 0 ? 44 : 92;
      const x1 = xPos(r.p25).toFixed(1);
      const xm = xPos(r.med).toFixed(1);
      const x2 = xPos(r.p75).toFixed(1);
      const w = Math.max(4, xPos(r.p75) - xPos(r.p25)).toFixed(1);
      svgLines.push('<text x="4" y="' + (y + 4) + '" fill="var(--ink)" font-family="var(--font-sans)" font-size="11.5" font-weight="700">' + esc(r.label) + '</text>');
      svgLines.push('<line x1="126" y1="' + y + '" x2="466" y2="' + y + '" stroke="var(--surface-2)" stroke-width="8" stroke-linecap="round" />');
      svgLines.push('<rect x="' + x1 + '" y="' + (y - 7) + '" width="' + w + '" height="14" rx="4" fill="' + r.color + '" opacity="0.28" />');
      svgLines.push('<line x1="' + x1 + '" y1="' + (y - 7) + '" x2="' + x1 + '" y2="' + (y + 7) + '" stroke="' + r.color + '" stroke-width="2" />');
      svgLines.push('<line x1="' + x2 + '" y1="' + (y - 7) + '" x2="' + x2 + '" y2="' + (y + 7) + '" stroke="' + r.color + '" stroke-width="2" />');
      svgLines.push('<circle cx="' + xm + '" cy="' + y + '" r="5.5" fill="' + r.color + '" />');
      svgLines.push('<text x="' + xm + '" y="' + (y - 12) + '" text-anchor="middle" fill="' + r.color + '" font-family="var(--font-mono)" font-size="10.5" font-weight="700">' + fmtUsd(r.med) + '</text>');
    });
    svgLines.push('</svg>');
    document.getElementById("salarySvgWrap").innerHTML = svgLines.join("");

    const amFamSal = Object.entries(amSal.by_job_family_median_usd || {}).sort(function (a, b) { return b[1].median_usd - a[1].median_usd; });
    const f1FamSal = Object.entries(f1Sal.by_job_family_median_usd || {}).sort(function (a, b) { return b[1].median_usd - a[1].median_usd; });
    document.getElementById("salaryFamilyBoxes").innerHTML = [
      '<div class="mini-box"><h4>All-Market Median by Family</h4>' +
        amFamSal.map(function (kv) {
          const shortName = kv[0].split("·")[0].trim() + " " + (kv[0].split("·")[1] || "").trim().slice(0, 18);
          return '<div class="kv-row"><span title="' + esc(kv[0]) + '">' + esc(shortName) + ' (n=' + kv[1].count + ')</span><span class="kv-num">' + fmtUsd(kv[1].median_usd) + '</span></div>';
        }).join("") +
      '</div>',
      '<div class="mini-box"><h4>Fortune 1000 Median by Family</h4>' +
        f1FamSal.map(function (kv) {
          const shortName = kv[0].split("·")[0].trim() + " " + (kv[0].split("·")[1] || "").trim().slice(0, 18);
          return '<div class="kv-row"><span title="' + esc(kv[0]) + '">' + esc(shortName) + ' (n=' + kv[1].count + ')</span><span class="kv-num">' + fmtUsd(kv[1].median_usd) + '</span></div>';
        }).join("") +
      '</div>'
    ].join("");
  })();

  // Interactive Stack Co-Occurrence Heatmap & Top 10 Pairings
  (function initStacksMatrix() {
    const co = DATA.cooccurrence;
    const tableEl = document.getElementById("matrixTable");
    const inspEl = document.getElementById("matrixInspector");
    const pairsTbody = document.getElementById("topPairsTbody");
    const pillEl = document.getElementById("matrixCoveragePill");
    const switchEl = document.getElementById("matrixMetricSwitch");

    if (!co || !co.skills || !co.skills.length) {
      inspEl.innerHTML = '<div style="color:var(--ink-muted)">Run scripts/build_cooccurrence.py to generate stack co-occurrence telemetry.</div>';
      tableEl.innerHTML = "";
      pairsTbody.innerHTML = '<tr><td colspan="6" style="color:var(--ink-muted)">No co-occurrence data loaded.</td></tr>';
      return;
    }

    const skills = co.skills;
    const counts = co.counts_matrix || [];
    const probs = co.conditional_prob_matrix || [];
    const lifts = co.lift_matrix || [];
    const topPairs = (co.top_pairs || []).slice(0, 10);
    const n = skills.length;

    pillEl.textContent = n + " × " + n + " top skills · " + fmtNum(co.postings_with_any_skill) + " / " + fmtNum(co.total_postings) + " tagged JDs";

    const shortLabels = skills.map(function (s) {
      return s
        .replace("TypeScript / Next.js / React", "TS / React")
        .replace("LangChain / LangGraph / MCP", "LangGraph / MCP")
        .replace("Kafka / Spark / Airflow / dbt", "Kafka / Spark")
        .replace("Kubernetes / Docker", "K8s / Docker")
        .replace("Azure / Azure OpenAI", "Azure OpenAI")
        .replace("AWS / Bedrock", "AWS / Bedrock")
        .replace("GCP / Vertex AI", "GCP / Vertex")
        .replace("Anthropic / Claude", "Claude")
        .replace("RAG / Vector Search", "RAG / Vector");
    });

    let activeMetric = "cond";
    let pinnedCell = { i: 0, j: Math.min(1, n - 1) };
    if (topPairs.length) {
      const ia = skills.indexOf(topPairs[0].skill_a);
      const ib = skills.indexOf(topPairs[0].skill_b);
      if (ia !== -1 && ib !== -1) pinnedCell = { i: ia, j: ib };
    }

    let maxOffCount = 1;
    let maxOffLift = 1;
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) {
        if (i === j) continue;
        if ((counts[i][j] || 0) > maxOffCount) maxOffCount = counts[i][j];
        if ((lifts[i][j] || 0) > maxOffLift) maxOffLift = lifts[i][j];
      }
    }

    function renderInspector(i, j, isPinned) {
      const a = skills[i];
      const b = skills[j];
      const coCnt = counts[i][j] || 0;
      const pBA = probs[i][j] || 0;
      const pAB = probs[j][i] || 0;
      const liftVal = lifts[i][j] || 0;
      const selfCell = i === j;
      const liftNote = selfCell
        ? "Diagonal total mentions"
        : liftVal >= 1.5
          ? "Strong positive pairing"
          : liftVal >= 1.0
            ? "Above-baseline co-occurrence"
            : "Below independent baseline";

      inspEl.innerHTML = [
        '<div class="insp-title">',
          '<span>' + esc(a) + (selfCell ? ' (Self Total)' : ' &rarr; ' + esc(b)) + '</span>',
          '<span style="font-family:var(--font-mono);font-size:11px;color:var(--ink-muted)">' + (isPinned ? "Pinned · click another cell to compare" : "Hover preview · click to pin") + '</span>',
        '</div>',
        '<div class="insp-grid">',
          '<div class="insp-stat"><div class="insp-k">Co-Mentions</div><div class="insp-v">' + fmtNum(coCnt) + '</div></div>',
          '<div class="insp-stat"><div class="insp-k">P(col | row)</div><div class="insp-v">' + pBA.toFixed(1) + '%</div></div>',
          '<div class="insp-stat"><div class="insp-k">P(row | col)</div><div class="insp-v">' + pAB.toFixed(1) + '%</div></div>',
          '<div class="insp-stat"><div class="insp-k">Lift (' + esc(liftNote.split(" ")[0]) + ')</div><div class="insp-v">' + liftVal.toFixed(2) + 'x</div></div>',
        '</div>'
      ].join("");
    }

    function cellStyle(i, j) {
      if (i === j) return "";
      let ratio = 0;
      if (activeMetric === "cond") {
        ratio = Math.min(1, (probs[i][j] || 0) / 90.0);
      } else if (activeMetric === "count") {
        ratio = Math.min(1, (counts[i][j] || 0) / maxOffCount);
      } else {
        ratio = Math.min(1, (lifts[i][j] || 0) / Math.max(maxOffLift, 1.5));
      }
      const pct = Math.round(8 + ratio * 74);
      const useAccent2 = activeMetric === "lift" && (lifts[i][j] || 0) >= 1.8;
      const baseVar = useAccent2 ? "var(--accent-2)" : "var(--accent)";
      const textColor = ratio > 0.56 ? "#ffffff" : "var(--ink)";
      return "background:color-mix(in srgb, " + baseVar + " " + pct + "%, var(--surface));color:" + textColor;
    }

    function cellText(i, j) {
      if (i === j) return fmtNum(counts[i][i]);
      if (activeMetric === "cond") return Math.round(probs[i][j] || 0) + "%";
      if (activeMetric === "count") return fmtNum(counts[i][j] || 0);
      return (lifts[i][j] || 0).toFixed(1) + "x";
    }

    function renderMatrix() {
      const thead = '<thead><tr><th class="row-hdr">Row A \\ Col B</th>' +
        shortLabels.map(function (lbl, idx) {
          return '<th title="' + esc(skills[idx]) + ' (' + fmtNum(counts[idx][idx]) + ' JDs)">' + esc(lbl) + '</th>';
        }).join("") +
        '</tr></thead>';

      const rowsHtml = skills.map(function (skillName, i) {
        const tds = skills.map(function (colName, j) {
          const isDiag = i === j;
          const isPinned = pinnedCell.i === i && pinnedCell.j === j;
          const cls = "matrix-cell" + (isDiag ? " diag" : "") + (isPinned ? " pinned" : "");
          const title = skillName + " + " + colName + ": " + fmtNum(counts[i][j]) + " co-mentions · P(col|row)=" + (probs[i][j] || 0).toFixed(1) + "% · Lift=" + (lifts[i][j] || 0).toFixed(2) + "x";
          return '<td class="' + cls + '" data-i="' + i + '" data-j="' + j + '" style="' + cellStyle(i, j) + '" title="' + esc(title) + '">' + cellText(i, j) + '</td>';
        }).join("");
        return '<tr><th class="row-hdr" title="' + esc(skillName) + '">' + esc(shortLabels[i]) + '</th>' + tds + '</tr>';
      }).join("");

      tableEl.innerHTML = thead + '<tbody>' + rowsHtml + '</tbody>';
      renderInspector(pinnedCell.i, pinnedCell.j, true);
    }

    tableEl.addEventListener("mouseover", function (e) {
      const td = e.target.closest("td.matrix-cell");
      if (!td) return;
      renderInspector(Number(td.getAttribute("data-i")), Number(td.getAttribute("data-j")), false);
    });

    tableEl.addEventListener("mouseleave", function () {
      renderInspector(pinnedCell.i, pinnedCell.j, true);
    });

    tableEl.addEventListener("click", function (e) {
      const td = e.target.closest("td.matrix-cell");
      if (!td) return;
      pinnedCell = { i: Number(td.getAttribute("data-i")), j: Number(td.getAttribute("data-j")) };
      renderMatrix();
    });

    switchEl.querySelectorAll("[data-metric]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        switchEl.querySelectorAll("[data-metric]").forEach(function (b) { b.classList.remove("active"); });
        btn.classList.add("active");
        activeMetric = btn.getAttribute("data-metric");
        renderMatrix();
      });
    });

    pairsTbody.innerHTML = topPairs.map(function (p, idx) {
      const liftCls = p.lift >= 1.8 ? "lift-badge strong" : "lift-badge";
      return [
        '<tr class="pair-row" data-a="' + esc(p.skill_a) + '" data-b="' + esc(p.skill_b) + '">',
          '<td style="font-family:var(--font-mono);color:var(--ink-muted)">' + (idx + 1) + '</td>',
          '<td><strong>' + esc(p.skill_a) + '</strong> <span style="color:var(--ink-faint)">+</span> <strong>' + esc(p.skill_b) + '</strong></td>',
          '<td style="font-family:var(--font-mono);font-weight:700">' + fmtNum(p.co_mentions) + '</td>',
          '<td style="font-family:var(--font-mono)">' + p.pct_of_a.toFixed(1) + '%</td>',
          '<td style="font-family:var(--font-mono)">' + p.pct_of_b.toFixed(1) + '%</td>',
          '<td><span class="' + liftCls + '">' + p.lift.toFixed(2) + 'x</span></td>',
        '</tr>'
      ].join("");
    }).join("");

    pairsTbody.addEventListener("click", function (e) {
      const tr = e.target.closest("tr.pair-row");
      if (!tr) return;
      const ia = skills.indexOf(tr.getAttribute("data-a"));
      const ib = skills.indexOf(tr.getAttribute("data-b"));
      if (ia !== -1 && ib !== -1) {
        pinnedCell = { i: ia, j: ib };
        renderMatrix();
      }
    });

    renderMatrix();
  })();

  // Longitudinal Market Velocity & Snapshot History
  (function renderVelocity() {
    const tr = DATA.trends;
    const badgesEl = document.getElementById("velocityBadges");
    const gridEl = document.getElementById("velocityDeltaGrid");
    const schedEl = document.getElementById("velocityScheduleSub");
    const sparkEl = document.getElementById("velocitySparkWrap");
    const tbodyEl = document.getElementById("velocityHistoryTbody");
    const moversEl = document.getElementById("velocityMoversPanel");

    if (!tr || !tr.series || !tr.series.length) {
      badgesEl.innerHTML = '<span class="status-pill status-err">No snapshots recorded</span>';
      gridEl.innerHTML = "";
      tbodyEl.innerHTML = '<tr><td colspan="5" style="color:var(--ink-muted)">Run scripts/record_snapshot.py to initialize longitudinal history.</td></tr>';
      moversEl.innerHTML = '<div class="panel-head"><h3 class="panel-title">Week-over-Week Movers</h3></div><p class="sec-note">Awaiting initial baseline snapshot.</p>';
      return;
    }

    const isBaseline = tr.mode === "baseline_established";
    const deltas = tr.deltas || {};
    const latest = tr.series[tr.series.length - 1];
    schedEl.textContent = tr.cron_schedule || "Every Monday at 14:00 UTC (cron: 0 14 * * 1)";

    function fmtSigned(n, prefix) {
      if (n == null) return "—";
      const sign = n > 0 ? "+" : n < 0 ? "-" : "";
      return sign + (prefix || "") + Math.abs(Number(n)).toLocaleString("en-US");
    }

    function deltaClass(n) {
      if (n == null || n === 0) return "delta-flat";
      return n > 0 ? "delta-pos" : "delta-neg";
    }

    badgesEl.innerHTML = [
      '<span class="status-pill status-ok">' + (isBaseline ? "Baseline Established" : "WoW Deltas Active") + '</span>',
      '<span class="meta-pill" style="font-family:var(--font-mono);font-size:11.5px">Snapshots: ' + fmtNum(tr.snapshot_count) + '</span>',
      '<span class="meta-pill" style="font-family:var(--font-mono);font-size:11.5px">' +
        (tr.previous_date ? esc(tr.previous_date) + " &rarr; " + esc(tr.latest_date) : "Baseline: " + esc(tr.latest_date)) +
      '</span>'
    ].join("");

    const postSub = isBaseline
      ? '<span class="delta-flat">0 WoW · baseline anchor</span>'
      : '<span class="' + deltaClass(deltas.postings_delta) + '">' + fmtSigned(deltas.postings_delta) +
        (deltas.postings_delta_pct != null ? ' (' + fmtSigned(deltas.postings_delta_pct) + '%)' : '') + ' vs. ' + esc(tr.previous_date) + '</span>';

    const compSub = isBaseline
      ? '<span class="delta-flat">0 WoW · baseline anchor</span>'
      : '<span class="' + deltaClass(deltas.companies_delta) + '">' + fmtSigned(deltas.companies_delta) +
        (deltas.companies_delta_pct != null ? ' (' + fmtSigned(deltas.companies_delta_pct) + '%)' : '') + ' vs. ' + esc(tr.previous_date) + '</span>';

    const medSub = isBaseline
      ? '<span class="delta-flat">$0 WoW · baseline anchor</span>'
      : '<span class="' + deltaClass(deltas.median_usd_delta) + '">' + fmtSigned(deltas.median_usd_delta, "$") + ' vs. ' + esc(tr.previous_date) + '</span>';

    gridEl.innerHTML = [
      '<div class="delta-tile"><div class="delta-lbl">Tracked AI Postings</div><div class="delta-val">' + fmtNum(latest.postings) + '</div><div class="delta-sub">' + postSub + '</div></div>',
      '<div class="delta-tile"><div class="delta-lbl">Unique Employers</div><div class="delta-val">' + fmtNum(latest.unique_companies) + '</div><div class="delta-sub">' + compSub + '</div></div>',
      '<div class="delta-tile"><div class="delta-lbl">Median Disclosed USD</div><div class="delta-val">' + fmtUsd(latest.median_usd) + '</div><div class="delta-sub">' + medSub + '</div></div>',
      '<div class="delta-tile"><div class="delta-lbl">Automated Cron</div><div class="delta-val">Mon 14:00</div><div class="delta-sub"><span class="delta-flat">UTC · weekly archive</span></div></div>'
    ].join("");

    if (tr.series.length >= 2) {
      const vals = tr.series.map(function (pt) { return pt.postings || 0; });
      const minV = Math.min.apply(null, vals);
      const maxV = Math.max.apply(null, vals);
      const span = Math.max(maxV - minV, 1);
      const pts = tr.series.map(function (pt, idx) {
        const x = 28 + (idx / Math.max(tr.series.length - 1, 1)) * 444;
        const y = 78 - (((pt.postings || 0) - minV) / span) * 52;
        return { x: x.toFixed(1), y: y.toFixed(1), d: pt.date, v: pt.postings };
      });
      const poly = pts.map(function (p) { return p.x + "," + p.y; }).join(" ");
      sparkEl.innerHTML = [
        '<svg class="spark-svg" viewBox="0 0 500 100" role="img" aria-label="AI postings trend over recorded snapshots">',
          '<polyline fill="none" stroke="var(--accent)" stroke-width="2.5" points="' + poly + '" />',
          pts.map(function (p) {
            return '<circle cx="' + p.x + '" cy="' + p.y + '" r="4" fill="var(--accent)" />' +
              '<text x="' + p.x + '" y="95" text-anchor="middle" fill="var(--ink-faint)" font-family="var(--font-mono)" font-size="9.5">' + esc(p.d.slice(5)) + '</text>';
          }).join(""),
        '</svg>'
      ].join("");
    } else {
      sparkEl.innerHTML = "";
    }

    tbodyEl.innerHTML = tr.series.slice().reverse().map(function (pt) {
      const stacksStr = (pt.top_stacks || []).slice(0, 3).map(function (s) {
        return esc(s.stack) + " (" + fmtNum(s.count) + ")";
      }).join(" · ");
      return [
        '<tr>',
          '<td style="font-family:var(--font-mono);font-weight:700">' + esc(pt.date) + '</td>',
          '<td style="font-family:var(--font-mono)">' + fmtNum(pt.postings) + '</td>',
          '<td style="font-family:var(--font-mono)">' + fmtNum(pt.unique_companies) + '</td>',
          '<td style="font-family:var(--font-mono)">' + fmtUsd(pt.median_usd) + '</td>',
          '<td style="font-size:12px;color:var(--ink-muted)">' + (stacksStr || "—") + '</td>',
        '</tr>'
      ].join("");
    }).join("");

    if (isBaseline) {
      moversEl.innerHTML = [
        '<div class="panel-head"><h3 class="panel-title">Week-over-Week Velocity Ledger</h3><span class="panel-sub">Baseline ready</span></div>',
        '<p class="sec-note" style="margin-bottom:12px">Initial canonical baseline captured on <strong>' + esc(tr.latest_date) + '</strong>. Starting with the next scheduled Monday refresh (<code>0 14 * * 1</code>), this panel automatically ranks:</p>',
        '<div class="kv-row"><span>Fastest-Rising Cloud &amp; AI Stacks</span><span class="kv-num">Armed</span></div>',
        '<div class="kv-row"><span>Fastest-Rising Job Families</span><span class="kv-num">Armed</span></div>',
        '<div class="kv-row"><span>New Top Hiring Companies</span><span class="kv-num">Armed</span></div>',
        '<div class="kv-row"><span>Median USD Salary Shift</span><span class="kv-num">Armed</span></div>',
        '<p style="margin:12px 0 0;font-size:12px;color:var(--ink-muted)">Archive path: <code>data/history/' + esc(tr.latest_date) + '.json</code> &rarr; <code>data/trend_deltas.json</code></p>'
      ].join("");
    } else {
      const risingStacks = (deltas.fastest_rising_stacks || []).slice(0, 5);
      const risingFams = (deltas.fastest_rising_families || []).slice(0, 4);
      const newCos = (deltas.new_top_companies || []).slice(0, 5);
      moversEl.innerHTML = [
        '<div class="panel-head"><h3 class="panel-title">Week-over-Week Movers</h3><span class="panel-sub">' + esc(tr.previous_date) + ' &rarr; ' + esc(tr.latest_date) + '</span></div>',
        '<div class="mini-box" style="margin-bottom:10px"><h4>Fastest-Rising Stacks</h4>' +
          (risingStacks.length
            ? risingStacks.map(function (m) {
                return '<div class="kv-row"><span>' + esc(m.name) + '</span><span class="kv-num delta-pos">+' + fmtNum(m.delta) + ' (' + fmtNum(m.current) + ')</span></div>';
              }).join("")
            : '<div class="kv-row"><span>No positive stack shifts</span><span class="kv-num">0</span></div>') +
        '</div>',
        '<div class="mini-box" style="margin-bottom:10px"><h4>Fastest-Rising Job Families</h4>' +
          (risingFams.length
            ? risingFams.map(function (m) {
                return '<div class="kv-row"><span>' + esc(m.name) + '</span><span class="kv-num delta-pos">+' + fmtNum(m.delta) + ' (' + fmtNum(m.current) + ')</span></div>';
              }).join("")
            : '<div class="kv-row"><span>No positive family shifts</span><span class="kv-num">0</span></div>') +
        '</div>',
        '<div class="mini-box"><h4>New Top Hiring Companies</h4>' +
          (newCos.length
            ? newCos.map(function (c) {
                return '<div class="kv-row"><span>' + esc(c.company) + '</span><span class="kv-num">' + fmtNum(c.ai_postings) + ' roles</span></div>';
              }).join("")
            : '<div class="kv-row"><span>No new entrants in top 20</span><span class="kv-num">—</span></div>') +
        '</div>'
      ].join("");
    }
  })();

  // Live Postings Explorer Table
  const POSTINGS = DATA.postings || [];
  let sortKey = "md";
  let sortDir = -1;
  let currentPage = 1;
  const PAGE_SIZE = 35;

  function populateSelect(id, values) {
    const sel = document.getElementById(id);
    const uniq = Array.from(new Set(values.filter(Boolean))).sort();
    uniq.forEach(function (v) {
      const opt = document.createElement("option");
      opt.value = v;
      opt.textContent = v;
      sel.appendChild(opt);
    });
  }
  populateSelect("filterFamily", POSTINGS.map(function (p) { return p.f; }));
  populateSelect("filterVertical", POSTINGS.map(function (p) { return p.v; }));
  populateSelect("filterRegion", POSTINGS.map(function (p) { return p.r; }));
  populateSelect("filterWorkMode", POSTINGS.map(function (p) { return p.w; }));

  function formatSalaryCell(p) {
    if (!p.mn || !p.mx) return '<span class="sal-empty">Not disclosed</span>';
    const cur = (p.cu || "USD").toUpperCase();
    const sym = cur === "USD" ? "$" : cur === "EUR" ? "€" : cur === "GBP" ? "£" : cur + " ";
    return sym + fmtNum(p.mn) + " – " + sym + fmtNum(p.mx);
  }

  function renderJobsTable() {
    const q = document.getElementById("jobSearch").value.trim().toLowerCase();
    const fam = document.getElementById("filterFamily").value;
    const vert = document.getElementById("filterVertical").value;
    const reg = document.getElementById("filterRegion").value;
    const wm = document.getElementById("filterWorkMode").value;
    const salOnly = document.getElementById("filterSalaryOnly").checked;

    const filtered = POSTINGS.filter(function (p) {
      if (fam && p.f !== fam) return false;
      if (vert && p.v !== vert) return false;
      if (reg && p.r !== reg) return false;
      if (wm && p.w !== wm) return false;
      if (salOnly && !p.md) return false;
      if (!q) return true;
      return (p.c + " " + p.t + " " + p.l + " " + p.s + " " + p.v + " " + p.f).toLowerCase().indexOf(q) !== -1;
    });

    filtered.sort(function (a, b) {
      if (sortKey === "md") {
        const av = a.md || -1;
        const bv = b.md || -1;
        if (av !== bv) return (av - bv) * sortDir;
        return a.c.localeCompare(b.c);
      }
      const av = String(a[sortKey] || "").toLowerCase();
      const bv = String(b[sortKey] || "").toLowerCase();
      return av.localeCompare(bv) * sortDir;
    });

    const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
    if (currentPage > totalPages) currentPage = totalPages;
    const start = (currentPage - 1) * PAGE_SIZE;
    const slice = filtered.slice(start, start + PAGE_SIZE);

    document.getElementById("tableCount").textContent =
      "Showing " + fmtNum(slice.length) + " of " + fmtNum(filtered.length) + " matching postings (" + fmtNum(POSTINGS.length) + " total in SQLite)";
    document.getElementById("pagerInfo").textContent = "Page " + currentPage + " of " + totalPages;
    document.getElementById("prevPage").disabled = currentPage <= 1;
    document.getElementById("nextPage").disabled = currentPage >= totalPages;

    const tbody = document.getElementById("jobsTbody");
    if (!slice.length) {
      tbody.innerHTML = '<tr><td colspan="6" style="color:var(--ink-muted);padding:20px">No postings match the active filters.</td></tr>';
      return;
    }

    tbody.innerHTML = slice.map(function (p) {
      const code = (p.f || "").split("·")[0].trim();
      const rest = ((p.f || "").split("·")[1] || "").trim();
      const titleHtml = p.u
        ? '<a class="job-link" href="' + esc(p.u) + '" target="_blank" rel="noopener noreferrer">' + esc(p.t) + '</a>'
        : '<span>' + esc(p.t) + '</span>';
      return [
        '<tr>',
          '<td><div class="co-name">' + esc(p.c) + '</div><span class="src-tag">' + esc(p.s) + (p.d ? " · " + esc(p.d) : "") + '</span></td>',
          '<td>' + titleHtml + '<div class="src-tag">' + esc(p.n) + (p.l ? " · " + esc(p.l) : "") + '</div></td>',
          '<td><span class="fam-code">' + esc(code) + '</span><div class="src-tag">' + esc(rest) + '</div></td>',
          '<td>' + esc(p.v) + '</td>',
          '<td><div>' + esc(p.r) + '</div><span class="src-tag">' + esc(p.w) + '</span></td>',
          '<td class="sal-cell">' + formatSalaryCell(p) + '</td>',
        '</tr>'
      ].join("");
    }).join("");
  }

  ["jobSearch", "filterFamily", "filterVertical", "filterRegion", "filterWorkMode", "filterSalaryOnly"].forEach(function (id) {
    document.getElementById(id).addEventListener("input", function () {
      currentPage = 1;
      renderJobsTable();
    });
    document.getElementById(id).addEventListener("change", function () {
      currentPage = 1;
      renderJobsTable();
    });
  });

  document.getElementById("resetFilters").addEventListener("click", function () {
    document.getElementById("jobSearch").value = "";
    document.getElementById("filterFamily").value = "";
    document.getElementById("filterVertical").value = "";
    document.getElementById("filterRegion").value = "";
    document.getElementById("filterWorkMode").value = "";
    document.getElementById("filterSalaryOnly").checked = false;
    currentPage = 1;
    renderJobsTable();
  });

  document.querySelectorAll("#postings th[data-sort]").forEach(function (th) {
    th.addEventListener("click", function () {
      const k = th.getAttribute("data-sort");
      if (sortKey === k) { sortDir *= -1; } else { sortKey = k; sortDir = k === "md" ? -1 : 1; }
      currentPage = 1;
      renderJobsTable();
    });
  });

  document.getElementById("prevPage").addEventListener("click", function () {
    if (currentPage > 1) { currentPage--; renderJobsTable(); }
  });
  document.getElementById("nextPage").addEventListener("click", function () {
    currentPage++;
    renderJobsTable();
  });

  renderJobsTable();

  // Coverage Receipts & Negative Evidence
  const receipts = DATA.all_market.source_receipts || [];
  document.getElementById("receiptsTbody").innerHTML = receipts.map(function (r) {
    const ok = r.status === "ok";
    const statusLabel = ok ? "200 OK" : (r.status + (r.http_status ? " (" + r.http_status + ")" : ""));
    return [
      '<tr>',
        '<td><strong>' + esc(r.source_name) + '</strong></td>',
        '<td><span class="status-pill ' + (ok ? "status-ok" : "status-err") + '">' + esc(statusLabel) + '</span></td>',
        '<td style="font-family:var(--font-mono)">' + fmtNum(r.raw_items_scanned) + '</td>',
        '<td style="font-family:var(--font-mono)">' + fmtNum(r.ai_jobs_matched) + '</td>',
        '<td style="font-family:var(--font-mono)">' + fmtNum(r.jds_with_text) + '</td>',
        '<td style="font-family:var(--font-mono)">' + (r.elapsed_ms ? Math.round(r.elapsed_ms) + " ms" : "—") + '</td>',
      '</tr>'
    ].join("");
  }).join("");

  document.getElementById("negativeEvidencePanel").innerHTML = [
    '<div class="panel-head"><h3 class="panel-title">Negative Evidence Ledger</h3><span class="panel-sub">Honest audit bounds</span></div>',
    '<div class="kv-row"><span>All-Market Blocked Sources</span><span class="kv-num">' + fmtNum(amCov.sources_blocked_or_error) + ' / ' + fmtNum(amCov.sources_audited) + ' (The Muse HTTP 403)</span></div>',
    '<div class="kv-row"><span>Fortune 1000 Verified 0 AI Roles</span><span class="kv-num">' + fmtNum(f1Cov.companies_zero_ai_roles) + ' companies</span></div>',
    '<div class="kv-row"><span>Fortune 1000 Blocked Anti-Bot</span><span class="kv-num">' + fmtNum(f1Cov.companies_blocked_antibot) + ' companies</span></div>',
    '<div class="kv-row"><span>Fortune 1000 Unsupported ATS</span><span class="kv-num">' + fmtNum(f1Cov.companies_unsupported_ats) + ' companies</span></div>',
    '<div class="kv-row"><span>Fortune 1000 No Public ATS Found</span><span class="kv-num">' + fmtNum(f1Cov.companies_no_public_ats_found) + ' companies</span></div>',
    '<p style="margin:14px 0 0;font-size:12.5px;color:var(--ink-muted)">Startup ATS baseline SQLite SHA-256:<br><span class="sha-code">' +
      esc(st.expansion_sqlite_sha256 || "8a7f48965217673224aeae78ccdd8fce76746f4a915d877748116c3655bc095b") +
    '</span></p>'
  ].join("");

  document.getElementById("footerBuildInfo").textContent =
    "Snapshot: " + (DATA.analytics_generated_at || DATA.built_at_utc).slice(0, 19).replace("T", " ") + " UTC · F1000 mode: " + DATA.f1000_source_mode;
})();
</script>
</body>
</html>
"""


def _format_bytes(num_bytes: int | None) -> str:
    if num_bytes is None or num_bytes < 0:
        return "—"
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def render_open_data_bar(manifest_path: Path = MANIFEST_PATH) -> str:
    csv_size = "—"
    csv_rows = 0
    csv_sha = ""
    json_size = "—"
    json_sha = ""
    atom_size = "—"
    atom_rows = 0
    atom_sha = ""
    manifest_size = "—"
    manifest_schema = "all_market_ai_jobs.feeds.v1"

    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest_schema = str(manifest.get("schema", manifest_schema))
        manifest_size = _format_bytes(manifest_path.stat().st_size)
        for entry in manifest.get("files", []):
            name = entry.get("name", "")
            if name == "all_market_ai_jobs.csv":
                csv_size = _format_bytes(entry.get("byte_size"))
                csv_rows = int(entry.get("row_count") or 0)
                csv_sha = str(entry.get("sha256", ""))[:12]
            elif name == "all_market_summary.json":
                json_size = _format_bytes(entry.get("byte_size"))
                json_sha = str(entry.get("sha256", ""))[:12]
            elif name == "ai_jobs_feed.xml":
                atom_size = _format_bytes(entry.get("byte_size"))
                atom_rows = int(entry.get("row_count") or 0)
                atom_sha = str(entry.get("sha256", ""))[:12]

    rows_label = f"{csv_rows:,} rows" if csv_rows else "live rows"
    atom_label = f"latest {atom_rows:,}" if atom_rows else "latest 100"
    csv_meta = f"{rows_label} · {csv_size}" + (f" · sha256:{csv_sha}" if csv_sha else "")
    json_meta = f"API summary · {json_size}" + (f" · sha256:{json_sha}" if json_sha else "")
    atom_meta = f"{atom_label} · {atom_size}" + (f" · sha256:{atom_sha}" if atom_sha else "")
    man_meta = f"{manifest_schema} · {manifest_size}"

    return (
        '<aside class="open-data-bar" id="openDataBar" aria-label="Open Data Downloads">'
        '<div class="open-data-head">'
        '<span class="open-data-kicker">Open Data Downloads · Schema-Versioned Public Feeds</span>'
        '<span class="open-data-title">Direct CSV, Compact JSON API, Atom 1.0 RSS &amp; SHA-256 Manifest</span>'
        '<span class="open-data-sub">Static GitHub Pages endpoints · zero auth · refreshed every Monday 14:00 UTC</span>'
        "</div>"
        '<div class="open-data-links">'
        '<a class="dl-card" href="exports/all_market_ai_jobs.csv" download>'
        '<span class="dl-badge">CSV</span>'
        '<span class="dl-info">'
        '<span class="dl-name">all_market_ai_jobs.csv</span>'
        f'<span class="dl-meta">{csv_meta}</span>'
        "</span></a>"
        '<a class="dl-card" href="exports/all_market_summary.json">'
        '<span class="dl-badge json">JSON</span>'
        '<span class="dl-info">'
        '<span class="dl-name">all_market_summary.json</span>'
        f'<span class="dl-meta">{json_meta}</span>'
        "</span></a>"
        '<a class="dl-card" href="exports/ai_jobs_feed.xml">'
        '<span class="dl-badge rss">ATOM RSS</span>'
        '<span class="dl-info">'
        '<span class="dl-name">ai_jobs_feed.xml</span>'
        f'<span class="dl-meta">{atom_meta}</span>'
        "</span></a>"
        '<a class="dl-card" href="exports/feed_manifest.json">'
        '<span class="dl-badge sha">SHA-256</span>'
        '<span class="dl-info">'
        '<span class="dl-name">feed_manifest.json</span>'
        f'<span class="dl-meta">{man_meta}</span>'
        "</span></a>"
        '<a class="dl-card" href="digest.html">'
        '<span class="dl-badge">DIGEST</span>'
        '<span class="dl-info">'
        '<span class="dl-name">Market Pulse Digest</span>'
        '<span class="dl-meta">2-page print / PDF brief</span>'
        "</span></a>"
        '<a class="dl-card" href="interviews.html">'
        '<span class="dl-badge">LAB</span>'
        '<span class="dl-info">'
        '<span class="dl-name">12-Track Interview Simulator</span>'
        '<span class="dl-meta">JF01–JF12 · 5-round drill packs</span>'
        "</span></a>"
        '<a class="dl-card" href="comp-benchmark.html">'
        '<span class="dl-badge">COMP</span>'
        '<span class="dl-info">'
        '<span class="dl-name">Compensation Benchmark</span>'
        '<span class="dl-meta">Live USD salary bands &amp; percentiles</span>'
        "</span></a>"
        '<a class="dl-card" href="skills.html">'
        '<span class="dl-badge">STACK</span>'
        '<span class="dl-info">'
        '<span class="dl-name">Skills &amp; Co-Occurrence Matrix</span>'
        '<span class="dl-meta">Live stack frequency &amp; pay premiums</span>'
        "</span></a>"
        '<a class="dl-card" href="matcher.html">'
        '<span class="dl-badge">MATCH</span>'
        '<span class="dl-info">'
        '<span class="dl-name">Profile-to-Live-Job Matcher</span>'
        '<span class="dl-meta">Top-30 live role ranking &amp; outreach pitch</span>'
        "</span></a>"
        '<a class="dl-card" href="trends.html">'
        '<span class="dl-badge">TRENDS</span>'
        '<span class="dl-info">'
        '<span class="dl-name">Longitudinal Market Trends</span>'
        '<span class="dl-meta">5-snapshot velocity &amp; niche-track expansion</span>'
        "</span></a>"
        '<a class="dl-card" href="open-data.html">'
        '<span class="dl-badge">SHA-256</span>'
        '<span class="dl-info">'
        '<span class="dl-name">Open-Data &amp; Reproducibility Hub</span>'
        '<span class="dl-meta">Checksums, schema reference &amp; verification snippets</span>'
        "</span></a>"
        '<a class="dl-card" href="cross-census.html">'
        '<span class="dl-badge">COMPARE</span>'
        '<span class="dl-info">'
        '<span class="dl-name">F1000 vs. Open-Market Cross-Census</span>'
        '<span class="dl-meta">Side-by-side pay gap, JF01-JF12, stack &amp; compliance</span>'
        "</span></a>"
        '<a class="dl-card" href="negotiation.html">'
        '<span class="dl-badge">OFFERS</span>'
        '<span class="dl-info">'
        '<span class="dl-name">Multi-Offer Negotiation Planner</span>'
        '<span class="dl-meta">Offer A/B/C total-comp comparator &amp; counter-offer drafter</span>'
        "</span></a>"
        '<a class="dl-card" href="employers.html">'
        '<span class="dl-badge">873 COs</span>'
        '<span class="dl-info">'
        '<span class="dl-name">All-873 Employer Directory &amp; Remote Board</span>'
        '<span class="dl-meta">Searchable employers, open-role drawers, outreach pitches &amp; CSV</span>'
        "</span></a>"
        "</div>"
        "</aside>"
    )


def build_web_atlas(out_path: Path = OUT_HTML) -> Path:
    payload = build_payload()
    raw_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__OPEN_DATA_BAR__", render_open_data_bar()).replace("__ATLAS_JSON__", raw_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8", newline="\n")
    print(
        f"[OK] Wrote {out_path} ({len(html):,} bytes, "
        f"{len(payload['profiles'])} profiles, {len(payload['postings'])} live postings)"
    )
    return out_path


if __name__ == "__main__":
    build_web_atlas()
