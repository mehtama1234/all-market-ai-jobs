"""Deterministic, zero-dependency Live JD-Backed Interview Simulator & Question Pack Generator."""
from __future__ import annotations

from collections import Counter
from typing import Any

from all_market_ai_jobs.comp import FAMILY_CANONICAL, SENIORITY_ALIASES
from all_market_ai_jobs.matcher import extract_all_skill_tags

TECHNICAL_FAMILY_IDS: tuple[str, ...] = tuple(f"JF{i:02d}" for i in range(1, 13))

ROUND_TYPES: tuple[str, ...] = (
    "System Design",
    "Production Debugging / Incident War-Room",
    "Coding / Architecture Implementation",
    "Evaluation, Safety & Governance",
    "Tradeoffs & Business Impact",
)

SENIORITY_CALIBRATION: dict[str, dict[str, Any]] = {
    "Intern / Entry": {
        "scope": "a well-scoped component or single-service pull request",
        "focus_note": "Emphasize clean fundamentals, explicit assumptions, reproducible tests, and clear debugging steps.",
        "bar_signal": "Asks sharp clarifying questions, writes readable tested code, and states known edge cases clearly.",
        "time_delta": -5,
    },
    "Mid / IC": {
        "scope": "an end-to-end production service or feature owned by one squad",
        "focus_note": "Emphasize production reliability, observability, clean interfaces, and practical failure handling.",
        "bar_signal": "Connects implementation details to telemetry, automated regression tests, and predictable rollout behavior.",
        "time_delta": 0,
    },
    "Senior": {
        "scope": "a multi-service production system with strict latency, accuracy, and cost SLAs",
        "focus_note": "Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.",
        "bar_signal": "Quantifies bottlenecks with back-of-the-envelope math, defines rollback criteria, and defends tradeoffs with production metrics.",
        "time_delta": 0,
    },
    "Staff / Principal / Lead": {
        "scope": "an organization-wide AI platform architecture spanning multiple product teams",
        "focus_note": "Emphasize multi-quarter technical strategy, shared primitives, blast-radius containment, and engineering bar setting.",
        "bar_signal": "Designs reusable contracts across teams, anticipates second-order scaling bottlenecks, and frames build-vs-buy economics clearly.",
        "time_delta": 5,
    },
    "Exec / VP / Director": {
        "scope": "an enterprise AI portfolio with P&L accountability, audit signoff, and org design",
        "focus_note": "Emphasize capital allocation, risk governance, vendor lock-in mitigation, hiring bar, and executive operating cadence.",
        "bar_signal": "Ties architecture choices directly to gross margin, audit defensibility, headcount leverage, and 12-month execution milestones.",
        "time_delta": 5,
    },
}

DEFAULT_FAMILY_STACKS: dict[str, list[str]] = {
    "JF01": ["PyTorch", "TensorFlow / JAX", "CUDA / Triton Kernels", "Python"],
    "JF02": ["PyTorch", "Fine-Tuning / LoRA / RLHF", "Hugging Face", "Python"],
    "JF03": ["Python", "RAG / Vector Search", "AWS / Bedrock", "TypeScript / Next.js / React"],
    "JF04": ["Python", "LangChain / LangGraph / MCP", "Anthropic / Claude", "TypeScript / Next.js / React"],
    "JF05": ["vLLM / SGLang / TensorRT", "Kubernetes / Docker", "Python", "AWS / Bedrock"],
    "JF06": ["CUDA / Triton Kernels", "PyTorch", "Kubernetes / Docker", "Python"],
    "JF07": ["CUDA / Triton Kernels", "PyTorch", "Python", "Kubernetes / Docker"],
    "JF08": ["Python", "PyTorch", "Kubernetes / Docker", "CUDA / Triton Kernels"],
    "JF09": ["SOC 2 / ISO 27001 / ISO 42001", "GDPR / CCPA / Privacy", "Python", "AWS / Bedrock"],
    "JF10": ["HIPAA / PHI", "Epic / HL7 / FHIR", "FDA / 21 CFR / GxP", "Python"],
    "JF11": ["Python", "TypeScript / Next.js / React", "AWS / Bedrock", "Anthropic / Claude"],
    "JF12": ["EU AI Act", "GDPR / CCPA / Privacy", "OpenAI / GPT", "Anthropic / Claude"],
}

