# Live JD-Backed Interview Pack — JF01 · Frontier Research & Pre-Training

- **Seniority Tier:** Senior
- **Total Loop Duration:** 225 minutes (5 rounds)
- **Live Corpus Matches:** 64 postings in `JF01`
- **Top 4 Observed Stacks:** Python (17), PyTorch (12), Fine-Tuning / LoRA / RLHF (11), TensorFlow / JAX (10)
- **Top 3 Observed Hiring Companies:** Mistral.ai (7), Amazon Science (5), Amazon (4)
- **Calibration Scope:** a multi-service production system with strict latency, accuracy, and cost SLAs

## Round 1: System Design — Multi-Node Pre-Training Cluster & Data-Mixing Pipeline (50 min)

**Prompt:** Design a 256-GPU pre-training pipeline for a 14B-parameter dense or MoE model using Python, PyTorch, Fine-Tuning / LoRA / RLHF. Specify your parallelism strategy (DP/FSDP/TP/PP), checkpointing cadence, deterministic data shuffling, and how you keep Model FLOPs Utilization (MFU) above 45% across long runs. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Computes activation, parameter, and optimizer-state memory per GPU before selecting FSDP/TP/PP topology.
- Designs asynchronous, non-blocking checkpointing with deterministic dataloader state resumption after node preemption.
- Separates data-curation quality gates (deduplication, domain weights, contamination checks) from the training loop.

**Common Red Flag:** Throws hardware at the problem without calculating memory footprint, communication overlap, or checkpoint recovery overhead.

## Round 2: Production Debugging / Incident War-Room — Mid-Run Loss Spike & Silent NaN Gradient Cascade (45 min)

**Prompt:** At step 42,000 of a 100k-step run, training loss spikes 3x, gradient norms explode on two ranks, and NCCL collective latency doubles. Walk through your live triage protocol to isolate data corruption, numerical instability, or hardware stragglers without wasting 48 hours of cluster compute. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Inspects per-rank grad norms, activation maxima, and the exact microbatch token IDs before changing hyperparameters.
- Distinguishes hardware silent data corruption (SDC) and InfiniBand/NCCL stragglers from learning-rate or BF16/FP8 underflow.
- Uses deterministic checkpoint rewind plus bad-batch skipping or z-loss/QK-norm stabilization with controlled ablations.

**Common Red Flag:** Blindly restarts from scratch or halves the learning rate without isolating whether a bad batch or failing GPU caused the divergence.

## Round 3: Coding / Architecture Implementation — Grouped-Query Attention & Load-Balanced MoE Router in PyTorch (45 min)

**Prompt:** Implement a numerically stable Grouped-Query Attention (GQA) block with Rotary Positional Embeddings (RoPE) and an auxiliary load-balancing loss for a top-2 MoE router in PyTorch. Include shape assertions, causal masking, and a unit test verifying gradient flow and KV-head broadcasting. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Writes clean tensor broadcasting for KV heads without unnecessary memory copies and applies RoPE in FP32 before casting back.
- Computes router probabilities, token-capacity handling, and load-balance loss cleanly without in-place autograd errors.
- Verifies equivalence against a reference attention implementation and checks finite gradients on edge sequence lengths.

**Common Red Flag:** Gets tensor dimensions or causal mask signs wrong and skips numerical equivalence or gradient checks.

## Round 4: Evaluation, Safety & Governance — Pre-Training Benchmark Integrity & Contamination Controls (45 min)

**Prompt:** Your latest 7B checkpoint jumps +9 points on coding and math benchmarks, but downstream internal evals stay flat. Design a pre-training evaluation and governance gate that detects n-gram/semantic benchmark contamination, tracks capability scaling laws, and enforces pre-release safety checks. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Implements both exact/near-duplicate n-gram overlap and held-out private evaluation suites with rolling refresh.
- Tracks negative controls and loss-to-downstream predictability rather than cherry-picking public leaderboard gains.
- Documents dataset lineage, licensing provenance, and capability/misuse thresholds required before checkpoint promotion.

**Common Red Flag:** Treats public benchmark jumps as proof of progress without auditing training-set overlap or private holdouts.

## Round 5: Tradeoffs & Business Impact — Compute-Optimal Pre-Training vs. Inference-Optimal Over-Training (40 min)

**Prompt:** Leadership has a fixed $4M compute budget and must choose between training a Chinchilla-optimal 30B model or heavily over-training a smaller 8B model on 5x more tokens. Frame the technical and unit-economics decision given expected production serving volume. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Models total lifecycle cost (one-time training FLOPs + 18-month inference serving cost per million tokens).
- Quantifies latency, GPU footprint, and quantization resilience of the smaller over-trained model versus the 30B model.
- Proposes small-scale scaling-law proxy runs (e.g., 500M–1.5B) to de-risk the token-to-parameter ratio before committing full spend.

**Common Red Flag:** Optimizes strictly for training-loss elegance while ignoring downstream serving latency and multi-quarter inference P&L.

