# Master AI Job Profiles Atlas: End-to-End Catalog of All 17 AI Career Tracks

**Edition:** December 26, 2026 (UTC)  
**Empirical Grounding:** Unified synthesis across three verified live datasets:
1. **Startup ATS Universe (`ai-engineering-portfolio` + `ai-market-intelligence-atlas`):** `3,341` baseline postings (`389` Ashby/Greenhouse/Lever boards; `expansion.sqlite` SHA-256 `8a7f48965217673224aeae78ccdd8fce76746f4a915d877748116c3655bc095b` verified unmodified) + `21,328` Wave 5 live ATS postings (`346` boards).
2. **Fortune 1000 Live Audit (`fortune-1000-ai-jobs`):** `1,000 / 1,000` Fortune 1000 companies audited (`95` verified public JSON ATS boards, `129` live AI postings, `80` full JDs, `0` remaining in Workday maintenance, \$209,080 median USD base midpoint).
3. **All-Market Open Census (`all-market-ai-jobs`):** `4,254` live jobs scanned across `8` company-agnostic public APIs → `357` deduplicated AI postings (`100%` full JDs) across `246` unique employers (`79.3%` single-role long tail, \$185,000 median USD base midpoint).

---

## How to Use This Atlas

Every AI role in the 2026 economy falls into one of **17 distinct job profiles**:
- **12 Technical & Engineering Job Families (`JF01`–`JF12`)** — directly measured across our live job corpora.
- **5 Non-Engineering, Executive & Public-Sector AI Tracks (`NE01`–`NE05`)** — covering leadership, legal/IP, procurement/FinOps, workforce enablement/UX, and cleared defense/national labs.

For each profile, you get: what they actually build or own, how the role differs across **Startups vs. Fortune 1000 vs. Open Market**, the exact technical or regulatory stack, observed USD base salary bands, typical interview loop, and the concrete portfolio proof that earns offers.

---

## Part I: The 12 Technical & Engineering AI Job Families (`JF01`–`JF12`)

### JF01 · Frontier Research & Pre-Training
- **Plain-English Role:** Invents new model architectures, scaling laws, multimodal representations, and pre-training recipes on massive GPU clusters.
- **Live Employers Observed:** OpenAI, Anthropic, Google DeepMind, xAI, Mistral.ai, Salesforce AI Research (`\$117.2k–\$313.7k`), Varian/Siemens Healthineers (`Foundation AI Research Scientist`, `\$132.5k–\$182.2k`), FutureSearch (`\$160k–\$250k`).
- **Market Split:** Tiny share of total headcount (`2.5%` open market, `4.0%` Fortune 1000), overwhelmingly concentrated in frontier labs and a handful of corporate research divisions.
- **Core Stack:** PyTorch, JAX, Megatron-LM, FSDP, NCCL, custom attention/MoE kernels, distributed data curation.
- **Observed USD Base:** `\$173k–\$200k` median outside frontier labs; `\$250k–\$450k+` base + large equity at frontier labs.
- **Interview Loop:** Paper deep-dive, live PyTorch architecture implementation, scaling/math derivation, research taste.
- **Portfolio Proof:** Reproducible training/ablation notebooks, interpretability probes, or published benchmarks with clear negative controls.

### JF02 · Post-Training, RL & Alignment
- **Plain-English Role:** Turns raw base models into reliable, domain-specialized assistants using supervised fine-tuning (SFT), RLHF, DPO/GRPO, synthetic data, and automated grading harnesses.
- **Live Employers Observed:** Frontier labs, Varian Medical Systems (`AI/ML Scientist – RL, Simulation & Optimization`, `\$154.5k–\$212.4k`), Salesforce (`Lead AI Engineer - Agent Optimization & RL`, `\$172.5k–\$260.1k`), EU/US applied model labs.
- **Market Split:** Fast-growing niche (`1.6%` F1000, `2.0%` open market, much higher inside AI labs). In enterprises, this role focuses heavily on **domain evals and reward modeling** rather than raw RLHF infrastructure.
- **Core Stack:** PyTorch, TRL, Verl/OpenRLHF, LoRA/QLoRA, Hugging Face, LLM-as-a-judge calibration, synthetic preference generation.
- **Observed USD Base:** `\$201,751` F1000 median midpoint (`\$155k–\$260k` typical senior range).
- **Interview Loop:** Eval harness design, reward-hacking diagnosis, preference dataset curation, live Python/PyTorch debugging.
- **Portfolio Proof:** `dataforge-align` — deterministic preference dataset pipeline, DPO/LoRA recipes, and regression-blocking eval harness.