INTERVIEW_BANK: dict[str, list[dict[str, Any]]] = {
    "JF01": [
        {
            "round_type": "System Design",
            "title": "Multi-Node Pre-Training Cluster & Data-Mixing Pipeline",
            "time_minutes": 50,
            "question": (
                "Design a 256-GPU pre-training pipeline for a 14B-parameter dense or MoE model using {stack_phrase}. "
                "Specify your parallelism strategy (DP/FSDP/TP/PP), checkpointing cadence, deterministic data shuffling, "
                "and how you keep Model FLOPs Utilization (MFU) above 45% across long runs."
            ),
            "strong_hire_signals": [
                "Computes activation, parameter, and optimizer-state memory per GPU before selecting FSDP/TP/PP topology.",
                "Designs asynchronous, non-blocking checkpointing with deterministic dataloader state resumption after node preemption.",
                "Separates data-curation quality gates (deduplication, domain weights, contamination checks) from the training loop.",
            ],
            "common_red_flag": "Throws hardware at the problem without calculating memory footprint, communication overlap, or checkpoint recovery overhead.",
        },
        {
            "round_type": "Production Debugging / Incident War-Room",
            "title": "Mid-Run Loss Spike & Silent NaN Gradient Cascade",
            "time_minutes": 45,
            "question": (
                "At step 42,000 of a 100k-step run, training loss spikes 3x, gradient norms explode on two ranks, "
                "and NCCL collective latency doubles. Walk through your live triage protocol to isolate data corruption, "
                "numerical instability, or hardware stragglers without wasting 48 hours of cluster compute."
            ),
            "strong_hire_signals": [
                "Inspects per-rank grad norms, activation maxima, and the exact microbatch token IDs before changing hyperparameters.",
                "Distinguishes hardware silent data corruption (SDC) and InfiniBand/NCCL stragglers from learning-rate or BF16/FP8 underflow.",
                "Uses deterministic checkpoint rewind plus bad-batch skipping or z-loss/QK-norm stabilization with controlled ablations.",
            ],
            "common_red_flag": "Blindly restarts from scratch or halves the learning rate without isolating whether a bad batch or failing GPU caused the divergence.",
        },
        {
            "round_type": "Coding / Architecture Implementation",
            "title": "Grouped-Query Attention & Load-Balanced MoE Router in PyTorch",
            "time_minutes": 45,
            "question": (
                "Implement a numerically stable Grouped-Query Attention (GQA) block with Rotary Positional Embeddings (RoPE) "
                "and an auxiliary load-balancing loss for a top-2 MoE router in PyTorch. Include shape assertions, causal masking, "
                "and a unit test verifying gradient flow and KV-head broadcasting."
            ),
            "strong_hire_signals": [
                "Writes clean tensor broadcasting for KV heads without unnecessary memory copies and applies RoPE in FP32 before casting back.",
                "Computes router probabilities, token-capacity handling, and load-balance loss cleanly without in-place autograd errors.",
                "Verifies equivalence against a reference attention implementation and checks finite gradients on edge sequence lengths.",
            ],
            "common_red_flag": "Gets tensor dimensions or causal mask signs wrong and skips numerical equivalence or gradient checks.",
        },
        {
            "round_type": "Evaluation, Safety & Governance",
            "title": "Pre-Training Benchmark Integrity & Contamination Controls",
            "time_minutes": 45,
            "question": (
                "Your latest 7B checkpoint jumps +9 points on coding and math benchmarks, but downstream internal evals stay flat. "
                "Design a pre-training evaluation and governance gate that detects n-gram/semantic benchmark contamination, "
                "tracks capability scaling laws, and enforces pre-release safety checks."
            ),
            "strong_hire_signals": [
                "Implements both exact/near-duplicate n-gram overlap and held-out private evaluation suites with rolling refresh.",
                "Tracks negative controls and loss-to-downstream predictability rather than cherry-picking public leaderboard gains.",
                "Documents dataset lineage, licensing provenance, and capability/misuse thresholds required before checkpoint promotion.",
            ],
            "common_red_flag": "Treats public benchmark jumps as proof of progress without auditing training-set overlap or private holdouts.",
        },
        {
            "round_type": "Tradeoffs & Business Impact",
            "title": "Compute-Optimal Pre-Training vs. Inference-Optimal Over-Training",
            "time_minutes": 40,
            "question": (
                "Leadership has a fixed $4M compute budget and must choose between training a Chinchilla-optimal 30B model "
                "or heavily over-training a smaller 8B model on 5x more tokens. Frame the technical and unit-economics decision "
                "given expected production serving volume."
            ),
            "strong_hire_signals": [
                "Models total lifecycle cost (one-time training FLOPs + 18-month inference serving cost per million tokens).",
                "Quantifies latency, GPU footprint, and quantization resilience of the smaller over-trained model versus the 30B model.",
                "Proposes small-scale scaling-law proxy runs (e.g., 500M–1.5B) to de-risk the token-to-parameter ratio before committing full spend.",
            ],
            "common_red_flag": "Optimizes strictly for training-loss elegance while ignoring downstream serving latency and multi-quarter inference P&L.",
        },
    ],
    "JF02": [
        {
            "round_type": "System Design",
            "title": "End-to-End Post-Training Pipeline (SFT, DPO/GRPO & Verifier Loop)",
            "time_minutes": 50,
            "question": (
                "Design a repeatable post-training system using {stack_phrase} that upgrades a base model for enterprise SQL, "
                "code, and policy-following tasks. Cover SFT curation, preference/RL optimization (DPO vs. GRPO), "
                "verifier sandboxes, and automated promotion gates."
            ),
            "strong_hire_signals": [
                "Separates verifiable tasks (unit-test/SQL execution rewards) from subjective style tasks (preference models).",
                "Designs asynchronous rollout generation and reward scoring so GPU trainers do not stall on sandbox execution.",
                "Includes versioned datasets, KL-divergence budgets, and rollbackable adapter/checkpoint registries.",
            ],
            "common_red_flag": "Applies RLHF indiscriminately to tasks where deterministic verifiers or cleaner SFT data would be faster and more reliable.",
        },
        {
            "round_type": "Production Debugging / Incident War-Room",
            "title": "Reward Hacking & Verbosity/Refusal Collapse During RL",
            "time_minutes": 45,
            "question": (
                "Halfway through a GRPO/PPO post-training run, reward-model scores climb steadily, but human reviewers report "
                "excessive verbosity, sycophancy, and false refusals on benign enterprise prompts. Diagnose the failure "
                "and outline your concrete remediation plan."
            ),
            "strong_hire_signals": [
                "Audits length correlation, KL drift from the reference policy, and reward-model calibration on out-of-distribution rollouts.",
                "Introduces length-normalized advantages, adversarial negative examples, and multi-objective constraints (helpfulness vs. refusal).",
                "Establishes canary prompts and gold-labeled human audit slices that halt runs automatically on style collapse.",
            ],
            "common_red_flag": "Continues tuning learning rate while trusting a miscalibrated reward curve that contradicts real user outputs.",
        },
        {
            "round_type": "Coding / Architecture Implementation",
            "title": "Deterministic DPO Loss & Preference-Pair Quality Filter",
            "time_minutes": 45,
            "question": (
                "Write a clean PyTorch function implementing the DPO objective with reference-model log-probs, label smoothing, "
                "and token-level masking for prompt tokens. Add a Python data-hygiene filter that rejects degenerate preference pairs "
                "(identical chosen/rejected, extreme length skew, or formatting artifacts)."
            ),
            "strong_hire_signals": [
                "Properly masks prompt tokens so log-probabilities sum only over completion tokens and computes log-sigmoid stably.",
                "Avoids unnecessary full-sequence redundant passes and asserts matching tokenizers/padding alignment between policy and reference.",
                "Implements measurable data-hygiene checks (edit distance, length ratio bounds, schema validity) with deterministic stats output.",
            ],
            "common_red_flag": "Includes prompt tokens in the sequence log-prob sum or ignores numerical stability and padding masks.",
        },
        {
            "round_type": "Evaluation, Safety & Governance",
            "title": "LLM-as-a-Judge Calibration & Regression-Blocking CI Harness",
            "time_minutes": 45,
            "question": (
                "Your team relies on an LLM-as-a-Judge rubric to gate weekly model checkpoints. Stakeholders notice position bias "
                "and self-preference inflation. Design a rigorous evaluation harness with human-agreement calibration, "
                "statistical significance checks, and safety regression gates."
            ),
            "strong_hire_signals": [
                "Mitigates judge biases via randomized A/B position swapping, rubric decomposition, and family-diverse judge ensembles.",
                "Calibrates judge agreement (Cohen's kappa / Spearman rank) against a blinded human gold set every release cycle.",
                "Enforces hard non-regression floors on safety, hallucination, and false-refusal slices using paired bootstrap confidence intervals.",
            ],
            "common_red_flag": "Uses the same model family as both generator and uncalibrated judge without blinded human spot-checks.",
        },
        {
            "round_type": "Tradeoffs & Business Impact",
            "title": "Synthetic Preference Generation vs. Human Annotation Budget",
            "time_minutes": 40,
            "question": (
                "You have $300k/quarter to improve domain accuracy on complex legal and financial reasoning by 15%. "
                "Compare investing in frontier-model synthetic data pipelines, domain-expert human annotation, "
                "or targeted LoRA adapters versus prompt/RAG engineering."
            ),
            "strong_hire_signals": [
                "Starts with error analysis to separate knowledge gaps (better solved by RAG) from reasoning/format gaps (post-training).",
                "Allocates human expert budget to high-leverage gold eval sets and edge-case rubrics while scaling volume via verified synthetic data.",
                "Tracks marginal accuracy gain per dollar and licensing/data-usage compliance for synthetic teacher outputs.",
            ],
            "common_red_flag": "Defaults to expensive full fine-tuning before proving that retrieval or prompt/eval iteration has plateaued.",
        },
    ],
    "JF03": [
        {
            "round_type": "System Design",
            "title": "Multi-Tenant Hybrid RAG & Citation-Verified Knowledge Engine",
            "time_minutes": 50,
            "question": (
                "Design a production RAG system for 500 enterprise tenants (50M documents, PDFs/tables/wikis) built with {stack_phrase}. "
                "Cover document ingestion, chunking, hybrid BM25 + dense vector retrieval, reranking, tenant ACL enforcement, "
                "and sentence-level citation verification under a 2.5s P95 latency budget."
            ),
            "strong_hire_signals": [
                "Enforces document-level RBAC/ACL filtering at retrieval time (pre-filter) rather than post-filtering LLM outputs.",
                "Combines lexical BM25 and dense embeddings with reciprocal rank fusion plus a fast cross-encoder reranker.",
                "Handles incremental document updates, tombstones, and explicit abstention when retrieved context lacks support.",
            ],
            "common_red_flag": "Relies on naive fixed-size chunking and vector-only search while omitting ACL enforcement and staleness handling.",
        },
        {
            "round_type": "Production Debugging / Incident War-Room",
            "title": "Silent Retrieval Regression & Citation Hallucination Spike",
            "time_minutes": 45,
            "question": (
                "After an embedding model upgrade and parser release, customer support reports a 4x jump in fabricated citations "
                "and wrong financial figures, even though API 200 latency looks normal. Walk through how you isolate "
                "whether ingestion, chunking, retrieval recall, or generation caused the regression."
            ),
            "strong_hire_signals": [
                "Decomposes the pipeline into measurable stages: parser fidelity (tables/numbers), Recall@K, MRR after reranking, and faithfulness.",
                "Checks index-vs-query embedding version mismatch and inspects broken table/header chunking on failing queries.",
                "Rolls back via versioned index aliases and adds the failing customer queries to the permanent regression suite.",
            ],
            "common_red_flag": "Blames the LLM prompt immediately and tweaks system instructions without inspecting retrieved chunks or index parity.",
        },
        {
            "round_type": "Coding / Architecture Implementation",
            "title": "Reciprocal Rank Fusion & Grounded Claim Verifier",
            "time_minutes": 45,
            "question": (
                "Implement a Python module that fuses ranked BM25 and vector-search results using Reciprocal Rank Fusion (RRF), "
                "deduplicates overlapping chunks by document span, and validates that every inline `[doc_id]` citation in a generated answer "
                "maps to an actually retrieved chunk (returning an abstention payload if grounding fails)."
            ),
            "strong_hire_signals": [
                "Implements deterministic RRF tie-breaking, clean score normalization, and span-aware deduplication.",
                "Parses citations strictly, rejects phantom or out-of-scope chunk IDs, and returns structured verification metadata.",
                "Includes concise unit tests covering empty retrieval, duplicate chunks, and invalid citation IDs.",
            ],
            "common_red_flag": "Returns unverified regex matches or silently drops missing citations instead of surfacing a grounded abstention state.",
        },
        {
            "round_type": "Evaluation, Safety & Governance",
            "title": "Golden-Set RAG Evaluation & PII/Compliance Guardrails",
            "time_minutes": 45,
            "question": (
                "Design a CI/CD evaluation and governance framework for an enterprise RAG product operating under SOC 2 and GDPR. "
                "Specify offline metrics (retrieval vs. generation), online user-feedback loops, PII redaction, "
                "and right-to-be-forgotten deletion guarantees across vector indexes."
            ),
            "strong_hire_signals": [
                "Measures retrieval (Recall@K, NDCG) independently from generation (faithfulness, citation precision, abstention rate).",
                "Designs deterministic tombstoning and index-compaction workflows so GDPR deletions propagate across caches and vector stores.",
                "Logs structured provenance traces with PII scrubbed before telemetry hits analytics or eval datasets.",
            ],
            "common_red_flag": "Relies solely on manual vibe checks and forgets that deleted user data can persist in vector indexes and semantic caches.",
        },
        {
            "round_type": "Tradeoffs & Business Impact",
            "title": "Retrieval Quality vs. Latency & Per-Query Unit Economics",
            "time_minutes": 40,
            "question": (
                "Adding a multi-query rewriter, cross-encoder reranker, and frontier reasoning model improves answer accuracy from 82% to 91%, "
                "but triples per-query cost and pushes P95 latency from 1.8s to 5.4s. How do you structure the product architecture "
                "and pricing/routing tiers to protect both conversion and gross margin?"
            ),
            "strong_hire_signals": [
                "Proposes confidence-based cascading (fast hybrid search + compact model for high-confidence queries, deep path for hard ones).",
                "Quantifies unit cost per resolved ticket/query against customer value and leverages semantic/prefix caching.",
                "Uses streaming partial UX and citation previews to improve perceived latency while keeping accuracy SLAs transparent.",
            ],
            "common_red_flag": "Treats accuracy as a single global knob without segmenting query complexity or modeling gross-margin impact.",
        },
    ],
    "JF04": [
        {
            "round_type": "System Design",
            "title": "Bounded Multi-Step Tool-Using Agent Control Plane",
            "time_minutes": 50,
            "question": (
                "Design a production agent harness using {stack_phrase} that autonomously triages GitHub issues, edits code in an isolated sandbox, "
                "runs tests, and opens pull requests. Define state persistence, tool-permission boundaries, step/token budgets, "
                "human-approval checkpoints, and deterministic trajectory replay."
            ),
            "strong_hire_signals": [
                "Isolates code execution inside ephemeral, network-restricted sandboxes with explicit filesystem and credential scoping.",
                "Models the agent as a resumable state machine with hard caps on steps, wall-clock time, and token spend.",
                "Requires idempotency keys and human-in-the-loop approval before irreversible side effects (merges, deploys, external writes).",
            ],
            "common_red_flag": "Builds an unbounded `while True` LLM loop with broad shell/API credentials and no state persistence or cost ceilings.",
        },
        {
            "round_type": "Production Debugging / Incident War-Room",
            "title": "Infinite Tool-Retry Loop & Runaway Token Burn Incident",
            "time_minutes": 45,
            "question": (
                "Over a weekend, an autonomous workflow agent hits a transient 429/500 from a downstream CRM API, "
                "enters a self-reinforcing retry loop, burns $18,000 in LLM tokens, and creates 1,400 duplicate tickets. "
                "Walk through immediate containment, root-cause analysis, and permanent architectural fixes."
            ),
            "strong_hire_signals": [
                "Immediately triggers kill-switches/per-tenant budget circuit breakers and reconciles duplicate writes using audit logs.",
                "Identifies missing idempotency keys, lack of exponential backoff/error classification, and context-window bloat from raw error traces.",
                "Adds deterministic loop detection (repeated tool+args hash), hard per-run dollar caps, and dead-letter queues.",
            ],
            "common_red_flag": "Only adds a prompt sentence saying 'do not retry too many times' instead of enforcing deterministic harness-level circuit breakers.",
        },
        {
            "round_type": "Coding / Architecture Implementation",
            "title": "Idempotent Tool Dispatcher with Budget Caps & Policy Replay",
            "time_minutes": 45,
            "question": (
                "Implement a Python `ToolDispatcher` class that validates tool arguments against a schema, enforces a per-run token "
                "and tool-call budget, deduplicates repeated identical calls via idempotency keys, records a deterministic execution log, "
                "and supports offline replay mode without hitting live external APIs."
            ),
            "strong_hire_signals": [
                "Separates policy checks (allowlist, read-only vs. write approval, budget guard) cleanly from tool execution.",
                "Caches/returns prior results for duplicate idempotency keys and surfaces structured, model-readable error envelopes.",
                "Demonstrates deterministic replay from recorded JSON traces for CI debugging.",
            ],
            "common_red_flag": "Executes raw model-supplied arguments directly without schema validation, budget enforcement, or side-effect isolation.",
        },
        {
            "round_type": "Evaluation, Safety & Governance",
            "title": "Agent Trajectory Evaluation & Least-Privilege Governance",
            "time_minutes": 45,
            "question": (
                "Unlike single-turn QA, an agent can reach the right final answer through dangerous or wasteful intermediate tool calls. "
                "Design a CI evaluation suite and safety governance policy covering trajectory grading, prompt-injection via tool outputs, "
                "and least-privilege MCP/API scoping."
            ),
            "strong_hire_signals": [
                "Grades both final outcome (state-diff/test-pass) and trajectory efficiency (steps, tool errors, unauthorized attempts).",
                "Treats all external tool outputs (web pages, tickets, PR comments) as untrusted data subject to injection filtering.",
                "Enforces scoped short-lived credentials per tool call and maintains tamper-evident audit trails of every action.",
            ],
            "common_red_flag": "Evaluates only final text responses while ignoring intermediate tool side effects and indirect prompt injection.",
        },
        {
            "round_type": "Tradeoffs & Business Impact",
            "title": "Deterministic Workflows vs. Open-Ended Agents in Enterprise Ops",
            "time_minutes": 40,
            "question": (
                "A VP wants to replace a brittle 12-step enterprise onboarding workflow with a fully autonomous multi-agent swarm. "
                "When do you recommend a deterministic DAG with targeted LLM steps versus an open-ended agent loop, "
                "and how do you measure true ROI?"
            ),
            "strong_hire_signals": [
                "Matches autonomy level to task ambiguity and blast radius: deterministic state machines for fixed SOPs, bounded agents for unstructured triage.",
                "Measures end-to-end resolution rate, human-escalation cost, error-remediation cost, and maintenance burden.",
                "Ships an observable shadow/co-pilot phase first to collect failure modes before enabling autonomous execution.",
            ],
            "common_red_flag": "Over-engineers a multi-agent swarm for a linear workflow that a deterministic DAG + single structured LLM call solves reliably.",
        },
    ],
    "JF05": [
        {
            "round_type": "System Design",
            "title": "Multi-Region Low-Latency LLM Serving & GPU FinOps Platform",
            "time_minutes": 50,
            "question": (
                "Design a multi-tenant inference platform serving 8B and 70B open-weight models using {stack_phrase} "
                "at 15,000 requests/minute with P95 TTFT < 350ms and TPOT < 35ms. Cover continuous batching, prefix/KV-cache-aware routing, "
                "Kubernetes GPU autoscaling, cold-start mitigation, and multi-region failover."
            ),
            "strong_hire_signals": [
                "Calculates KV-cache memory per concurrent sequence and sizes GPU replicas and tensor parallelism from real memory-bandwidth math.",
                "Uses prefix-cache-aware load balancing (session/system-prompt affinity) and disaggregated or priority-queued prefill/decode.",
                "Addresses container image/weight streaming (lazy/NVMe cache) so GPU scale-up completes in tens of seconds rather than 10 minutes.",
            ],
            "common_red_flag": "Uses naive round-robin load balancing and CPU-utilization HPA metrics for GPU inference workloads.",
        },
        {
            "round_type": "Production Debugging / Incident War-Room",
            "title": "TTFT Spike, KV-Cache Preemption & GPU OOM Cascade",
            "time_minutes": 45,
            "question": (
                "During peak traffic, P95 TTFT jumps from 280ms to 6.5s, vLLM logs frequent KV-cache preemptions, "
                "and two pods enter CrashLoopBackOff with CUDA OOM. Walk through your incident response, telemetry inspection, "
                "and immediate vs. long-term fixes."
            ),
            "strong_hire_signals": [
                "Checks prompt-length distribution shifts (long-context bursts), KV-cache utilization %, queue depth, and batch token limits first.",
                "Mitigates immediately via admission control, max-model-len/token-budget caps, chunked prefill, and traffic shedding/fallback routing.",
                "Fixes root causes by tuning `gpu_memory_utilization`, separating long-context pools from interactive pools, and adding OpenTelemetry alerts.",
            ],
            "common_red_flag": "Simply doubles GPU replicas without diagnosing long-context KV-cache exhaustion or missing admission control.",
        },
        {
            "round_type": "Coding / Architecture Implementation",
            "title": "Token-Aware Rate Limiter & Tiered Fallback Model Router",
            "time_minutes": 45,
            "question": (
                "Implement a Python/async `InferenceRouter` that enforces per-tenant token-per-minute (TPM) and concurrency quotas, "
                "routes requests to prefix-matched healthy backends with lowest queue depth, trips a circuit breaker on elevated 5xx/latency, "
                "and falls back cleanly to a secondary region or hosted API."
            ),
            "strong_hire_signals": [
                "Tracks both estimated prompt tokens and actual completion token reconciliation to prevent quota drift.",
                "Implements sliding-window or token-bucket rate limiting with atomic updates and bounded retry/jitter.",
                "Handles streaming cancellation cleanly so aborted clients release concurrency slots and GPU work promptly.",
            ],
            "common_red_flag": "Rate-limits only by request count (ignoring 100-token vs. 64k-token prompts) or leaks concurrency permits on client disconnects.",
        },
        {
            "round_type": "Evaluation, Safety & Governance",
            "title": "Quantization Canary Gates & Multi-Tenant Isolation Governance",
            "time_minutes": 45,
            "question": (
                "Your platform team wants to migrate from BF16 to FP8/AWQ quantized weights to cut GPU spend by 40%. "
                "Design the shadow-traffic validation, accuracy regression gates, pinned model-version auditability, "
                "and cross-tenant KV-cache isolation controls."
            ),
            "strong_hire_signals": [
                "Runs shadow traffic comparing BF16 vs. FP8 outputs on task-specific eval suites (especially structured JSON, code, and long context).",
                "Prevents cross-tenant data leakage by scoping prefix caches strictly per tenant/ACL boundary.",
                "Pins immutable weight digests (SHA-256) and serving engine versions so enterprise audits can reproduce past behavior.",
            ],
            "common_red_flag": "Shares global prefix caches across tenants without isolation or ships quantized weights based only on perplexity scores.",
        },
        {
            "round_type": "Tradeoffs & Business Impact",
            "title": "Self-Hosted GPU Clusters vs. Managed APIs & Token FinOps",
            "time_minutes": 40,
            "question": (
                "Your company spends $180k/month on commercial LLM APIs with bursty diurnal traffic (4:1 peak-to-trough). "
                "Present a quantitative build-vs-buy and FinOps plan deciding what stays on managed APIs, what moves to reserved GPUs, "
                "and how you report unit cost per feature to Finance."
            ),
            "strong_hire_signals": [
                "Calculates break-even GPU utilization accounting for idle trough hours, engineering headcount, and failover headroom.",
                "Proposes a hybrid architecture: reserved GPUs for steady baseline traffic + managed API overflow for diurnal peaks and frontier reasoning.",
                "Instruments per-tenant/per-feature token attribution and tiered model routing to drive measurable gross-margin expansion.",
            ],
            "common_red_flag": "Compares raw GPU hourly rental against API token prices while ignoring 24/7 utilization valleys and platform ops headcount.",
        },
    ],
    "JF06": [
        {
            "round_type": "System Design",
            "title": "Fused Attention / Quantized GEMM Kernel & Cluster Comm Architecture",
            "time_minutes": 50,
            "question": (
                "Design a high-throughput kernel and runtime optimization plan for a transformer inference/training workload using {stack_phrase}. "
                "Walk through roofline analysis (compute-bound prefill vs. memory-bandwidth-bound decode), SRAM tiling, "
                "and overlapping NCCL all-reduce collectives with GEMM execution."
            ),
            "strong_hire_signals": [
                "Computes arithmetic intensity (FLOPs/byte) to classify prefill vs. decode kernels against H100/B200 HBM bandwidth and Tensor Core peaks.",
                "Designs tiled shared-memory/register layouts that minimize HBM round-trips via operator fusion (e.g., RMSNorm + Quant + GEMM).",
                "Overlaps communication and computation using double-buffered streams or async TMA/warp-specialized pipelines.",
            ],
            "common_red_flag": "Optimizes FLOP count on a memory-bandwidth-bound decode kernel without analyzing HBM traffic or occupancy.",
        },
        {
            "round_type": "Production Debugging / Incident War-Room",
            "title": "Nsight Compute Occupancy Drop & Multi-Node NCCL Straggler",
            "time_minutes": 45,
            "question": (
                "A newly merged Triton/CUDA kernel is 2.2x slower than theoretical roofline on H100, and multi-node step time regressed 35% "
                "at 64 GPUs. Walk through your Nsight Compute / Nsight Systems profiling workflow to pinpoint register spills, "
                "shared-memory bank conflicts, warp stalls, or network stragglers."
            ),
            "strong_hire_signals": [
                "Inspects Nsight Compute Speed-of-Light, warp stall reasons (long scoreboard, barrier), register pressure, and L2/HBM hit rates.",
                "Uses Nsight Systems timelines to expose host-side Python launch overhead, unintended CUDA stream syncs, or single-node network stalls.",
                "Isolates collective bottlenecks with standalone `nccl-tests` and checks NVLink/InfiniBand topology and PCIe fallback.",
            ],
            "common_red_flag": "Guesses block sizes blindly without reading hardware counters or separating kernel latency from host-launch/sync overhead.",
        },
        {
            "round_type": "Coding / Architecture Implementation",
            "title": "Tiled Fused Softmax or RMSNorm+Residual Kernel in Triton/CUDA",
            "time_minutes": 45,
            "question": (
                "Write a fused online-softmax or RMSNorm + residual-add kernel in Triton (or CUDA C++), minimizing HBM reads/writes "
                "to a single pass where possible. Include vectorized/coalesced memory access, FP32 accumulation for numerical stability, "
                "and a PyTorch benchmark + correctness harness."
            ),
            "strong_hire_signals": [
                "Ensures coalesced global memory loads/stores, boundary masking for non-power-of-two hidden sizes, and FP32 variance/max accumulation.",
                "Avoids writing intermediate residual tensors back to HBM before normalization.",
                "Benchmarks achieved GB/s against theoretical HBM bandwidth using CUDA events and verifies `allclose` across shapes and dtypes.",
            ],
            "common_red_flag": "Accumulates sums in FP16 (causing overflow/precision loss) or times kernels with CPU wall-clock without `torch.cuda.synchronize()`.",
        },
        {
            "round_type": "Evaluation, Safety & Governance",
            "title": "Numerical Precision Validation & Deterministic Kernel CI",
            "time_minutes": 45,
            "question": (
                "Low-precision kernels (FP8/BF16) and atomic reductions can introduce subtle accuracy drift or non-determinism across GPU architectures. "
                "Design a kernel verification and governance suite covering ULP/error tolerances, edge-shape fuzzing, "
                "and regression-blocking performance CI."
            ),
            "strong_hire_signals": [
                "Tests adversarial shapes (odd sequence lengths, unaligned strides, extreme dynamic ranges, NaN/Inf inputs) against FP64/FP32 references.",
                "Separates unit-level numerical error bounds from end-to-end model perplexity/task-eval acceptance gates.",
                "Pins driver/CUDA/compiler versions in CI and tracks roofline efficiency regressions per commit.",
            ],
            "common_red_flag": "Tests only one neat power-of-two shape on random normal tensors and skips edge-case masking or precision drift checks.",
        },
        {
            "round_type": "Tradeoffs & Business Impact",
            "title": "Custom Hand-Tuned Kernels vs. Compiler Portability (`torch.compile`/MLIR)",
            "time_minutes": 40,
            "question": (
                "Maintaining hand-written CUDA/PTX kernels for every new model architecture and GPU generation is slowing feature velocity. "
                "How do you decide which 5% of operators deserve custom CUDA/CUTLASS kernels versus Triton or compiler lowering, "
                "and how do you quantify the engineering ROI?"
            ),
            "strong_hire_signals": [
                "Profiles end-to-end step/request time first (Amdahl's Law) so custom engineering targets only dominant hotspots (>10% runtime).",
                "Uses Triton or `torch.compile` as the default fast-iteration tier and reserves CUDA/CUTLASS for peak Tensor Core/TMA bottlenecks.",
                "Weighs engineering maintenance cost and hardware-generation portability against annualized cluster dollar savings.",
            ],
            "common_red_flag": "Rewrites minor elementwise ops in raw PTX for a 1% end-to-end gain while creating a high maintenance burden.",
        },
    ],
    "JF07": [
        {
            "round_type": "System Design",
            "title": "AI Accelerator Microarchitecture: Systolic Array, SRAM & HBM3e Balance",
            "time_minutes": 50,
            "question": (
                "Architect an inference-focused AI accelerator tile targeting LLM decode and prefill workloads informed by {stack_phrase}. "
                "Specify the systolic/vector datapath, on-chip SRAM sizing, HBM3e memory controller bandwidth, "
                "and chiplet interconnect (UCIe/PCIe Gen6) under a 400W TDP envelope."
            ),
            "strong_hire_signals": [
                "Balances TOPS against HBM bandwidth (bytes/FLOP) explicitly so LLM decode is not severely starved by memory bottlenecks.",
                "Explains dataflow (weight-stationary vs. output-stationary), double-buffered DMA transfers, and on-chip SRAM reuse for KV caches.",
                "Accounts for power delivery, thermal density, reticle-limit yield, and chiplet packaging tradeoffs.",
            ],
            "common_red_flag": "Maximizes peak advertised TOPS on paper while starving the array with insufficient SRAM/HBM bandwidth or ignoring TDP.",
        },
        {
            "round_type": "Production Debugging / Incident War-Room",
            "title": "Post-Silicon Bring-Up Thermal Throttling & Timing Failure",
            "time_minutes": 45,
            "question": (
                "First-silicon bring-up passes idle boot and small GEMMs, but sustained FP8 transformer workloads trigger thermal throttling "
                "within 12 seconds and intermittent memory-controller ECC errors under full HBM load. Walk through your root-cause triage "
                "across firmware, voltage/frequency curves, and RTL/PHY diagnostics."
            ),
            "strong_hire_signals": [
                "Isolates power-virus hotspots, di/dt voltage droop, and clock-gating behavior using on-die telemetry and shmoo plots.",
                "Separates signal-integrity/PHY calibration issues on HBM channels from RTL coherence or ECC scrubbing bugs.",
                "Defines safe firmware workarounds (DVFS tables, power-capping, channel training) alongside A1/B0 metal-layer fix priorities.",
            ],
            "common_red_flag": "Treats bring-up failures as purely software bugs without running voltage-frequency shmoos or isolating PHY vs. logic faults.",
        },
        {
            "round_type": "Coding / Architecture Implementation",
            "title": "Quantized MAC Datapath & Cycle-Accurate Throughput Estimator",
            "time_minutes": 45,
            "question": (
                "Write a clean RTL/SystemVerilog (or Python cycle-accurate simulator) module for a pipelined FP8/INT8 multiply-accumulate "
                "(MAC) unit with FP32 accumulation, backpressure (`valid`/`ready`), and saturation/overflow handling, "
                "plus a directed testbench or verification scoreboard."
            ),
            "strong_hire_signals": [
                "Implements clean handshake timing (`valid`/`ready`) with zero combinational loops and deterministic pipeline flush/reset.",
                "Handles exponent scaling, rounding modes, and NaN/Inf/saturation edge cases explicitly.",
                "Builds a golden reference scoreboard that checks cycle-level output ordering under randomized backpressure stalls.",
            ],
            "common_red_flag": "Drops valid/ready stall handling or ignores accumulator bit-width and rounding edge cases.",
        },
        {
            "round_type": "Evaluation, Safety & Governance",
            "title": "Pre-Tapeout Verification Signoff, RAS & Silent Data Corruption",
            "time_minutes": 45,
            "question": (
                "A single undetected bug in a custom accelerator tapeout costs $15M+ and 6 months of schedule slip. "
                "Design the verification and reliability governance gate covering UVM/formal coverage, emulation on real LLM graphs, "
                "ECC/RAS protection against silent data corruption, and supply-chain/export-control compliance."
            ),
            "strong_hire_signals": [
                "Combines formal verification for control/arbiter deadlocks with hardware emulation running real compiler-lowered LLM workloads.",
                "Implements end-to-end parity/ECC on SRAM/HBM/interconnects plus telemetry for uncorrectable errors and silent data corruption.",
                "Enforces strict signoff checklists (functional coverage, CDC/RDC, timing closure, power integrity) before tapeout freeze.",
            ],
            "common_red_flag": "Relies only on synthetic unit-level RTL tests without end-to-end compiler-to-emulation workload validation.",
        },
        {
            "round_type": "Tradeoffs & Business Impact",
            "title": "Custom Silicon Tapeout Economics vs. Merchant GPU Fleet",
            "time_minutes": 40,
            "question": (
                "Executive leadership is debating whether to fund a next-gen custom inference ASIC ($120M NRE + 24-month timeline) "
                "versus negotiating multi-year merchant GPU capacity. Frame the TCO, software-ecosystem risk, and workload-volatility analysis."
            ),
            "strong_hire_signals": [
                "Models NRE amortization, wafer/packaging COGS, rack power density, and 3-year fleet utilization against merchant GPU pricing.",
                "Highlights software-compiler maturity (PyTorch/vLLM support) and model-architecture churn risk (e.g., MoE/SSM shifts) as primary failure modes.",
                "Defines clear architectural flexibility boundaries (programmable vector units alongside matrix engines) to survive 24-month model evolution.",
            ],
            "common_red_flag": "Evaluates silicon purely on peak datasheet TOPS/Watt while ignoring compiler engineering cost and 2-year model-shift risk.",
        },
    ],
    "JF08": [
        {
            "round_type": "System Design",
            "title": "Closed-Loop VLA Perception & Real-Time Robot Control Stack",
            "time_minutes": 50,
            "question": (
                "Design a tabletop manipulation stack combining a Vision-Language-Action (VLA) or diffusion policy with a real-time "
                "ROS 2 / C++ arm controller using {stack_phrase}. Address frequency separation (10–20 Hz policy vs. 500–1000 Hz servo loop), "
                "camera-to-base calibration, action chunking, and deterministic hardware e-stop safety."
            ),
            "strong_hire_signals": [
                "Decouples high-level policy inference from the deterministic low-level impedance/PD control loop via smoothed action chunking.",
                "Handles timestamp synchronization across cameras, joint encoders, and gripper state to eliminate phase lag.",
                "Enforces hard kinematic, torque, velocity, and workspace-boundary clamps inside the real-time controller regardless of policy output.",
            ],
            "common_red_flag": "Feeds raw neural-network joint commands directly to motors without rate limiting, collision bounds, or a watchdog heartbeat.",
        },
        {
            "round_type": "Production Debugging / Incident War-Room",
            "title": "Sim-to-Real Grasp Failure & Sensor-Latency Jitter",
            "time_minutes": 45,
            "question": (
                "A manipulation policy achieves 94% success in MuJoCo/Isaac Sim, but drops to 38% on the physical robot arm "
                "with frequent gripper misses and oscillating wrist motion. Walk through your systematic debugging plan across "
                "calibration, contact dynamics, latency, and domain randomization."
            ),
            "strong_hire_signals": [
                "Checks hand-eye extrinsics, camera latency/frame drops, and joint-offset/gripper-width calibration before retraining.",
                "Replays synchronized telemetry (`.mcap` / rosbag) comparing commanded vs. actual joint trajectories and contact forces.",
                "Identifies unmodeled friction, compliance, actuator lag, or lighting/texture shift and validates targeted domain randomization.",
            ],
            "common_red_flag": "Immediately collects 10x more random demos without verifying calibration, control-loop latency, or actuator tracking error.",
        },
        {
            "round_type": "Coding / Architecture Implementation",
            "title": "Real-Time Safety Watchdog & Smooth Trajectory Interpolator",
            "time_minutes": 45,
            "question": (
                "Implement a deterministic Python/C++ trajectory safety filter that accepts incoming 20 Hz target joint waypoints, "
                "clamps joint position/velocity/acceleration limits, smoothly interpolates to 200 Hz control ticks, "
                "and triggers a safe damped hold if the upstream policy heartbeat stalls for >150ms."
            ),
            "strong_hire_signals": [
                "Enforces per-joint position, velocity, and acceleration bounds deterministically on every control tick.",
                "Avoids heap allocations or blocking I/O in the control step and transitions smoothly on watchdog timeout without sudden jerks.",
                "Includes unit tests verifying step-response clamping, stale-heartbeat fallback, and NaN/Inf command rejection.",
            ],
            "common_red_flag": "Allows NaN targets or sudden discontinuous jumps when a new waypoint arrives or when the policy process stalls.",
        },
        {
            "round_type": "Evaluation, Safety & Governance",
            "title": "Perturbation-Tier Simulation Gauntlet & Physical Safety Signoff",
            "time_minutes": 45,
            "question": (
                "Before deploying a new robot policy to a factory or hospital floor, design an automated verification gauntlet "
                "and physical safety governance process covering lighting/pose perturbations, collision-force limits, "
                "deterministic telemetry recording, and ISO/regulatory signoff."
            ),
            "strong_hire_signals": [
                "Evaluates policies across progressive perturbation tiers (nominal, pose/friction shift, lighting/clutter, sensor delay) with paired seeds.",
                "Grades physical safety separately from task completion (peak contact force, self-collision, boundary violations = automatic fail).",
                "Maintains signed telemetry logs, hardware e-stop verification, and staged shadow-to-supervised field rollout gates.",
            ],
            "common_red_flag": "Reports only average success rate on clean nominal scenes while ignoring worst-case collision forces or tail failures.",
        },
        {
            "round_type": "Tradeoffs & Business Impact",
            "title": "Onboard Edge-Compute BOM vs. Cloud Offload & Field Reliability",
            "time_minutes": 40,
            "question": (
                "Your robotics product team must decide between putting a $1,200 edge GPU on every robot unit versus streaming "
                "camera frames to an on-prem/cloud server for VLA inference. Analyze the latency, Wi-Fi dropout, unit-BOM margin, "
                "and fleet-maintenance tradeoffs."
            ),
            "strong_hire_signals": [
                "Splits safety-critical perception/reflexes (must run locally on-robot) from optional high-level planning (can tolerate network jitter).",
                "Models 3-year per-unit hardware BOM + thermal/battery impact against site networking reliability and cloud egress/GPU costs.",
                "Quantifies customer downtime cost if a warehouse Wi-Fi drop halts an entire fleet.",
            ],
            "common_red_flag": "Assumes zero-jitter Wi-Fi for closed-loop manipulation or ignores battery/thermal budgets on mobile edge hardware.",
        },
    ],
    "JF09": [
        {
            "round_type": "System Design",
            "title": "Zero-Trust AI Gateway & Defense-in-Depth Agent Firewall",
            "time_minutes": 50,
            "question": (
                "Design an enterprise AI security gateway for internal and customer-facing LLM/agent apps using {stack_phrase}. "
                "Cover BYOK/secret isolation, inline PII/credentials redaction, indirect prompt-injection defense, "
                "tool-call policy-as-code enforcement, and cryptographic audit logging under a <80ms added P95 latency budget."
            ),
            "strong_hire_signals": [
                "Enforces defense-in-depth: input/output classifiers, deterministic policy-as-code tool gates, and egress/credential isolation.",
                "Never relies solely on prompt-based guardrails to protect sensitive tools; binds permissions to authenticated user identity (RBAC).",
                "Produces tamper-evident, hash-chained audit receipts for every blocked and allowed action without storing raw secrets.",
            ],
            "common_red_flag": "Treats a single regex or LLM-classifier prompt filter as complete security while allowing agents to execute unverified writes.",
        },
        {
            "round_type": "Production Debugging / Incident War-Room",
            "title": "Live Indirect Prompt-Injection & PII Exfiltration Incident",
            "time_minutes": 45,
            "question": (
                "Your SOC alerts that an external support ticket containing hidden markdown instructions tricked your RAG/agent assistant "
                "into encoding internal customer emails into a markdown image URL rendered by an agent's browser. "
                "Run the incident war-room: containment, blast-radius scoping, and structural elimination of the exfiltration channel."
            ),
            "strong_hire_signals": [
                "Immediately disables external image/link rendering (CSP) and revokes affected session tokens while preserving forensic traces.",
                "Audits gateway logs to enumerate every affected tenant/record for breach-notification timelines (GDPR/SOC 2).",
                "Eliminates the class of vulnerability structurally: strict Content-Security-Policy, URL allowlists, data/instruction separation, and egress proxies.",
            ],
            "common_red_flag": "Tries to blacklist the specific attacker phrase instead of closing the markdown/CSP egress exfiltration channel.",
        },
        {
            "round_type": "Coding / Architecture Implementation",
            "title": "Deterministic Inline Policy-as-Code & Secrets Redaction Proxy",
            "time_minutes": 45,
            "question": (
                "Implement a Python policy middleware that scans outgoing prompts and incoming tool calls for API keys, SSNs, "
                "and unauthorized tool scopes, applies deterministic redaction with reversible/non-reversible modes, "
                "and emits a SHA-256 signed JSON audit receipt for every decision."
            ),
            "strong_hire_signals": [
                "Uses deterministic, fail-closed policy evaluation (deny by default on parser error or unknown tool).",
                "Redacts high-entropy secrets and structured PII cleanly without logging raw sensitive values into the audit receipt.",
                "Computes canonical JSON hashes for reproducible policy-replay diffs in CI.",
            ],
            "common_red_flag": "Fails open on malformed payloads or accidentally writes unredacted secrets into debug logs or audit receipts.",
        },
        {
            "round_type": "Evaluation, Safety & Governance",
            "title": "Automated Red-Teaming & SR 11-7 / NIST AI RMF / ISO 42001 Audit",
            "time_minutes": 45,
            "question": (
                "An enterprise bank requires SR 11-7 model risk signoff and ISO 42001 alignment before approving your AI platform. "
                "Design the continuous automated red-teaming pipeline, adversarial benchmark tracking, model inventory/lineage register, "
                "and release-blocking security signoff workflow."
            ),
            "strong_hire_signals": [
                "Maps concrete technical controls (attack success rate, false-positive rate, drift monitors) directly to NIST AI RMF / SR 11-7 artifacts.",
                "Continuously mutates adversarial attack suites (OWASP LLM Top 10) to avoid overfitting to static jailbreak lists.",
                "Maintains clear separation of duties between model developers and independent validation/security signoff.",
            ],
            "common_red_flag": "Produces static compliance PDFs disconnected from live automated red-teaming and CI release gates.",
        },
        {
            "round_type": "Tradeoffs & Business Impact",
            "title": "Security Friction & Latency vs. Enterprise Deal Velocity",
            "time_minutes": 40,
            "question": (
                "Product teams complain that strict AI gateway guardrails cause a 9% false-positive block rate and 150ms latency, "
                "slowing adoption, while the CISO refuses to relax controls. How do you design risk-tiered controls "
                "that unblock product velocity while accelerating enterprise security-review approvals?"
            ),
            "strong_hire_signals": [
                "Tiers guardrails by data sensitivity and action blast radius (lightweight checks for read-only public data, strict gates for PII/writes).",
                "Measures false-positive rate alongside attack-block rate and uses async shadow logging to tune classifiers before hard blocking.",
                "Turns verified audit receipts and zero-trust posture into a sales accelerator that shortens enterprise procurement cycles.",
            ],
            "common_red_flag": "Applies maximum-friction blocking uniformly to low-risk internal tools or compromises core data-isolation controls for speed.",
        },
    ],
    "JF10": [
        {
            "round_type": "System Design",
            "title": "HIPAA/FHIR-Integrated Clinical Decision Support Architecture",
            "time_minutes": 50,
            "question": (
                "Design a clinical AI summarization and triage service integrated with Epic via HL7/FHIR using {stack_phrase}. "
                "Cover PHI boundary isolation, zero-retention model endpoints, deterministic provenance linking back to chart notes, "
                "clinician signoff workflows, and FDA 21 CFR Part 11 auditability."
            ),
            "strong_hire_signals": [
                "Enforces strict HIPAA BAA/zero-data-retention inference boundaries and encrypts PHI in transit and at rest with tenant-managed keys.",
                "Links every clinical extraction or summary bullet to exact FHIR resource IDs and chart character offsets for rapid clinician verification.",
                "Designs immutable, timestamped audit trails capturing model version, prompt hash, clinician edits, and final signoff.",
            ],
            "common_red_flag": "Sends raw PHI to non-BAA endpoints or omits source-chart traceability for clinician verification.",
        },
        {
            "round_type": "Production Debugging / Incident War-Room",
            "title": "Subgroup Accuracy Drift & PHI Leakage in Telemetry Logs",
            "time_minutes": 45,
            "question": (
                "A hospital partner flags that your radiology/clinical model's sensitivity dropped 11% on a specific scanner/patient demographic "
                "after a hospital EHR upgrade, and an engineer discovers unredacted patient MRNs in application error logs. "
                "Walk through your dual clinical-safety and HIPAA-incident response."
            ),
            "strong_hire_signals": [
                "Immediately halts/purges PHI-bearing log pipelines, notifies Privacy/Compliance per HIPAA breach protocol, and locks down log scrubbing.",
                "Isolates clinical drift by stratifying performance across scanner/EHR site, code-set changes (ICD-10/LOINC), and demographic subgroups.",
                "Activates clinical fallback/abstention mode for affected cohorts until validated recalibration passes QA signoff.",
            ],
            "common_red_flag": "Treats PHI in logs casually or aggregates overall AUC without slicing performance by site, device, and patient subgroup.",
        },
        {
            "round_type": "Coding / Architecture Implementation",
            "title": "Deterministic PHI De-Identification & Clinical Provenance Verifier",
            "time_minutes": 45,
            "question": (
                "Implement a Python module that scrubs HIPAA Safe Harbor identifiers (MRN, DOB, phone, email, patient name patterns) "
                "from clinical notes before non-PHI analytics, and validates that every clinical claim emitted by an LLM includes "
                "a verified FHIR observation/note reference and confidence/abstention flag."
            ),
            "strong_hire_signals": [
                "Uses deterministic, testable redaction rules with clear false-negative auditing and preserves clinical tokens (dosages, lab units).",
                "Rejects unsupported clinical assertions cleanly with an explicit `ABSTAIN_REQUIRES_CLINICIAN_REVIEW` status.",
                "Emits structured verification receipts with SHA-256 input/output digests and zero raw PHI in metadata.",
            ],
            "common_red_flag": "Accidentally strips critical clinical numbers (e.g., lab values or medication doses) or fails to flag uncited medical claims.",
        },
        {
            "round_type": "Evaluation, Safety & Governance",
            "title": "FDA SaMD Validation, Subgroup Bias & Clinical Abstention Gates",
            "time_minutes": 45,
            "question": (
                "Design the validation and regulatory governance package for a clinical AI model transitioning from research prototype "
                "to hospital deployment. Cover locked vs. adaptive model governance (PCCP), subgroup sensitivity/specificity parity, "
                "clinician-in-the-loop study design, and post-market surveillance."
            ),
            "strong_hire_signals": [
                "Defines clinically meaningful primary endpoints (sensitivity, NPV, time-to-treatment) rather than generic NLP scores.",
                "Requires multi-site external validation across demographic subgroups and documents failure/abstention operating boundaries.",
                "Aligns version locking, change-control documentation, and post-market drift monitoring with FDA SaMD / GxP expectations.",
            ],
            "common_red_flag": "Relies on single-site retrospective accuracy and ignores post-market drift monitoring or clinician workflow validation.",
        },
        {
            "round_type": "Tradeoffs & Business Impact",
            "title": "Sensitivity vs. Specificity, Alert Fatigue & Regulatory Scope",
            "time_minutes": 40,
            "question": (
                "Raising your clinical triage model's sensitivity from 92% to 98% doubles false-positive alerts for busy nurses, "
                "causing clinicians to ignore notifications. Meanwhile, narrowing the product claim could shorten FDA clearance by 9 months. "
                "How do you navigate the clinical, UX, and go-to-market tradeoffs?"
            ),
            "strong_hire_signals": [
                "Quantifies positive predictive value (PPV) under real disease prevalence to model exact clinician alert load per shift.",
                "Designs tiered urgency thresholds and high-signal workflow UX rather than binary noisy popups.",
                "Evaluates non-device clinical workflow assistance vs. regulated SaMD diagnostic claims transparently with Regulatory Affairs.",
            ],
            "common_red_flag": "Optimizes ROC-AUC in isolation while ignoring real-world prevalence, nurse alert fatigue, and regulatory claim boundaries.",
        },
    ],
    "JF11": [
        {
            "round_type": "System Design",
            "title": "60-Day Enterprise VPC Pilot Wired Into CRM/ERP Systems",
            "time_minutes": 50,
            "question": (
                "A Fortune 500 prospect wants a 60-day production pilot wiring AI workflows into their Salesforce/SAP/ServiceNow stack "
                "inside their private VPC with SSO/RBAC using {stack_phrase}. Architect a deployment that ships value in Week 2 "
                "without creating unmaintainable one-off consulting glue."
            ),
            "strong_hire_signals": [
                "Scopes a thin, high-ROI vertical slice first with clear baseline KPIs and read-only shadow mode before write-back.",
                "Isolates customer-specific connectors behind a clean adapter interface so core orchestration stays reusable across accounts.",
                "Addresses enterprise SSO (SAML/OIDC), VPC peering/PrivateLink, audit logging, and zero-retention LLM endpoints upfront.",
            ],
            "common_red_flag": "Promises a full multi-system transformation in 60 days or hardcodes customer schemas directly into core product code.",
        },
        {
            "round_type": "Production Debugging / Incident War-Room",
            "title": "Live Executive Demo Breakdown & Security-Review Blocker",
            "time_minutes": 45,
            "question": (
                "Two hours before a C-suite pilot signoff demo, the customer's sandbox OAuth token expires, a messy real PDF breaks "
                "your extraction schema, and InfoSec raises a last-minute objection about data residency. Walk through how you recover "
                "the demo honestly and unblock the production deal."
            ),
            "strong_hire_signals": [
                "Recovers gracefully with deterministic fallback fixtures/cached traces while being 100% transparent about live vs. replayed state.",
                "Fixes the parser schema defensively (graceful partial extraction + confidence flags) rather than hiding errors.",
                "Answers InfoSec concretely with architecture diagrams, regional VPC/Bedrock/Vertex residency facts, and written BAA/DPA commitments.",
            ],
            "common_red_flag": "Fakes live results dishonestly during an executive demo or hand-waves InfoSec data-residency objections.",
        },
        {
            "round_type": "Coding / Architecture Implementation",
            "title": "Schema-Validated Enterprise Connector & Fallback Telemetry Wrapper",
            "time_minutes": 45,
            "question": (
                "Build a Python/TypeScript customer integration adapter that ingests unstructured customer documents, extracts a strict JSON schema "
                "via an LLM interface, retries once on schema-validation failure with structured error feedback, "
                "and logs per-document latency, token cost, and confidence metrics for the pilot scorecard."
            ),
            "strong_hire_signals": [
                "Enforces strict schema validation (types, required fields, enum bounds) with bounded retry and clean fallback to human review queue.",
                "Separates transport/auth retries from LLM schema-repair retries and records full pilot ROI telemetry.",
                "Writes clean, modular code that another engineer can hand off to customer ops without tribal knowledge.",
            ],
            "common_red_flag": "Uses fragile string parsing on raw LLM output without schema validation or observability for pilot acceptance criteria.",
        },
        {
            "round_type": "Evaluation, Safety & Governance",
            "title": "Customer Acceptance Evals & Enterprise Zero-Retention Governance",
            "time_minutes": 45,
            "question": (
                "How do you turn a vague executive goal ('make our analysts 5x faster') into a binding 30-day pilot acceptance rubric "
                "with measurable accuracy, latency, and security signoff criteria that converts a PoC into an annual enterprise contract?"
            ),
            "strong_hire_signals": [
                "Co-authors a 50–100 example customer gold dataset in Week 1 and baselines current human accuracy/time before deploying AI.",
                "Defines quantitative exit criteria (e.g., >=90% extraction accuracy, <3s latency, 0 PII leaks, InfoSec signoff) agreed upon by sponsor.",
                "Feeds recurring customer gaps back into core product engineering as structured, prioritized RFCs.",
            ],
            "common_red_flag": "Runs an open-ended PoC with no baseline metrics or agreed-upon production conversion criteria.",
        },
        {
            "round_type": "Tradeoffs & Business Impact",
            "title": "Custom Forward-Deployed Services vs. Productized Gross Margin",
            "time_minutes": 40,
            "question": (
                "Your largest prospective account ($1.2M ARR) demands three bespoke ERP integrations and custom fine-tuning "
                "that will consume 2 forward-deployed engineers for 4 months. How do you evaluate the deal economics, "
                "negotiate scope, and protect SaaS gross margin?"
            ),
            "strong_hire_signals": [
                "Separates reusable platform capabilities (worth building into core) from true one-off customer glue (price as NRE or defer).",
                "Quantifies fully loaded FDE cost and opportunity cost against ARR, expansion potential, and strategic lighthouse value.",
                "Proposes a phased SOW: ship core value using standard connectors first, gate bespoke work on Phase 1 expansion milestones.",
            ],
            "common_red_flag": "Says yes to every custom request without pricing services or considering long-term maintenance drag on the product team.",
        },
    ],
    "JF12": [
        {
            "round_type": "System Design",
            "title": "Eval-Driven Product Spec & Human-in-the-Loop UX Architecture",
            "time_minutes": 50,
            "question": (
                "Write the architecture and product spec for a probabilistic enterprise AI feature (e.g., automated contract redlining "
                "or support-ticket resolution) operating on {stack_phrase}. Define explicit precision/recall/latency budgets, "
                "confidence-tiered human-override UX, and fallback states when the model abstains."
            ),
            "strong_hire_signals": [
                "Replaces vague static PRD prose with concrete eval-driven acceptance thresholds, failure-mode taxonomy, and abstention UX.",
                "Designs progressive-disclosure UX (inline source citations, diff view, 1-click accept/edit/reject) that captures structured user feedback.",
                "Aligns latency budgets with user workflow context (streaming interactive vs. async background batch).",
            ],
            "common_red_flag": "Writes a traditional deterministic PRD that assumes 100% model accuracy and omits citation, override, and fallback flows.",
        },
        {
            "round_type": "Production Debugging / Incident War-Room",
            "title": "Post-Launch Hallucination Complaint Spike & Trust Erosion",
            "time_minutes": 45,
            "question": (
                "Two weeks after launching an AI drafting feature, enterprise NPS drops 14 points and two design partners threaten churn "
                "citing subtle policy hallucinations, even though automated thumbs-up clicks look steady at 78%. "
                "Lead the cross-functional triage across product, engineering, and customer success."
            ),
            "strong_hire_signals": [
                "Recognizes survivorship/selection bias in voluntary thumbs-up metrics and audits real edit-distance, abandonment, and support escalations.",
                "Categorizes top failure modes by severity (high-trust-damage hallucinations vs. minor style edits) and ships immediate UX guardrails/abstention.",
                "Communicates transparently with design partners using concrete fix timelines and updated eval scorecards.",
            ],
            "common_red_flag": "Cites vanity thumbs-up percentages to dismiss customer complaints instead of auditing high-severity failure slices.",
        },
        {
            "round_type": "Coding / Architecture Implementation",
            "title": "Structured Eval-Scorecard Schema & Release-Gate Specification",
            "time_minutes": 45,
            "question": (
                "Design a machine-readable JSON/YAML eval-scorecard schema and Python validator (or detailed spec) that encodes "
                "release gates across quality, safety, latency, and unit cost—automatically blocking launch if any critical slice regresses "
                "or if human-override rate exceeds target bounds."
            ),
            "strong_hire_signals": [
                "Encodes hard blocking thresholds (safety, citation accuracy, P95 latency, cost/task) separately from advisory metrics.",
                "Requires stratified slice reporting (new users, high-risk domains, edge inputs) so averages cannot hide localized failures.",
                "Integrates cleanly into engineering CI and executive launch-readiness reviews with clear owner signoff fields.",
            ],
            "common_red_flag": "Collapses everything into a single opaque composite score that hides critical safety or unit-cost regressions.",
        },
        {
            "round_type": "Evaluation, Safety & Governance",
            "title": "EU AI Act & NIST AI RMF Risk-Register Launch Governance",
            "time_minutes": 45,
            "question": (
                "Your company is launching an AI workflow product across US and EU enterprise customers. Design a practical "
                "AI Governance Ops workflow—covering EU AI Act risk classification, NIST AI RMF risk registers, vendor model-change notifications, "
                "and Legal/Security signoff—that protects the company without turning every minor prompt tweak into a 6-week committee."
            ),
            "strong_hire_signals": [
                "Implements risk-tiered governance: lightweight self-serve CI gates for low-risk UX/prompt changes vs. full review for new data/autonomy tiers.",
                "Maintains a living model & vendor inventory tracking data retention, sub-processors, eval receipts, and incident playbooks.",
                "Defines clear RACI ownership across Product, Engineering, Legal, and Security with SLA-backed review turnarounds.",
            ],
            "common_red_flag": "Creates heavy bureaucracy that blocks low-risk iteration or skips EU AI Act / data-governance classification altogether.",
        },
        {
            "round_type": "Tradeoffs & Business Impact",
            "title": "Build-vs-Buy Model Strategy, Unit Economics & Pricing Model",
            "time_minutes": 40,
            "question": (
                "Your AI feature drives strong adoption, but power users generate $42/seat/month in token costs on a $29/seat SaaS tier, "
                "crushing gross margin. Present a product, technical-routing, and packaging/pricing plan to restore 75%+ gross margin "
                "without stalling adoption."
            ),
            "strong_hire_signals": [
                "Analyzes token-cost distribution by user decile and workflow type to isolate margin-negative heavy usage.",
                "Combines technical levers (tiered model routing, prompt caching, bounded context) with commercial levers (usage tiers, credit packs, enterprise add-ons).",
                "Models sensitivity of churn and expansion revenue against pricing changes before rolling out to existing accounts.",
            ],
            "common_red_flag": "Suggests throttling all users arbitrarily or hopes token prices drop on their own without restructuring routing or packaging.",
        },
    ],
}


