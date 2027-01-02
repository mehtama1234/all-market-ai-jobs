# Live JD-Backed Interview Pack — JF04 · Agents & Autonomous Coding

- **Seniority Tier:** Senior
- **Total Loop Duration:** 225 minutes (5 rounds)
- **Live Corpus Matches:** 153 postings in `JF04`
- **Top 4 Observed Stacks:** Python (64), Anthropic / Claude (47), AWS / Bedrock (44), LangChain / LangGraph / MCP (39)
- **Top 3 Observed Hiring Companies:** Clipbook (4), mirakllabs (4), Nebius (4)
- **Calibration Scope:** a multi-service production system with strict latency, accuracy, and cost SLAs

## Round 1: System Design — Bounded Multi-Step Tool-Using Agent Control Plane (50 min)

**Prompt:** Design a production agent harness using Python, Anthropic / Claude, AWS / Bedrock that autonomously triages GitHub issues, edits code in an isolated sandbox, runs tests, and opens pull requests. Define state persistence, tool-permission boundaries, step/token budgets, human-approval checkpoints, and deterministic trajectory replay. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Isolates code execution inside ephemeral, network-restricted sandboxes with explicit filesystem and credential scoping.
- Models the agent as a resumable state machine with hard caps on steps, wall-clock time, and token spend.
- Requires idempotency keys and human-in-the-loop approval before irreversible side effects (merges, deploys, external writes).

**Common Red Flag:** Builds an unbounded `while True` LLM loop with broad shell/API credentials and no state persistence or cost ceilings.

## Round 2: Production Debugging / Incident War-Room — Infinite Tool-Retry Loop & Runaway Token Burn Incident (45 min)

**Prompt:** Over a weekend, an autonomous workflow agent hits a transient 429/500 from a downstream CRM API, enters a self-reinforcing retry loop, burns $18,000 in LLM tokens, and creates 1,400 duplicate tickets. Walk through immediate containment, root-cause analysis, and permanent architectural fixes. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Immediately triggers kill-switches/per-tenant budget circuit breakers and reconciles duplicate writes using audit logs.
- Identifies missing idempotency keys, lack of exponential backoff/error classification, and context-window bloat from raw error traces.
- Adds deterministic loop detection (repeated tool+args hash), hard per-run dollar caps, and dead-letter queues.

**Common Red Flag:** Only adds a prompt sentence saying 'do not retry too many times' instead of enforcing deterministic harness-level circuit breakers.

## Round 3: Coding / Architecture Implementation — Idempotent Tool Dispatcher with Budget Caps & Policy Replay (45 min)

**Prompt:** Implement a Python `ToolDispatcher` class that validates tool arguments against a schema, enforces a per-run token and tool-call budget, deduplicates repeated identical calls via idempotency keys, records a deterministic execution log, and supports offline replay mode without hitting live external APIs. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Separates policy checks (allowlist, read-only vs. write approval, budget guard) cleanly from tool execution.
- Caches/returns prior results for duplicate idempotency keys and surfaces structured, model-readable error envelopes.
- Demonstrates deterministic replay from recorded JSON traces for CI debugging.

**Common Red Flag:** Executes raw model-supplied arguments directly without schema validation, budget enforcement, or side-effect isolation.

## Round 4: Evaluation, Safety & Governance — Agent Trajectory Evaluation & Least-Privilege Governance (45 min)

**Prompt:** Unlike single-turn QA, an agent can reach the right final answer through dangerous or wasteful intermediate tool calls. Design a CI evaluation suite and safety governance policy covering trajectory grading, prompt-injection via tool outputs, and least-privilege MCP/API scoping. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Grades both final outcome (state-diff/test-pass) and trajectory efficiency (steps, tool errors, unauthorized attempts).
- Treats all external tool outputs (web pages, tickets, PR comments) as untrusted data subject to injection filtering.
- Enforces scoped short-lived credentials per tool call and maintains tamper-evident audit trails of every action.

**Common Red Flag:** Evaluates only final text responses while ignoring intermediate tool side effects and indirect prompt injection.

## Round 5: Tradeoffs & Business Impact — Deterministic Workflows vs. Open-Ended Agents in Enterprise Ops (40 min)

**Prompt:** A VP wants to replace a brittle 12-step enterprise onboarding workflow with a fully autonomous multi-agent swarm. When do you recommend a deterministic DAG with targeted LLM steps versus an open-ended agent loop, and how do you measure true ROI? [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Matches autonomy level to task ambiguity and blast radius: deterministic state machines for fixed SOPs, bounded agents for unstructured triage.
- Measures end-to-end resolution rate, human-escalation cost, error-remediation cost, and maintenance burden.
- Ships an observable shadow/co-pilot phase first to collect failure modes before enabling autonomous execution.

**Common Red Flag:** Over-engineers a multi-agent swarm for a linear workflow that a deterministic DAG + single structured LLM call solves reliably.

