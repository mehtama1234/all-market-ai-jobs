# Live JD-Backed Interview Pack — JF02 · Post-Training, RL & Alignment

- **Seniority Tier:** Senior
- **Total Loop Duration:** 225 minutes (5 rounds)
- **Live Corpus Matches:** 37 postings in `JF02`
- **Top 4 Observed Stacks:** Python (24), Fine-Tuning / LoRA / RLHF (18), PyTorch (15), TensorFlow / JAX (8)
- **Top 3 Observed Hiring Companies:** ByteDance (2), Glean (2), UT Southwestern Medical Center (2)
- **Calibration Scope:** a multi-service production system with strict latency, accuracy, and cost SLAs

## Round 1: System Design — End-to-End Post-Training Pipeline (SFT, DPO/GRPO & Verifier Loop) (50 min)

**Prompt:** Design a repeatable post-training system using Python, Fine-Tuning / LoRA / RLHF, PyTorch that upgrades a base model for enterprise SQL, code, and policy-following tasks. Cover SFT curation, preference/RL optimization (DPO vs. GRPO), verifier sandboxes, and automated promotion gates. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Separates verifiable tasks (unit-test/SQL execution rewards) from subjective style tasks (preference models).
- Designs asynchronous rollout generation and reward scoring so GPU trainers do not stall on sandbox execution.
- Includes versioned datasets, KL-divergence budgets, and rollbackable adapter/checkpoint registries.

**Common Red Flag:** Applies RLHF indiscriminately to tasks where deterministic verifiers or cleaner SFT data would be faster and more reliable.

## Round 2: Production Debugging / Incident War-Room — Reward Hacking & Verbosity/Refusal Collapse During RL (45 min)

**Prompt:** Halfway through a GRPO/PPO post-training run, reward-model scores climb steadily, but human reviewers report excessive verbosity, sycophancy, and false refusals on benign enterprise prompts. Diagnose the failure and outline your concrete remediation plan. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Audits length correlation, KL drift from the reference policy, and reward-model calibration on out-of-distribution rollouts.
- Introduces length-normalized advantages, adversarial negative examples, and multi-objective constraints (helpfulness vs. refusal).
- Establishes canary prompts and gold-labeled human audit slices that halt runs automatically on style collapse.

**Common Red Flag:** Continues tuning learning rate while trusting a miscalibrated reward curve that contradicts real user outputs.

## Round 3: Coding / Architecture Implementation — Deterministic DPO Loss & Preference-Pair Quality Filter (45 min)

**Prompt:** Write a clean PyTorch function implementing the DPO objective with reference-model log-probs, label smoothing, and token-level masking for prompt tokens. Add a Python data-hygiene filter that rejects degenerate preference pairs (identical chosen/rejected, extreme length skew, or formatting artifacts). [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Properly masks prompt tokens so log-probabilities sum only over completion tokens and computes log-sigmoid stably.
- Avoids unnecessary full-sequence redundant passes and asserts matching tokenizers/padding alignment between policy and reference.
- Implements measurable data-hygiene checks (edit distance, length ratio bounds, schema validity) with deterministic stats output.

**Common Red Flag:** Includes prompt tokens in the sequence log-prob sum or ignores numerical stability and padding masks.

## Round 4: Evaluation, Safety & Governance — LLM-as-a-Judge Calibration & Regression-Blocking CI Harness (45 min)

**Prompt:** Your team relies on an LLM-as-a-Judge rubric to gate weekly model checkpoints. Stakeholders notice position bias and self-preference inflation. Design a rigorous evaluation harness with human-agreement calibration, statistical significance checks, and safety regression gates. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Mitigates judge biases via randomized A/B position swapping, rubric decomposition, and family-diverse judge ensembles.
- Calibrates judge agreement (Cohen's kappa / Spearman rank) against a blinded human gold set every release cycle.
- Enforces hard non-regression floors on safety, hallucination, and false-refusal slices using paired bootstrap confidence intervals.

**Common Red Flag:** Uses the same model family as both generator and uncalibrated judge without blinded human spot-checks.

## Round 5: Tradeoffs & Business Impact — Synthetic Preference Generation vs. Human Annotation Budget (40 min)

**Prompt:** You have $300k/quarter to improve domain accuracy on complex legal and financial reasoning by 15%. Compare investing in frontier-model synthetic data pipelines, domain-expert human annotation, or targeted LoRA adapters versus prompt/RAG engineering. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Starts with error analysis to separate knowledge gaps (better solved by RAG) from reasoning/format gaps (post-training).
- Allocates human expert budget to high-leverage gold eval sets and edge-case rubrics while scaling volume via verified synthetic data.
- Tracks marginal accuracy gain per dollar and licensing/data-usage compliance for synthetic teacher outputs.

**Common Red Flag:** Defaults to expensive full fine-tuning before proving that retrieval or prompt/eval iteration has plateaued.