### JF03 · Applied AI, RAG & Data Science
- **Plain-English Role:** The workhorse of the AI economy — builds retrieval-augmented generation (RAG), search, forecasting, classification, and LLM-powered features that ship directly to internal or external users.
- **Live Employers Observed:** Capital One (`MLE 4/5`, `\$197.3k–\$262.4k`), McKesson (`Lead Data Scientist`, `\$155.3k–\$258.8k`), Reddit (`\$185.8k–\$260.1k`), CrowdStrike (`\$160k–\$260k`), Descript (`\$200k–\$250k`), Ford (`Manufacturing Data Scientist`), Cummins, Dollar General, Hormel Foods.
- **Market Split:** **#1 job family in every market** — `67.5%` of Fortune 1000 AI roles and `38.9%` of open-market AI roles. In the open market (`79.3%` single-role employers), this role frequently expects **full-stack TypeScript/React + Python**.
- **Core Stack:** Python, AWS Bedrock / Azure OpenAI / GCP Vertex, Anthropic Claude / OpenAI, hybrid BM25 + vector search (pgvector/Qdrant/Elasticsearch), Databricks, Snowflake, TypeScript/Next.js (open market).
- **Observed USD Base:** `\$195,000` open-market median; `\$209,125` Fortune 1000 median.
- **Interview Loop:** RAG failure-mode diagnosis (chunking, hallucination, reranking), SQL/Python coding, product metrics & A/B testing.
- **Portfolio Proof:** `vericite-rag` — hybrid retrieval with sentence-level citation verification, abstention on unsupported claims, and deterministic evals.

