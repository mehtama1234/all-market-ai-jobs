# Live JD-Backed Interview Pack — JF12 · AI Product, Design & Governance Ops

- **Seniority Tier:** Senior
- **Total Loop Duration:** 225 minutes (5 rounds)
- **Live Corpus Matches:** 51 postings in `JF12`
- **Top 4 Observed Stacks:** AI Coding & Workflow Tools (Cursor / n8n / Zapier) (4), AWS / Bedrock (4), Anthropic / Claude (3), GCP / Vertex AI (3)
- **Top 3 Observed Hiring Companies:** Bjak (5), capco (2), Thiga (2)
- **Calibration Scope:** a multi-service production system with strict latency, accuracy, and cost SLAs

## Round 1: System Design — Eval-Driven Product Spec & Human-in-the-Loop UX Architecture (50 min)

**Prompt:** Write the architecture and product spec for a probabilistic enterprise AI feature (e.g., automated contract redlining or support-ticket resolution) operating on AI Coding & Workflow Tools (Cursor / n8n / Zapier), AWS / Bedrock, Anthropic / Claude. Define explicit precision/recall/latency budgets, confidence-tiered human-override UX, and fallback states when the model abstains. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Replaces vague static PRD prose with concrete eval-driven acceptance thresholds, failure-mode taxonomy, and abstention UX.
- Designs progressive-disclosure UX (inline source citations, diff view, 1-click accept/edit/reject) that captures structured user feedback.
- Aligns latency budgets with user workflow context (streaming interactive vs. async background batch).

**Common Red Flag:** Writes a traditional deterministic PRD that assumes 100% model accuracy and omits citation, override, and fallback flows.

## Round 2: Production Debugging / Incident War-Room — Post-Launch Hallucination Complaint Spike & Trust Erosion (45 min)

**Prompt:** Two weeks after launching an AI drafting feature, enterprise NPS drops 14 points and two design partners threaten churn citing subtle policy hallucinations, even though automated thumbs-up clicks look steady at 78%. Lead the cross-functional triage across product, engineering, and customer success. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Recognizes survivorship/selection bias in voluntary thumbs-up metrics and audits real edit-distance, abandonment, and support escalations.
- Categorizes top failure modes by severity (high-trust-damage hallucinations vs. minor style edits) and ships immediate UX guardrails/abstention.
- Communicates transparently with design partners using concrete fix timelines and updated eval scorecards.

**Common Red Flag:** Cites vanity thumbs-up percentages to dismiss customer complaints instead of auditing high-severity failure slices.

## Round 3: Coding / Architecture Implementation — Structured Eval-Scorecard Schema & Release-Gate Specification (45 min)

**Prompt:** Design a machine-readable JSON/YAML eval-scorecard schema and Python validator (or detailed spec) that encodes release gates across quality, safety, latency, and unit cost—automatically blocking launch if any critical slice regresses or if human-override rate exceeds target bounds. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Encodes hard blocking thresholds (safety, citation accuracy, P95 latency, cost/task) separately from advisory metrics.
- Requires stratified slice reporting (new users, high-risk domains, edge inputs) so averages cannot hide localized failures.
- Integrates cleanly into engineering CI and executive launch-readiness reviews with clear owner signoff fields.

**Common Red Flag:** Collapses everything into a single opaque composite score that hides critical safety or unit-cost regressions.

## Round 4: Evaluation, Safety & Governance — EU AI Act & NIST AI RMF Risk-Register Launch Governance (45 min)

**Prompt:** Your company is launching an AI workflow product across US and EU enterprise customers. Design a practical AI Governance Ops workflow—covering EU AI Act risk classification, NIST AI RMF risk registers, vendor model-change notifications, and Legal/Security signoff—that protects the company without turning every minor prompt tweak into a 6-week committee. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Implements risk-tiered governance: lightweight self-serve CI gates for low-risk UX/prompt changes vs. full review for new data/autonomy tiers.
- Maintains a living model & vendor inventory tracking data retention, sub-processors, eval receipts, and incident playbooks.
- Defines clear RACI ownership across Product, Engineering, Legal, and Security with SLA-backed review turnarounds.

**Common Red Flag:** Creates heavy bureaucracy that blocks low-risk iteration or skips EU AI Act / data-governance classification altogether.

## Round 5: Tradeoffs & Business Impact — Build-vs-Buy Model Strategy, Unit Economics & Pricing Model (40 min)

**Prompt:** Your AI feature drives strong adoption, but power users generate $42/seat/month in token costs on a $29/seat SaaS tier, crushing gross margin. Present a product, technical-routing, and packaging/pricing plan to restore 75%+ gross margin without stalling adoption. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Analyzes token-cost distribution by user decile and workflow type to isolate margin-negative heavy usage.
- Combines technical levers (tiered model routing, prompt caching, bounded context) with commercial levers (usage tiers, credit packs, enterprise add-ons).
- Models sensitivity of churn and expansion revenue against pricing changes before rolling out to existing accounts.

**Common Red Flag:** Suggests throttling all users arbitrarily or hopes token prices drop on their own without restructuring routing or packaging.

