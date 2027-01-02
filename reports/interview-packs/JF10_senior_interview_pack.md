# Live JD-Backed Interview Pack — JF10 · Clinical, Bio & Regulated AI

- **Seniority Tier:** Senior
- **Total Loop Duration:** 225 minutes (5 rounds)
- **Live Corpus Matches:** 12 postings in `JF10`
- **Top 4 Observed Stacks:** Python (7), PyTorch (5), Hugging Face (4), AWS / Bedrock (3)
- **Top 3 Observed Hiring Companies:** Samsung Research America (SRA) (2), Antares Therapeutics (1), Axle (1)
- **Calibration Scope:** a multi-service production system with strict latency, accuracy, and cost SLAs

## Round 1: System Design — HIPAA/FHIR-Integrated Clinical Decision Support Architecture (50 min)

**Prompt:** Design a clinical AI summarization and triage service integrated with Epic via HL7/FHIR using Python, PyTorch, Hugging Face. Cover PHI boundary isolation, zero-retention model endpoints, deterministic provenance linking back to chart notes, clinician signoff workflows, and FDA 21 CFR Part 11 auditability. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Enforces strict HIPAA BAA/zero-data-retention inference boundaries and encrypts PHI in transit and at rest with tenant-managed keys.
- Links every clinical extraction or summary bullet to exact FHIR resource IDs and chart character offsets for rapid clinician verification.
- Designs immutable, timestamped audit trails capturing model version, prompt hash, clinician edits, and final signoff.

**Common Red Flag:** Sends raw PHI to non-BAA endpoints or omits source-chart traceability for clinician verification.

## Round 2: Production Debugging / Incident War-Room — Subgroup Accuracy Drift & PHI Leakage in Telemetry Logs (45 min)

**Prompt:** A hospital partner flags that your radiology/clinical model's sensitivity dropped 11% on a specific scanner/patient demographic after a hospital EHR upgrade, and an engineer discovers unredacted patient MRNs in application error logs. Walk through your dual clinical-safety and HIPAA-incident response. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Immediately halts/purges PHI-bearing log pipelines, notifies Privacy/Compliance per HIPAA breach protocol, and locks down log scrubbing.
- Isolates clinical drift by stratifying performance across scanner/EHR site, code-set changes (ICD-10/LOINC), and demographic subgroups.
- Activates clinical fallback/abstention mode for affected cohorts until validated recalibration passes QA signoff.

**Common Red Flag:** Treats PHI in logs casually or aggregates overall AUC without slicing performance by site, device, and patient subgroup.

## Round 3: Coding / Architecture Implementation — Deterministic PHI De-Identification & Clinical Provenance Verifier (45 min)

**Prompt:** Implement a Python module that scrubs HIPAA Safe Harbor identifiers (MRN, DOB, phone, email, patient name patterns) from clinical notes before non-PHI analytics, and validates that every clinical claim emitted by an LLM includes a verified FHIR observation/note reference and confidence/abstention flag. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Uses deterministic, testable redaction rules with clear false-negative auditing and preserves clinical tokens (dosages, lab units).
- Rejects unsupported clinical assertions cleanly with an explicit `ABSTAIN_REQUIRES_CLINICIAN_REVIEW` status.
- Emits structured verification receipts with SHA-256 input/output digests and zero raw PHI in metadata.

**Common Red Flag:** Accidentally strips critical clinical numbers (e.g., lab values or medication doses) or fails to flag uncited medical claims.

## Round 4: Evaluation, Safety & Governance — FDA SaMD Validation, Subgroup Bias & Clinical Abstention Gates (45 min)

**Prompt:** Design the validation and regulatory governance package for a clinical AI model transitioning from research prototype to hospital deployment. Cover locked vs. adaptive model governance (PCCP), subgroup sensitivity/specificity parity, clinician-in-the-loop study design, and post-market surveillance. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Defines clinically meaningful primary endpoints (sensitivity, NPV, time-to-treatment) rather than generic NLP scores.
- Requires multi-site external validation across demographic subgroups and documents failure/abstention operating boundaries.
- Aligns version locking, change-control documentation, and post-market drift monitoring with FDA SaMD / GxP expectations.

**Common Red Flag:** Relies on single-site retrospective accuracy and ignores post-market drift monitoring or clinician workflow validation.

## Round 5: Tradeoffs & Business Impact — Sensitivity vs. Specificity, Alert Fatigue & Regulatory Scope (40 min)

**Prompt:** Raising your clinical triage model's sensitivity from 92% to 98% doubles false-positive alerts for busy nurses, causing clinicians to ignore notifications. Meanwhile, narrowing the product claim could shorten FDA clearance by 9 months. How do you navigate the clinical, UX, and go-to-market tradeoffs? [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Quantifies positive predictive value (PPV) under real disease prevalence to model exact clinician alert load per shift.
- Designs tiered urgency thresholds and high-signal workflow UX rather than binary noisy popups.
- Evaluates non-device clinical workflow assistance vs. regulated SaMD diagnostic claims transparently with Regulatory Affairs.

**Common Red Flag:** Optimizes ROC-AUC in isolation while ignoring real-world prevalence, nurse alert fatigue, and regulatory claim boundaries.