def resolve_technical_family(job_family: str) -> tuple[str, str]:
    """Resolve a technical job family ID or label to (family_id, canonical_label)."""
    raw = (job_family or "").strip()
    if not raw:
        raise ValueError("job_family must be one of JF01–JF12.")
    upper = raw.upper()
    if upper in FAMILY_CANONICAL and upper.startswith("JF"):
        return upper, FAMILY_CANONICAL[upper]
    prefix = upper.split("·")[0].split("-")[0].strip()
    if prefix in FAMILY_CANONICAL and prefix.startswith("JF"):
        return prefix, FAMILY_CANONICAL[prefix]
    for fid in TECHNICAL_FAMILY_IDS:
        label = FAMILY_CANONICAL[fid]
        if raw.lower() == label.lower() or raw.lower() in label.lower():
            return fid, label
    raise ValueError(f"Unsupported technical job_family '{job_family}'. Expected one of JF01–JF12.")


def normalize_seniority(seniority: str) -> str:
    """Normalize seniority text to one of the 5 canonical seniority tiers."""
    raw = (seniority or "").strip()
    if not raw:
        return "Senior"
    if raw in SENIORITY_CALIBRATION:
        return raw
    low = raw.lower()
    if low in SENIORITY_ALIASES:
        return SENIORITY_ALIASES[low]
    for alias, canon in SENIORITY_ALIASES.items():
        if alias in low:
            return canon
    return "Senior"


