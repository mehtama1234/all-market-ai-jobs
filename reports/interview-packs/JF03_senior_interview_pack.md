# Live JD-Backed Interview Pack — JF03 · Applied AI, RAG & Data Science

- **Seniority Tier:** Senior
- **Total Loop Duration:** 225 minutes (5 rounds)
- **Live Corpus Matches:** 576 postings in `JF03`
- **Top 4 Observed Stacks:** Python (232), AWS / Bedrock (102), RAG / Vector Search (76), PyTorch (71)
- **Top 3 Observed Hiring Companies:** Theodo (7), Bjak (6), Prima (6)
- **Calibration Scope:** a multi-service production system with strict latency, accuracy, and cost SLAs

## Round 1: System Design — Multi-Tenant Hybrid RAG & Citation-Verified Knowledge Engine (50 min)

**Prompt:** Design a production RAG system for 500 enterprise tenants (50M documents, PDFs/tables/wikis) built with Python, AWS / Bedrock, RAG / Vector Search. Cover document ingestion, chunking, hybrid BM25 + dense vector retrieval, reranking, tenant ACL enforcement, and sentence-level citation verification under a 2.5s P95 latency budget. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Enforces document-level RBAC/ACL filtering at retrieval time (pre-filter) rather than post-filtering LLM outputs.
- Combines lexical BM25 and dense embeddings with reciprocal rank fusion plus a fast cross-encoder reranker.
- Handles incremental document updates, tombstones, and explicit abstention when retrieved context lacks support.

**Common Red Flag:** Relies on naive fixed-size chunking and vector-only search while omitting ACL enforcement and staleness handling.

## Round 2: Production Debugging / Incident War-Room — Silent Retrieval Regression & Citation Hallucination Spike (45 min)

**Prompt:** After an embedding model upgrade and parser release, customer support reports a 4x jump in fabricated citations and wrong financial figures, even though API 200 latency looks normal. Walk through how you isolate whether ingestion, chunking, retrieval recall, or generation caused the regression. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Decomposes the pipeline into measurable stages: parser fidelity (tables/numbers), Recall@K, MRR after reranking, and faithfulness.
- Checks index-vs-query embedding version mismatch and inspects broken table/header chunking on failing queries.
- Rolls back via versioned index aliases and adds the failing customer queries to the permanent regression suite.

**Common Red Flag:** Blames the LLM prompt immediately and tweaks system instructions without inspecting retrieved chunks or index parity.

## Round 3: Coding / Architecture Implementation — Reciprocal Rank Fusion & Grounded Claim Verifier (45 min)

**Prompt:** Implement a Python module that fuses ranked BM25 and vector-search results using Reciprocal Rank Fusion (RRF), deduplicates overlapping chunks by document span, and validates that every inline `[doc_id]` citation in a generated answer maps to an actually retrieved chunk (returning an abstention payload if grounding fails). [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Implements deterministic RRF tie-breaking, clean score normalization, and span-aware deduplication.
- Parses citations strictly, rejects phantom or out-of-scope chunk IDs, and returns structured verification metadata.
- Includes concise unit tests covering empty retrieval, duplicate chunks, and invalid citation IDs.

**Common Red Flag:** Returns unverified regex matches or silently drops missing citations instead of surfacing a grounded abstention state.

## Round 4: Evaluation, Safety & Governance — Golden-Set RAG Evaluation & PII/Compliance Guardrails (45 min)

**Prompt:** Design a CI/CD evaluation and governance framework for an enterprise RAG product operating under SOC 2 and GDPR. Specify offline metrics (retrieval vs. generation), online user-feedback loops, PII redaction, and right-to-be-forgotten deletion guarantees across vector indexes. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Measures retrieval (Recall@K, NDCG) independently from generation (faithfulness, citation precision, abstention rate).
- Designs deterministic tombstoning and index-compaction workflows so GDPR deletions propagate across caches and vector stores.
- Logs structured provenance traces with PII scrubbed before telemetry hits analytics or eval datasets.

**Common Red Flag:** Relies solely on manual vibe checks and forgets that deleted user data can persist in vector indexes and semantic caches.

## Round 5: Tradeoffs & Business Impact — Retrieval Quality vs. Latency & Per-Query Unit Economics (40 min)

**Prompt:** Adding a multi-query rewriter, cross-encoder reranker, and frontier reasoning model improves answer accuracy from 82% to 91%, but triples per-query cost and pushes P95 latency from 1.8s to 5.4s. How do you structure the product architecture and pricing/routing tiers to protect both conversion and gross margin? [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Proposes confidence-based cascading (fast hybrid search + compact model for high-confidence queries, deep path for hard ones).
- Quantifies unit cost per resolved ticket/query against customer value and leverages semantic/prefix caching.
- Uses streaming partial UX and citation previews to improve perceived latency while keeping accuracy SLAs transparent.

**Common Red Flag:** Treats accuracy as a single global knob without segmenting query complexity or modeling gross-margin impact.

