# Live JD-Backed Interview Pack — JF05 · Inference, Serving & AI Platform

- **Seniority Tier:** Senior
- **Total Loop Duration:** 225 minutes (5 rounds)
- **Live Corpus Matches:** 60 postings in `JF05`
- **Top 4 Observed Stacks:** Python (40), Kubernetes / Docker (24), CUDA / Triton Kernels (18), AWS / Bedrock (17)
- **Top 3 Observed Hiring Companies:** NVIDIA (5), Nebius (4), Firmus (3)
- **Calibration Scope:** a multi-service production system with strict latency, accuracy, and cost SLAs

## Round 1: System Design — Multi-Region Low-Latency LLM Serving & GPU FinOps Platform (50 min)

**Prompt:** Design a multi-tenant inference platform serving 8B and 70B open-weight models using Python, Kubernetes / Docker, CUDA / Triton Kernels at 15,000 requests/minute with P95 TTFT < 350ms and TPOT < 35ms. Cover continuous batching, prefix/KV-cache-aware routing, Kubernetes GPU autoscaling, cold-start mitigation, and multi-region failover. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Calculates KV-cache memory per concurrent sequence and sizes GPU replicas and tensor parallelism from real memory-bandwidth math.
- Uses prefix-cache-aware load balancing (session/system-prompt affinity) and disaggregated or priority-queued prefill/decode.
- Addresses container image/weight streaming (lazy/NVMe cache) so GPU scale-up completes in tens of seconds rather than 10 minutes.

**Common Red Flag:** Uses naive round-robin load balancing and CPU-utilization HPA metrics for GPU inference workloads.

## Round 2: Production Debugging / Incident War-Room — TTFT Spike, KV-Cache Preemption & GPU OOM Cascade (45 min)

**Prompt:** During peak traffic, P95 TTFT jumps from 280ms to 6.5s, vLLM logs frequent KV-cache preemptions, and two pods enter CrashLoopBackOff with CUDA OOM. Walk through your incident response, telemetry inspection, and immediate vs. long-term fixes. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Checks prompt-length distribution shifts (long-context bursts), KV-cache utilization %, queue depth, and batch token limits first.
- Mitigates immediately via admission control, max-model-len/token-budget caps, chunked prefill, and traffic shedding/fallback routing.
- Fixes root causes by tuning `gpu_memory_utilization`, separating long-context pools from interactive pools, and adding OpenTelemetry alerts.

**Common Red Flag:** Simply doubles GPU replicas without diagnosing long-context KV-cache exhaustion or missing admission control.

## Round 3: Coding / Architecture Implementation — Token-Aware Rate Limiter & Tiered Fallback Model Router (45 min)

**Prompt:** Implement a Python/async `InferenceRouter` that enforces per-tenant token-per-minute (TPM) and concurrency quotas, routes requests to prefix-matched healthy backends with lowest queue depth, trips a circuit breaker on elevated 5xx/latency, and falls back cleanly to a secondary region or hosted API. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Tracks both estimated prompt tokens and actual completion token reconciliation to prevent quota drift.
- Implements sliding-window or token-bucket rate limiting with atomic updates and bounded retry/jitter.
- Handles streaming cancellation cleanly so aborted clients release concurrency slots and GPU work promptly.

**Common Red Flag:** Rate-limits only by request count (ignoring 100-token vs. 64k-token prompts) or leaks concurrency permits on client disconnects.

## Round 4: Evaluation, Safety & Governance — Quantization Canary Gates & Multi-Tenant Isolation Governance (45 min)

**Prompt:** Your platform team wants to migrate from BF16 to FP8/AWQ quantized weights to cut GPU spend by 40%. Design the shadow-traffic validation, accuracy regression gates, pinned model-version auditability, and cross-tenant KV-cache isolation controls. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Runs shadow traffic comparing BF16 vs. FP8 outputs on task-specific eval suites (especially structured JSON, code, and long context).
- Prevents cross-tenant data leakage by scoping prefix caches strictly per tenant/ACL boundary.
- Pins immutable weight digests (SHA-256) and serving engine versions so enterprise audits can reproduce past behavior.

**Common Red Flag:** Shares global prefix caches across tenants without isolation or ships quantized weights based only on perplexity scores.

## Round 5: Tradeoffs & Business Impact — Self-Hosted GPU Clusters vs. Managed APIs & Token FinOps (40 min)

**Prompt:** Your company spends $180k/month on commercial LLM APIs with bursty diurnal traffic (4:1 peak-to-trough). Present a quantitative build-vs-buy and FinOps plan deciding what stays on managed APIs, what moves to reserved GPUs, and how you report unit cost per feature to Finance. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Calculates break-even GPU utilization accounting for idle trough hours, engineering headcount, and failover headroom.
- Proposes a hybrid architecture: reserved GPUs for steady baseline traffic + managed API overflow for diurnal peaks and frontier reasoning.
- Instruments per-tenant/per-feature token attribution and tiered model routing to drive measurable gross-margin expansion.

**Common Red Flag:** Compares raw GPU hourly rental against API token prices while ignoring 24/7 utilization valleys and platform ops headcount.