def _posting_family_id(posting: dict[str, Any]) -> str:
    fam = str(posting.get("job_family") or posting.get("f") or "").strip()
    if not fam:
        return ""
    return fam.split("·")[0].strip().upper()


def _posting_company(posting: dict[str, Any]) -> str:
    return str(posting.get("company_name") or posting.get("c") or "").strip()


def _posting_skill_tags(posting: dict[str, Any]) -> list[str]:
    if isinstance(posting.get("skill_tags"), list):
        return [str(s) for s in posting["skill_tags"] if s]
    pre: set[str] = set()
    has_pre = False
    for key in ("cloud_ai_tags", "legacy_tags", "compliance_tags"):
        if isinstance(posting.get(key), list):
            has_pre = True
            pre.update(str(s) for s in posting[key] if s)
    if has_pre:
        return sorted(pre)
    title = str(posting.get("title") or posting.get("t") or "")
    desc = str(posting.get("description_text") or posting.get("description") or "")
    return extract_all_skill_tags(f"{title}\n{desc}")


def _extract_family_corpus_signals(
    family_id: str,
    postings: list[dict[str, Any]],
    analytics: dict[str, Any],
) -> dict[str, Any]:
    """Compute live observed top 4 stacks and top 3 hiring companies for a job family."""
    matching = [p for p in postings if _posting_family_id(p) == family_id]

    stack_counts: Counter[str] = Counter()
    company_counts: Counter[str] = Counter()
    for p in matching:
        co = _posting_company(p)
        if co:
            company_counts[co] += 1
        for tag in set(_posting_skill_tags(p)):
            stack_counts[tag] += 1

    observed_stacks = [
        {"stack": name, "mentions": int(cnt), "source": "observed_family_postings"}
        for name, cnt in sorted(stack_counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))[:4]
    ]

    # If fewer than 4 stacks were observed in the live family slice, pad deterministically with canonical defaults
    seen_stacks = {s["stack"] for s in observed_stacks}
    if len(observed_stacks) < 4:
        for fallback_stack in DEFAULT_FAMILY_STACKS.get(family_id, []):
            if fallback_stack not in seen_stacks:
                observed_stacks.append(
                    {"stack": fallback_stack, "mentions": 0, "source": "family_canonical_baseline"}
                )
                seen_stacks.add(fallback_stack)
            if len(observed_stacks) == 4:
                break

    if len(observed_stacks) < 4:
        global_stacks = analytics.get("cloud_ai_stack_mentions", {}) or {}
        for name, _cnt in sorted(global_stacks.items(), key=lambda kv: (-int(kv[1]), kv[0].lower())):
            if name not in seen_stacks:
                observed_stacks.append({"stack": name, "mentions": 0, "source": "corpus_global_fallback"})
                seen_stacks.add(name)
            if len(observed_stacks) == 4:
                break

    top_companies = [
        {"company": name, "open_roles": int(cnt)}
        for name, cnt in sorted(company_counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))[:3]
    ]

    return {
        "observed_postings_count": len(matching),
        "top_stacks": observed_stacks[:4],
        "top_companies": top_companies,
    }


