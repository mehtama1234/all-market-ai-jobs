# Live JD-Backed Interview Pack — JF09 · Security, Safety & Model Risk

- **Seniority Tier:** Senior
- **Total Loop Duration:** 225 minutes (5 rounds)
- **Live Corpus Matches:** 89 postings in `JF09`
- **Top 4 Observed Stacks:** Python (53), AWS / Bedrock (35), LangChain / LangGraph / MCP (28), Kubernetes / Docker (27)
- **Top 3 Observed Hiring Companies:** Nebius (4), NVIDIA (3), Artefactlinkedin (2)
- **Calibration Scope:** a multi-service production system with strict latency, accuracy, and cost SLAs

## Round 1: System Design — Zero-Trust AI Gateway & Defense-in-Depth Agent Firewall (50 min)

**Prompt:** Design an enterprise AI security gateway for internal and customer-facing LLM/agent apps using Python, AWS / Bedrock, LangChain / LangGraph / MCP. Cover BYOK/secret isolation, inline PII/credentials redaction, indirect prompt-injection defense, tool-call policy-as-code enforcement, and cryptographic audit logging under a <80ms added P95 latency budget. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Enforces defense-in-depth: input/output classifiers, deterministic policy-as-code tool gates, and egress/credential isolation.
- Never relies solely on prompt-based guardrails to protect sensitive tools; binds permissions to authenticated user identity (RBAC).
- Produces tamper-evident, hash-chained audit receipts for every blocked and allowed action without storing raw secrets.

**Common Red Flag:** Treats a single regex or LLM-classifier prompt filter as complete security while allowing agents to execute unverified writes.

## Round 2: Production Debugging / Incident War-Room — Live Indirect Prompt-Injection & PII Exfiltration Incident (45 min)

**Prompt:** Your SOC alerts that an external support ticket containing hidden markdown instructions tricked your RAG/agent assistant into encoding internal customer emails into a markdown image URL rendered by an agent's browser. Run the incident war-room: containment, blast-radius scoping, and structural elimination of the exfiltration channel. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Immediately disables external image/link rendering (CSP) and revokes affected session tokens while preserving forensic traces.
- Audits gateway logs to enumerate every affected tenant/record for breach-notification timelines (GDPR/SOC 2).
- Eliminates the class of vulnerability structurally: strict Content-Security-Policy, URL allowlists, data/instruction separation, and egress proxies.

**Common Red Flag:** Tries to blacklist the specific attacker phrase instead of closing the markdown/CSP egress exfiltration channel.

## Round 3: Coding / Architecture Implementation — Deterministic Inline Policy-as-Code & Secrets Redaction Proxy (45 min)

**Prompt:** Implement a Python policy middleware that scans outgoing prompts and incoming tool calls for API keys, SSNs, and unauthorized tool scopes, applies deterministic redaction with reversible/non-reversible modes, and emits a SHA-256 signed JSON audit receipt for every decision. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Uses deterministic, fail-closed policy evaluation (deny by default on parser error or unknown tool).
- Redacts high-entropy secrets and structured PII cleanly without logging raw sensitive values into the audit receipt.
- Computes canonical JSON hashes for reproducible policy-replay diffs in CI.

**Common Red Flag:** Fails open on malformed payloads or accidentally writes unredacted secrets into debug logs or audit receipts.

## Round 4: Evaluation, Safety & Governance — Automated Red-Teaming & SR 11-7 / NIST AI RMF / ISO 42001 Audit (45 min)

**Prompt:** An enterprise bank requires SR 11-7 model risk signoff and ISO 42001 alignment before approving your AI platform. Design the continuous automated red-teaming pipeline, adversarial benchmark tracking, model inventory/lineage register, and release-blocking security signoff workflow. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Maps concrete technical controls (attack success rate, false-positive rate, drift monitors) directly to NIST AI RMF / SR 11-7 artifacts.
- Continuously mutates adversarial attack suites (OWASP LLM Top 10) to avoid overfitting to static jailbreak lists.
- Maintains clear separation of duties between model developers and independent validation/security signoff.

**Common Red Flag:** Produces static compliance PDFs disconnected from live automated red-teaming and CI release gates.

## Round 5: Tradeoffs & Business Impact — Security Friction & Latency vs. Enterprise Deal Velocity (40 min)

**Prompt:** Product teams complain that strict AI gateway guardrails cause a 9% false-positive block rate and 150ms latency, slowing adoption, while the CISO refuses to relax controls. How do you design risk-tiered controls that unblock product velocity while accelerating enterprise security-review approvals? [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Tiers guardrails by data sensitivity and action blast radius (lightweight checks for read-only public data, strict gates for PII/writes).
- Measures false-positive rate alongside attack-block rate and uses async shadow logging to tune classifiers before hard blocking.
- Turns verified audit receipts and zero-trust posture into a sales accelerator that shortens enterprise procurement cycles.

**Common Red Flag:** Applies maximum-friction blocking uniformly to low-risk internal tools or compromises core data-isolation controls for speed.

