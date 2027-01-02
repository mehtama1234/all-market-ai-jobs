# Live JD-Backed Interview Pack — JF11 · Forward-Deployed & AI Solutions/GTM

- **Seniority Tier:** Senior
- **Total Loop Duration:** 225 minutes (5 rounds)
- **Live Corpus Matches:** 149 postings in `JF11`
- **Top 4 Observed Stacks:** Python (59), TypeScript / Next.js / React (29), AWS / Bedrock (28), GCP / Vertex AI (26)
- **Top 3 Observed Hiring Companies:** Deloitte (8), databricks (6), Lyric (4)
- **Calibration Scope:** a multi-service production system with strict latency, accuracy, and cost SLAs

## Round 1: System Design — 60-Day Enterprise VPC Pilot Wired Into CRM/ERP Systems (50 min)

**Prompt:** A Fortune 500 prospect wants a 60-day production pilot wiring AI workflows into their Salesforce/SAP/ServiceNow stack inside their private VPC with SSO/RBAC using Python, TypeScript / Next.js / React, AWS / Bedrock. Architect a deployment that ships value in Week 2 without creating unmaintainable one-off consulting glue. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Scopes a thin, high-ROI vertical slice first with clear baseline KPIs and read-only shadow mode before write-back.
- Isolates customer-specific connectors behind a clean adapter interface so core orchestration stays reusable across accounts.
- Addresses enterprise SSO (SAML/OIDC), VPC peering/PrivateLink, audit logging, and zero-retention LLM endpoints upfront.

**Common Red Flag:** Promises a full multi-system transformation in 60 days or hardcodes customer schemas directly into core product code.

## Round 2: Production Debugging / Incident War-Room — Live Executive Demo Breakdown & Security-Review Blocker (45 min)

**Prompt:** Two hours before a C-suite pilot signoff demo, the customer's sandbox OAuth token expires, a messy real PDF breaks your extraction schema, and InfoSec raises a last-minute objection about data residency. Walk through how you recover the demo honestly and unblock the production deal. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Recovers gracefully with deterministic fallback fixtures/cached traces while being 100% transparent about live vs. replayed state.
- Fixes the parser schema defensively (graceful partial extraction + confidence flags) rather than hiding errors.
- Answers InfoSec concretely with architecture diagrams, regional VPC/Bedrock/Vertex residency facts, and written BAA/DPA commitments.

**Common Red Flag:** Fakes live results dishonestly during an executive demo or hand-waves InfoSec data-residency objections.

## Round 3: Coding / Architecture Implementation — Schema-Validated Enterprise Connector & Fallback Telemetry Wrapper (45 min)

**Prompt:** Build a Python/TypeScript customer integration adapter that ingests unstructured customer documents, extracts a strict JSON schema via an LLM interface, retries once on schema-validation failure with structured error feedback, and logs per-document latency, token cost, and confidence metrics for the pilot scorecard. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Enforces strict schema validation (types, required fields, enum bounds) with bounded retry and clean fallback to human review queue.
- Separates transport/auth retries from LLM schema-repair retries and records full pilot ROI telemetry.
- Writes clean, modular code that another engineer can hand off to customer ops without tribal knowledge.

**Common Red Flag:** Uses fragile string parsing on raw LLM output without schema validation or observability for pilot acceptance criteria.

## Round 4: Evaluation, Safety & Governance — Customer Acceptance Evals & Enterprise Zero-Retention Governance (45 min)

**Prompt:** How do you turn a vague executive goal ('make our analysts 5x faster') into a binding 30-day pilot acceptance rubric with measurable accuracy, latency, and security signoff criteria that converts a PoC into an annual enterprise contract? [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Co-authors a 50–100 example customer gold dataset in Week 1 and baselines current human accuracy/time before deploying AI.
- Defines quantitative exit criteria (e.g., >=90% extraction accuracy, <3s latency, 0 PII leaks, InfoSec signoff) agreed upon by sponsor.
- Feeds recurring customer gaps back into core product engineering as structured, prioritized RFCs.

**Common Red Flag:** Runs an open-ended PoC with no baseline metrics or agreed-upon production conversion criteria.

## Round 5: Tradeoffs & Business Impact — Custom Forward-Deployed Services vs. Productized Gross Margin (40 min)

**Prompt:** Your largest prospective account ($1.2M ARR) demands three bespoke ERP integrations and custom fine-tuning that will consume 2 forward-deployed engineers for 4 months. How do you evaluate the deal economics, negotiate scope, and protect SaaS gross margin? [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Separates reusable platform capabilities (worth building into core) from true one-off customer glue (price as NRE or defer).
- Quantifies fully loaded FDE cost and opportunity cost against ARR, expansion potential, and strategic lighthouse value.
- Proposes a phased SOW: ship core value using standard connectors first, gate bespoke work on Phase 1 expansion milestones.

**Common Red Flag:** Says yes to every custom request without pricing services or considering long-term maintenance drag on the product team.