### JF04 · Agents & Autonomous Coding
- **Plain-English Role:** Builds multi-step tool-using AI agents, execution sandboxes, context managers, and automated workflow orchestrators that take real actions inside software, SOCs, or ERPs.
- **Live Employers Observed:** TRM Labs (`AI Agent Engineer`, `\$200k–\$275k`), Clera (`Founding Harness Engineer`), Joulent (`AI Engineer, Company Brain`, `\$175k–\$230k`), Nordstrom (`Sr. Security Engineer, Agentic AI & Automation`), McKesson (`Director, AI Automation & Agentic Solutions`), Bayer/Monsanto (`SAP BTP Development Architect – AI & Agentic`), Honeywell, Chubb.
- **Market Split:** Explosive growth — **`15.1%` of open-market AI roles** (#2 family!) and `9.3%` of Fortune 1000 roles. Splits into two sub-tiers: low-code/workflow automation (`n8n`/`Zapier`/`\$100k–\$140k`) and production agent harness engineering (`MCP`/`LangGraph`/sandboxes/`\$175k–\$275k`).
- **Core Stack:** Python, TypeScript, Anthropic Claude / Claude Code, MCP (Model Context Protocol), LangGraph, tool sandboxing, deterministic replay tests, SAP BTP / ServiceNow / Slack connectors.
- **Observed USD Base:** Wide bimodal spread (`\$133,750` overall open-market median due to workflow admin roles; `\$175k–\$275k` for senior agent harness engineers).
- **Interview Loop:** Design a bounded tool-calling loop with retries, idempotency, permissions, cost caps, and automated trajectory evals.
- **Portfolio Proof:** `ai-platform-mesh` — multi-step control plane with deterministic policy replay, CI release gates, and per-tenant budget guardrails.

### JF05 · Inference, Serving & AI Platform
- **Plain-English Role:** Owns the internal or external hosting plane that serves models reliably at low latency and controlled GPU cost — routing, batching, caching, observability, and multi-cloud failover.
- **Live Employers Observed:** Capital One (`AI Engineer 5: FM Hosting, LLM Inference`, `\$229.9k–\$262.4k`), Nebius (`Sr. Systems SWE, GPU Compute`, `\$170k–\$300k`), Reddit (`ML Platform Engineer`, `\$185.8k–\$260.1k`), Honeywell (`Sr. AI Platform Engineer`), Ocwen (`Director, AI Platform`), Nordstrom (`Sr. AI Architect`).
- **Market Split:** **`5.9%` open market, `9.3%` Fortune 1000 — and #1 highest-paid family in the Fortune 1000 (`\$246,150` median base)** because downtime or runaway token bills hit the P&L directly.
- **Core Stack:** vLLM, SGLang, TensorRT-LLM, Kubernetes, Ray, Docker, Prometheus/OpenTelemetry, AWS/Azure/GCP GPU orchestration, FinOps rate-limiting.
- **Observed USD Base:** `\$246,150` Fortune 1000 median (`\$200k–\$300k` senior/staff range).
- **Interview Loop:** KV-cache math, TTFT vs. TPOT tradeoffs, continuous batching, autoscaling GPU pools, incident postmortem / war-room debugging.
- **Portfolio Proof:** `inferlens-bench` + `ai-platform-mesh` — live TTFT/throughput benchmarking, quantization tradeoffs, and per-tenant FinOps guardrails.

### JF06 · GPU Kernels, Compilers & Training Infra
- **Plain-English Role:** Writes low-level CUDA, Triton, MLIR, and C++ kernels plus distributed networking (NCCL/InfiniBand) so training and inference run at maximum hardware utilization.
- **Live Employers Observed:** NVIDIA (`CUDA Python Technical Product Manager`), Nebius, frontier labs, inference engine startups (Modal, Fireworks, Together, Modular).
- **Market Split:** Ultra-specialized (`0.6%` open market; concentrated in chipmakers, GPU clouds, and frontier labs).
- **Core Stack:** CUDA, CUTLASS, Triton, C++20, MLIR/LLVM, PTX, NCCL, Nsight Compute profiling.
- **Observed USD Base:** `\$220k–\$350k+` base (often `\$400k–\$800k+` total comp at NVIDIA and frontier labs).
- **Interview Loop:** Roofline analysis, shared-memory bank conflicts, fused FlashAttention/GEMM kernel optimization, live C++/CUDA debugging.
- **Portfolio Proof:** Custom Triton/CUDA kernel benchmarks with verified Nsight roofline speedups over naive PyTorch baselines.

### JF07 · AI Hardware & Custom Silicon
- **Plain-English Role:** Architects next-generation AI accelerators, chiplets, HBM memory subsystems, optical interconnects, and edge NPUs from RTL to silicon bring-up.
- **Live Employers Observed:** NVIDIA, AMD, Broadcom, Google TPU, AWS Annapurna, Cerebras, Groq, Etched, Tenstorrent, European edge-AI hardware teams (`0.8%` open market).
- **Core Stack:** SystemVerilog/RTL, UVM verification, Chisel, thermal/power modeling, HBM3e/PCIe Gen6/UCIe, hardware-software co-design.
- **Observed USD Base:** `\$190k–\$300k+` base.
- **Interview Loop:** Microarchitecture design (systolic arrays, SRAM vs. HBM bandwidth), timing closure, RTL/UVM verification.
- **Portfolio Proof:** Open-source RTL accelerator simulation, systolic-array throughput/power estimator, or hardware-aware quantization co-design study.

### JF08 · Robotics & Physical AI
- **Plain-English Role:** Connects perception, vision-language-action (VLA) policies, simulation, and real-time control loops to physical robots, autonomous vehicles, drones, rockets, and surgical/imaging devices.
- **Live Employers Observed:** Varian/Siemens Healthineers (`Physical AI, Autonomous Systems`, `\$159k–\$218.6k`; `Principal Robotics Scientist`, `\$170.4k–\$234.3k`), Isar Aerospace (`6` roles), Agile Robots SE (`3`), Batch Robotics GmbH (`3`), Chooch AI (hospital computer vision), Waymo, Figure, Physical Intelligence.
- **Market Split:** **`7.3%` of open-market AI roles** (huge European & industrial footprint!) and `2.3%` of Fortune 1000 roles (MedTech + automotive).
- **Core Stack:** C++, Python, ROS 2, MuJoCo / Isaac Sim, PyTorch, SLAM, sensor fusion (LiDAR/RGB-D), sim-to-real transfer, real-time embedded Linux.
- **Observed USD Base:** `\$202,323` Fortune 1000 median midpoint (`\$160k–\$250k` senior range).
- **Interview Loop:** Kinematics/control math, sim-to-real failure diagnosis, real-time C++ concurrency, perception pipeline design.
- **Portfolio Proof:** MuJoCo/ROS 2 closed-loop manipulation or perception controller with documented sim-to-real perturbation benchmarks.

### JF09 · Security, Safety & Model Risk
- **Plain-English Role:** Defends AI systems against prompt injection, data exfiltration, jailbreaks, and model drift; runs automated red-teaming; enforces SR 11-7 model risk and zero-trust guardrails.
- **Live Employers Observed:** CrowdStrike (`VP, AI Safety`, `\$350k–\$375k`), Vercel (`SWE, Trust & Safety`, `\$208k–\$312k`), Salesforce (`SMTS: Autonomous AI Security`, `\$148.5k–\$223.9k`), Molina Healthcare (`Sr. Azure AI Security Architect`), Nordstrom (`Sr. Security Engineer, Agentic AI`), Ford (`Cybersecurity AI Engineer`), ON Semiconductor (`Cybersecurity AI Architect`), half radiation llc (`Offensive Security / Red Team`).
- **Market Split:** **`8.4%` of open-market AI roles — and #1 highest-paid family in the open market (`\$247,500` median base)!**
- **Core Stack:** OWASP LLM Top 10, PII/secrets redaction, zero-leak BYOK gateways, policy-as-code, adversarial red-teaming, SR 11-7, NIST AI RMF, ISO 42001.
- **Observed USD Base:** **`\$247,500` open-market median** (`\$180k–\$375k` senior-to-VP range).
- **Interview Loop:** Threat-model an agentic app with live tool access, design a defense-in-depth firewall, audit a prompt-injection incident.
- **Portfolio Proof:** `trustplane-firewall` + `ai-platform-mesh` — deterministic prompt-injection/PII firewall, cryptographic audit receipts, and policy replay diffs.

### JF10 · Clinical, Bio & Regulated AI
- **Plain-English Role:** Builds and validates AI models for clinical diagnostics, drug discovery, genomics, radiology, and hospital workflows under strict FDA, HIPAA, and GxP traceability.
- **Live Employers Observed:** Varian/Siemens Healthineers (`AI Scientist, Digital & Automation Collaborations`, `\$177.8k–\$244.4k`; `Neurointerventional AI`, `\$185.3k–\$254.8k`), McKesson, Doctolib, Solace, pharma/biotech labs.
- **Core Stack:** PyTorch, MONAI / medical imaging, AlphaFold/ESM/RDKit (biotech), HL7/FHIR/Epic EHR integration, HIPAA/PHI de-identification, FDA 21 CFR Part 11 / SaMD validation.
- **Observed USD Base:** `\$175k–\$255k` senior/staff range.
- **Interview Loop:** Clinical sensitivity/specificity tradeoffs, bias & subgroup validation, HIPAA/FDA audit trail architecture.
- **Portfolio Proof:** `clinical-audit-workbench` — deterministic clinical citation audit, PHI redaction, and reproducible verification receipts.

### JF11 · Forward-Deployed & AI Solutions / GTM Engineering
- **Plain-English Role:** Embeds directly with enterprise customers to scope high-ROI use cases, wire AI agents into messy CRM/ERP/VPC environments, prove value in 30–90 days, and feed product gaps back to core engineering.
- **Live Employers Observed:** Salesforce (`Expert Agent Builder, Forward Deployed Engineering`, `\$157.6k–\$287.9k`; `FDE Senior`, `\$148.5k–\$223.9k`), Provectus (`Sr. FDE AI Architect (Claude, AWS)`, `\$180k–\$250k`), Camunda (`AI Process FDE`, `\$131.1k–\$211.4k`), CDW (`Principal Solutions Engineer`, `\$164k–\$231.1k`), Insight Enterprises, Chooch AI, Theodo, SFEIR, Capco, adesso.
- **Market Split:** **`14.0%` of open-market AI roles (#3 family!)** and `3.9%` of Fortune 1000 roles — the fastest-growing bridge between AI vendors/consultancies and non-tech enterprises.
- **Core Stack:** Python, TypeScript, REST/GraphQL/SSO/VPC networking, Claude/Bedrock/Azure OpenAI, Salesforce/SAP/ServiceNow/Snowflake connectors, live executive demos.
- **Observed USD Base:** `\$161,875` open-market median; `\$204,487` Fortune 1000 median (often +15–25% variable/OTE).
- **Interview Loop:** Ambiguous customer discovery role-play, live rapid prototyping under 45 minutes, architecture whiteboard with security/procurement objections.
- **Portfolio Proof:** Deployed, interactive, layman-readable live Studio demos with upload-your-own-doc workflows and instant ROI/audit receipts (`ai-platform-mesh` Studio).

### JF12 · AI Product, Design & Governance Ops
- **Plain-English Role:** Decides *what* AI products to build, *how* humans interact with probabilistic outputs, and *which* governance gates must pass before launch.
- **Live Employers Observed:** Clean Harbors (`Sr. Director of Data & AI Governance`), Marriott (`Director, Technical AI PM`), Squarespace (`Staff PM & SWE, Infra`, `\$155k–\$299k`), Chubb (`AI Product Owner - Underwriting`; `Claims Transformation AI PO`), Ford (`AI Product Designer`).
- **Core Stack:** Eval-driven product specs (precision/recall/latency budgets instead of static PRDs), EU AI Act / NIST AI RMF risk registers, human-in-the-loop UX patterns, unit-economics modeling.
- **Observed USD Base:** `\$165k–\$280k` senior-to-director range.
- **Interview Loop:** Define success metrics and failure modes for a probabilistic feature, prioritize build-vs.-buy, design human-override UX.
- **Portfolio Proof:** Product teardown + live eval scorecard + executive one-pager & architecture deck (`ai-engineering-portfolio` launch suite).

---

## Part II: The 5 Non-Engineering, Executive & Public-Sector AI Tracks (`NE01`–`NE05`)

These five tracks rarely show up in pure engineering ATS filters, yet they control budget approval, legal sign-off, adoption, and sovereign deployments across Fortune 1000 and government organizations.

### NE01 · Chief AI Officer (CAIO) & Enterprise AI Strategy
- **What They Own:** Reports to the CEO/CIO/CTO; sets enterprise AI capital allocation, build-vs.-buy policy, board-level risk posture, and P&L value realization across business units.
- **Typical Titles:** `Chief AI Officer`, `VP of Enterprise AI`, `Head of AI Transformation`, `SVP AI Strategy`.
- **Core Capabilities:** Portfolio governance (killing pilot purgatory), executive storytelling, vendor consolidation, regulatory readiness (EU AI Act, SR 11-7), cross-BU operating models.
- **Typical USD Comp:** `\$280k–\$500k+` base + executive bonus/equity in Fortune 1000 (`\$180k–\$250k` in federal/public sector).

### NE02 · AI Legal, IP, Privacy & Regulatory Counsel
- **What They Own:** Negotiates model vendor DPAs and zero-data-retention clauses, reviews training-data copyright/IP indemnification, drafts acceptable-use policies, and ensures compliance with GDPR, CCPA, HIPAA, and the EU AI Act.
- **Typical Titles:** `AI Product Counsel`, `Senior Counsel – AI & Data Privacy`, `Director of AI Regulatory Affairs`.
- **Core Capabilities:** Contract redlining (indemnity, output ownership, training opt-outs), DPIA/FRIA impact assessments, incident response legal privilege, FDA/SEC/FINRA AI guidance.
- **Typical USD Comp:** `\$200k–\$360k` base in Fortune 1000 & major tech firms.

### NE03 · AI Procurement, Vendor Risk & FinOps / Capacity Planning
- **What They Own:** Evaluates third-party AI vendors for security/lock-in, negotiates committed-spend token and GPU reservation contracts (AWS/Azure/GCP/NVIDIA), and enforces per-team token/GPU budgets so inference costs don't blow up gross margins.
- **Typical Titles:** `AI FinOps Lead`, `GPU Capacity & Compute Planner`, `Third-Party AI Risk Manager`, `AI Commercial Procurement Lead`.
- **Core Capabilities:** Token unit economics, reserved-instance vs. spot GPU modeling, model-routing cost optimization, SOC 2 / ISO 42001 vendor questionnaires.
- **Typical USD Comp:** `\$145k–\$240k` base.

### NE04 · AI Workforce Enablement, Change Management & AI UX Research
- **What They Own:** Drives real adoption across thousands of non-technical employees (sales, claims, legal, nurses, store ops) so paid Copilot/Agentforce/internal AI seats actually save hours instead of sitting unused.
- **Live Example Observed:** McKesson's `GenAI Enablement Specialist - Everyday AI` (bilingual enterprise rollout role captured in our Fortune 1000 sweep).
- **Typical Titles:** `GenAI Enablement Lead`, `AI Change Management Manager`, `AI Adoption & Training Specialist`, `AI UX Researcher`.
- **Core Capabilities:** Role-specific workflow playbooks, safe-use training, adoption telemetry, prompt/agent library curation, qualitative user research on trust and automation bias.
- **Typical USD Comp:** `\$110k–\$185k` base.

### NE05 · Public Sector, Cleared Defense & National Lab AI Tracks
- **What They Own:** Deploys air-gapped, FedRAMP High / IL5–IL6, and classified AI systems for intelligence analysis, autonomous defense platforms, cyber defense, scientific computing (DOE exascale supercomputers), and federal citizen services.
- **Typical Employers:** Federal agencies (USAJOBS GS-1560/2210), DOE National Labs (LLNL, Oak Ridge, Sandia, Argonne), cleared defense primes (RTX, Northrop Grumman, General Dynamics, Booz Allen Hamilton), and defense-tech firms (Anduril, Palantir, Shield AI).
- **Core Requirements:** US citizenship, Secret / TS-SCI clearance eligibility, FedRAMP/CMMC/ITAR compliance, air-gapped open-weight model deployment (no external SaaS APIs), deterministic auditability.
- **Typical USD Comp:** `\$130k–\$210k` federal/national lab; `\$175k–\$300k+` cleared defense-tech.

---

## Part III: Master Readiness Matrix (Which Portfolio Systems Map to Which Tracks)

| Target Track Group | Highest-Signal Portfolio Systems to Demonstrate |
|---|---|
| **Applied AI & Regulated RAG (`JF03`, `JF10`)** | `vericite-rag` (hybrid retrieval + sentence-level citation verification) + `clinical-audit-workbench` (PHI redaction + clinical audit receipts) |
| **Agents, Harness Eng & Forward-Deployed (`JF04`, `JF11`)** | `ai-platform-mesh` (Playbook Studio, doc upload + proof receipts, CI release gate, multi-tenant connectors) |
| **Inference, Platform & FinOps (`JF05`, `NE03`)** | `inferlens-bench` (TTFT/TPOT/quantization benchmarks) + `ai-platform-mesh` (per-tenant FinOps budget guardrails) |
| **Security, Safety, Governance & Legal (`JF09`, `JF12`, `NE01`, `NE02`)** | `trustplane-firewall` (prompt-injection/PII firewall) + `ai-platform-mesh` (zero-leak BYOK, policy replay diffs, cryptographic audit receipts) |
| **Post-Training, Evals & Research (`JF01`, `JF02`)** | `dataforge-align` (preference curation, DPO/LoRA recipes, regression-blocking eval harness) |
| **Market Intelligence & Strategy (`NE01`, `JF12`)** | `ai-market-intelligence-atlas` + `fortune-1000-ai-jobs` + `all-market-ai-jobs` (live multi-ATS & open-market empirical intelligence) |