def generate_interview_pack(
    job_family: str,
    seniority: str,
    postings: list[dict[str, Any]],
    analytics: dict[str, Any],
) -> dict[str, Any]:
    """Generate a deterministic, live JD-backed 5-round interview pack for (job_family, seniority)."""
    family_id, family_label = resolve_technical_family(job_family)
    canon_seniority = normalize_seniority(seniority)
    cal = SENIORITY_CALIBRATION[canon_seniority]

    signals = _extract_family_corpus_signals(family_id, postings or [], analytics or {})
    top_stack_names = [s["stack"] for s in signals["top_stacks"]]
    stack_phrase = ", ".join(top_stack_names[:3]) if top_stack_names else "your target production AI stack"

    templates = INTERVIEW_BANK[family_id]
    rounds: list[dict[str, Any]] = []
    total_minutes = 0
    for idx, tpl in enumerate(templates, start=1):
        base_q = tpl["question"].format(stack_phrase=stack_phrase)
        calibrated_q = (
            f"{base_q} "
            f"[{canon_seniority} calibration: scope this for {cal['scope']}. {cal['focus_note']}]"
        )
        duration = max(30, int(tpl["time_minutes"]) + int(cal["time_delta"]))
        total_minutes += duration

        signals_list = list(tpl["strong_hire_signals"])
        if len(signals_list) >= 3:
            # Keep exactly 3 concrete strong-hire signals, calibrating the 3rd to the requested seniority bar
            if canon_seniority in {"Intern / Entry", "Staff / Principal / Lead", "Exec / VP / Director"}:
                signals_list[2] = f"{signals_list[2]} ({canon_seniority} bar: {cal['bar_signal']})"

        rounds.append(
            {
                "round_number": idx,
                "round_type": tpl["round_type"],
                "title": tpl["title"],
                "time_minutes": duration,
                "question": calibrated_q,
                "strong_hire_signals": signals_list[:3],
                "common_red_flag": tpl["common_red_flag"],
            }
        )

    return {
        "schema": "all_market_ai_jobs.interview_pack.v1",
        "job_family_id": family_id,
        "job_family": family_label,
        "seniority": canon_seniority,
        "seniority_calibration": {
            "scope": cal["scope"],
            "focus_note": cal["focus_note"],
        },
        "total_duration_minutes": total_minutes,
        "corpus_context": {
            "observed_postings_count": signals["observed_postings_count"],
            "top_stacks": signals["top_stacks"],
            "top_companies": signals["top_companies"],
        },
        "rounds": rounds,
    }


def format_interview_pack_markdown(pack: dict[str, Any]) -> str:
    """Render an interview pack dictionary as clean, portable Markdown."""
    ctx = pack["corpus_context"]
    stacks_str = ", ".join(
        f"{s['stack']} ({s['mentions']})" if s.get("mentions", 0) > 0 else s["stack"]
        for s in ctx["top_stacks"]
    )
    companies_str = (
        ", ".join(f"{c['company']} ({c['open_roles']})" for c in ctx["top_companies"])
        if ctx["top_companies"]
        else "No live open-market postings in current snapshot (using canonical track rubric)"
    )

    lines: list[str] = [
        f"# Live JD-Backed Interview Pack — {pack['job_family']}",
        "",
        f"- **Seniority Tier:** {pack['seniority']}",
        f"- **Total Loop Duration:** {pack['total_duration_minutes']} minutes (5 rounds)",
        f"- **Live Corpus Matches:** {ctx['observed_postings_count']} postings in `{pack['job_family_id']}`",
        f"- **Top 4 Observed Stacks:** {stacks_str}",
        f"- **Top 3 Observed Hiring Companies:** {companies_str}",
        f"- **Calibration Scope:** {pack['seniority_calibration']['scope']}",
        "",
    ]

    for rnd in pack["rounds"]:
        lines.append(
            f"## Round {rnd['round_number']}: {rnd['round_type']} — {rnd['title']} ({rnd['time_minutes']} min)"
        )
        lines.append("")
        lines.append(f"**Prompt:** {rnd['question']}")
        lines.append("")
        lines.append("**Strong-Hire Signals:**")
        for sig in rnd["strong_hire_signals"]:
            lines.append(f"- {sig}")
        lines.append("")
        lines.append(f"**Common Red Flag:** {rnd['common_red_flag']}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"
