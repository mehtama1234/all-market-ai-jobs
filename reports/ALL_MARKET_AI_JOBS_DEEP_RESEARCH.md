# All-Market AI Jobs Census: What the Global Market Is Hiring For — Irrespective of Company

**Audit Date:** December 26, 2026 (UTC)  
**Scope:** Company-agnostic live census across **8 open public job APIs** (`Arbeitnow`, `Hacker News Who is Hiring`, `Jobicy`, `Himalayas`, `RemoteOK`, `Working Nomads`, `Remotive`, plus honest `403` receipt for `The Muse`)  
**Primary Store:** `data/all_market_ai_jobs.sqlite` (`4,254` raw live jobs scanned → `357` deduplicated AI job postings, **`357/357` (`100%`) with full job descriptions**, across **`246` unique employers**)  
**Analytics Snapshot:** `data/all_market_analytics.json`  
**Cross-Market Baselines (Read-Only):** Fortune 1000 Live Audit (`1,000` companies audited, `126` postings, \$209,080 median USD base) and Startup ATS Universe (`expansion.sqlite` SHA-256 `8a7f48965217673224aeae78ccdd8fce76746f4a915d877748116c3655bc095b` unmodified; `3,341` baseline + `21,328` Wave 5 live postings)

---

## 1. Executive Summary: What Changes When You Remove Company Filters

When you only look at famous Silicon Valley AI startups, you conclude the entire market is frontier research and GPU kernels. When you only look at the Fortune 1000, you conclude the entire market is Azure OpenAI, SAP connectors, and model risk committees. **Neither view captures the whole labor market.**

When we dropped all company lists and scanned **4,254 live jobs across 7 open, company-agnostic job feeds** (spanning European tech hubs, global remote boards, Hacker News engineering threads, consultancies, bootstrapped firms, aerospace/robotics companies, and public software leaders), four realities emerged immediately:

1. **AI hiring is radically decentralized — 79.3% of employers are in the "single-role long tail."** Out of **`246` unique companies** actively hiring AI talent in this live snapshot, **`195` (`79.3%`)** have only **one** open AI requisition, and the top 10 employers combined represent just **`17.6%`** of all postings. The real open market is not a handful of hyperscalers — it is hundreds of mid-market software firms, IT consultancies (`Theodo`, `SFEIR`, `Capco`, `adesso`, `Provectus`), European sovereign AI/robotics firms (`Nebius`, `Mistral.ai`, `Isar Aerospace`, `Agile Robots`, `Batch Robotics`), and seed/bootstrapped product teams (`Clera`, `Chooch AI`, `Joulent`, `TrueBiz`, `FutureSearch`).
2. **All 12 AI job families are active in the open market — and Forward-Deployed + Agentic roles now rival core Data Science.** While `JF03 · Applied AI, RAG & Data Science` still leads at **`38.9%` (`139/357`)**, two fast-rising categories now represent nearly a third of all open-market demand combined: **`JF04 · Agents & Autonomous Coding` (`54` roles, `15.1%`)** and **`JF11 · Forward-Deployed & AI Solutions/GTM` (`50` roles, `14.0%`)**, followed by **`JF09 · Security, Safety & Model Risk` (`30` roles, `8.4%`)** and **`JF08 · Robotics & Physical AI` (`26` roles, `7.3%`)**.
3. **Full-stack TypeScript + Anthropic Claude + Agent Harnesses define the open-market stack.** Across all `357` full JDs, **Python (`213`, `59.7%`)**, **AWS / Bedrock (`94`)**, and **Kubernetes / Docker (`82`)** lead, closely followed by **TypeScript / Next.js / React (`81`, `22.7%`)** — confirming that outside giant banks and labs, employers want AI engineers who can ship the frontend, API, and agent runtime together. Equally striking: **Anthropic / Claude (`70` mentions)** appeared nearly **2x as often as OpenAI / GPT (`37`)**, alongside **RAG / Vector Search (`69`)**, **LangChain / LangGraph / MCP (`63`)**, and **AI coding/workflow automation tools (`Cursor / n8n / Zapier`: `36` mentions, `10.1%`)**.
4. **AI Security & Safety commands the highest cash pay in the open market.** Across the `33` live USD-disclosed postings, the overall **median base midpoint is \$185,000** (IQR **\$146,250–\$218,975**). By job family, **`JF09 · Security, Safety & Model Risk` leads at \$247,500 median** (anchored by `CrowdStrike VP, AI Safety` at **\$350k–\$375k** and `Vercel Software Engineer, Trust & Safety` at **\$208k–\$312k**), ahead of `JF01 · Frontier Research` (**\$200,000**) and `JF03 · Applied AI & Data Science` (**\$195,000**).

---

## 2. Source Coverage & Deduplication Accounting

Every open source queried received a timestamped receipt in `source_receipts`. Cross-board duplicates (same normalized company + same title) collapsed automatically via deterministic `posting_hash`.

| Source | Status | HTTP | Raw Jobs Scanned | AI Jobs Matched | Full JDs | Postings Kept After Dedup | What Kind of Employers It Captures |
|---|---|---:|---:|---:|---:|---:|---|
| **`arbeitnow`** | `ok` | 200 | 2,946 | 279 | 279 | **244** | European & global tech, robotics, aerospace, consultancies, sovereign AI (`Nebius`, `Mistral.ai`, `Isar Aerospace`, `Camunda`, `Doctolib`) |
| **`hn_who_is_hiring`** | `ok` | 200 | 770 | 57 | 57 | **56** | Raw engineering-team posts from YC/Series A/bootstrapped startups & research labs (`FutureSearch`, `Provectus`, `Joulent`, `WireScreen`, `TrueBiz`) |
| **`jobicy`** | `ok` | 200 | 151 | 28 | 28 | **28** | Remote US & global tech/product companies (`Vercel`, `Reddit`, `TRM Labs`, `Descript`, `Squarespace`, `Solace`) |
| **`himalayas`** | `ok` | 200 | 240 | 9 | 9 | **9** | Growth-stage remote startups & founding-engineer roles (`Harness`, `Chooch AI`, `Clera`) |
| **`remoteok`** | `ok` | 200 | 100 | 9 | 9 | **9** | Global remote tech & security firms (`CrowdStrike`, `NVIDIA`, `CDW`, `Solvative`) |
| **`workingnomads`** | `ok` | 200 | 36 | 7 | 7 | **7** | Distributed global SaaS & data teams |
| **`remotive`** | `ok` | 200 | 11 | 4 | 4 | **4** | Remote-first product & fintech teams (`YNAB`, `Mitre Media`, `Lemon.io`) |
| **`themuse`** | `blocked_antibot` | 403 | 0 | 0 | 0 | **0** | Returned `HTTP 403 Forbidden`; respected immediately with zero bypass attempts |
| **Total** | **7 OK / 1 Blocked** | — | **4,254** | **393** | **393** | **357** | **`246` unique hiring companies (`100%` full JDs)** |

---

## 3. Complete 12-Family Breakdown Across the Open Market (`n = 357`)

Unlike single-segment studies, the company-agnostic census captured live hiring across **all 12 AI job families**:

| Job Family | Postings | Share | Median USD Base | Live Standout Examples |
|---|---:|---:|---:|---|
| `JF03 · Applied AI, RAG & Data Science` | 139 | 38.9% | \$195,000 (`n=13`) | `Reddit Machine Learning Engineer` (\$185.8k–\$260.1k), `CrowdStrike Sr. Data Scientist II` (\$160k–\$260k), `Descript Lead Data Scientist` (\$200k–\$250k) |
| `JF04 · Agents & Autonomous Coding` | 54 | 15.1% | \$133,750 (`n=6`) | `TRM Labs AI Agent Engineer` (\$200k–\$275k), `Clera Founding Harness Engineer`, `Joulent AI Engineer, Company Brain` (\$175k–\$230k) |
| `JF11 · Forward-Deployed & AI Solutions/GTM` | 50 | 14.0% | \$161,875 (`n=6`) | `Provectus Sr. Forward Deployed AI Architect (Claude, AWS)` (\$180k–\$250k), `Camunda AI Process FDE` (\$131.1k–\$211.4k), `Chooch AI FDE - Hospital Inventory` |
| `JF09 · Security, Safety & Model Risk` | 30 | 8.4% | **\$247,500** (`n=4`) | `CrowdStrike VP, AI Safety` (\$350k–\$375k), `Vercel SWE, Trust & Safety` (\$208k–\$312k), `half radiation llc Offensive Security / Red Team` |
| `JF08 · Robotics & Physical AI` | 26 | 7.3% | — | `Isar Aerospace` (`6` roles), `Agile Robots SE` (`3`), `Batch Robotics GmbH` (`3`) |
| `JF05 · Inference, Serving & AI Platform` | 21 | 5.9% | — | `Nebius Sr. Systems SWE, GPU Compute` (\$170k–\$300k), `Reddit ML Platform Engineer` (\$185.8k–\$260.1k) |
| `JF12 · AI Product, Design & Governance Ops` | 15 | 4.2% | — | `Squarespace Staff PM & SWE, Infra` (\$155k–\$299k), European AI Governance & Product Leads |
| `JF01 · Frontier Research & Pre-Training` | 9 | 2.5% | \$200,000 (`n=2`) | `FutureSearch Research Scientist` (\$160k–\$250k), `Mistral.ai` research roles |
| `JF02 · Post-Training, RL & Alignment` | 7 | 2.0% | — | Eval, synthetic data, and RL post-training engineers across EU/US labs |
| `JF07 · AI Hardware & Custom Silicon` | 3 | 0.8% | — | Edge accelerator, FPGA, and hardware architecture engineers |
| `JF06 · GPU Kernels, Compilers & Training Infra` | 2 | 0.6% | — | `NVIDIA CUDA Python Technical Product Manager`, GPU compute systems engineers |
| `JF10 · Clinical, Bio & Regulated AI` | 1 | 0.3% | — | Regulated clinical/imaging AI specialist |

### Seniority, Work Mode & Geography
- **Seniority:** `Mid / IC` (`153`, `42.9%`), `Staff / Principal / Lead` (`92`, `25.8%`), `Senior` (`86`, `24.1%`), `Exec / VP / Director` (`17`, `4.8%`), `Intern / Entry` (`9`, `2.5%`). Even outside the Fortune 1000, **54.6% of all open AI roles demand Senior, Staff/Lead, or Exec experience**, and entry-level roles remain scarce (`2.5%`).
- **Work Mode:** `Onsite` (`216`, `60.5%`, largely European engineering hubs via Arbeitnow), `Remote` (`109`, `30.5%`), `Hybrid` (`29`, `8.1%`), `Unspecified` (`3`, `0.8%`).
- **Geography:** `Europe / UK` (`190`, `53.2%`), `Other / Regional` (`96`, `26.9%`), `United States` (`42`, `11.8%`), `Global / Worldwide` (`17`, `4.8%`), `APAC` (`4`), `Latin America` (`4`), `Canada / North America` (`4`).

---

## 4. Five Non-Obvious Market Realities Visible Only in an All-Market Census

### Reality 1: "Agent Harness Engineering" Has Become Its Own Concrete Discipline
Look at `Clera` (`Founding Harness Engineer` on Himalayas): *"building the runtime and testing systems that help tool-using agents act as dependable teammates. You will shape how agents use context, decide when to [act]..."* Paired with `TRM Labs` (`AI Agent Engineer` at **\$200k–\$275k**), `Joulent` (`AI Engineer, Company Brain` at **\$175k–\$230k**), and `63` mentions of `LangChain / LangGraph / MCP`, the open market has moved past "prompt engineering." Companies are hiring engineers to build **deterministic execution harnesses, context managers, sandboxes, and automated agent test suites**.

### Reality 2: IT Consultancies and Systems Integrators Are Mass-Hiring Forward-Deployed AI Engineers
Across the top 15 hiring companies in the open market, **six are engineering consultancies or systems integrators**: `Theodo` (`7`), `SFEIR` (`5`), `Capco` (`5`), `adesso Netherlands` (`4`), `MARGO` (`4`), and `Ultratendency` (`4`), plus `Provectus` (`Senior Forward Deployed AI Architect (Claude, AWS)` at **\$180k–\$250k**) and `CDW` (`Principal Solutions Engineer, Amazon Connect` at **\$164k–\$231.1k**). Why? Mid-market enterprises that cannot staff an internal 20-person AI platform team are renting forward-deployed AI squads from consultancies to wire Claude, Bedrock, Vertex, and Databricks into their operations.

### Reality 3: Anthropic / Claude Outpaced OpenAI / GPT Nearly 2-to-1 in Live Open-Market JDs
In our `357` full JDs, **Anthropic / Claude (`70` mentions, `19.6%`)** nearly doubled **OpenAI / GPT (`37` mentions, `10.4%`)**, while **AI coding and workflow tools (`Cursor / n8n / Zapier`)** appeared in **`36` JDs (`10.1%`)**. Several companies explicitly list fluency with Claude Code or Cursor as a day-one engineering requirement — not a nice-to-have.

### Reality 4: European Sovereign AI, Robotics, and EU AI Act Compliance Are Driving Real Headcount
Because `Arbeitnow` captures live European engineering hubs, this census surfaces a huge segment invisible in US-only startup datasets:
- **Sovereign AI & GPU Cloud:** `Nebius` (`12` roles, including GPU Compute Systems up to **\$300k**) and `Mistral.ai` (`11` roles).
- **Industrial & Aerospace Physical AI:** `Isar Aerospace` (`6`), `Agile Robots SE` (`3`), `Batch Robotics GmbH` (`3`) — making `Robotics, Mobility & Hardware` the **#1 named vertical (`53` roles)** ahead of `DevTools, Cloud & AI Infra` (`51`).
- **Regulatory Pull:** **GDPR / CCPA (`29`)** and **EU AI Act / NIST AI RMF (`12`)** are the top two compliance mandates in the open market — proving the EU AI Act is now showing up directly in European job specifications.

### Reality 5: Full-Stack AI Engineers (Python + TypeScript) Are the Default Hire Outside Giant Enterprises
In the Fortune 1000 audit, frontend frameworks barely appeared because giant companies split UI, backend, and ML into separate departments. In the open market, **TypeScript / Next.js / React (`81` mentions, `22.7%`)** is the **#4 technical stack overall** — right behind Python (`213`), AWS (`94`), and Kubernetes/Docker (`82`). Companies hiring a single AI engineer (79.3% of employers) need someone who can build the database, the retrieval/agent loop, the eval harness, and the user-facing web app.

---

## 5. Unified Three-Way Market Comparison: All-Market vs. Fortune 1000 vs. Startup ATS

Putting all three live datasets side by side gives a complete map of the 2026 AI job market:

| Market Lens | All-Market Open Census (This Repo) | Fortune 1000 Live Audit | Startup ATS Universe (`expansion.sqlite` + Wave 5) |
|---|---|---|---|
| **Sample Scope** | **4,254** raw jobs → **357** AI postings / **246** companies across 7 open APIs | **1,000** F1000 companies audited → **126** live AI postings / **24** active boards | **3,341** baseline (`389` boards) + **21,328** Wave 5 live postings (`346` boards) |
| **Employer Concentration** | Highly fragmented (**79.3%** single-role companies; top 10 = **17.6%**) | Concentrated in top financial, healthcare, industrial & tech incumbents | Concentrated in venture-backed Series A–D & frontier labs |
| **Top 3 Job Families** | Applied AI (`38.9%`), Agents (`15.1%`), Forward-Deployed (`14.0%`) | Applied AI (`67.5%`), Agents (`9.5%`), Inference/Platform (`7.9%`) | Applied AI, Inference/Infra, Post-Training & Frontier Research |
| **Signature Technical Stack** | Python (`213`), AWS (`94`), K8s (`82`), **TypeScript/React (`81`)**, **Claude (`70`)**, RAG (`69`), LangGraph/MCP (`63`) | **Azure OpenAI (`27`)**, PyTorch (`23`), GCP/Vertex (`22`), AWS/Bedrock (`21`), **Salesforce/SAP/SharePoint** | PyTorch, CUDA/Triton, vLLM/SGLang, Post-Training RL, OpenAI/Anthropic APIs |
| **Dominant Compliance** | GDPR/Privacy (`29`), **EU AI Act / NIST (`12`)**, SOC 2 (`9`) | GDPR/Privacy (`14`), **FedRAMP/Clearance (`12`)**, FDA/HIPAA/SR 11-7 | SOC 2 Type II, basic PII/guardrails |
| **Median USD Base Midpoint** | **\$185,000** (`n = 33`, IQR \$146.3k–\$219.0k) | **\$209,080** (`n = 34`, IQR \$169.2k–\$220.8k) | High variance (lower cash + high equity at Seed; \$220k–\$350k+ at Frontier Labs) |
| **Highest-Paid Job Family** | `JF09 · Security, Safety & Model Risk` (**\$247,500**) | `JF05 · Inference, Serving & AI Platform` (**\$246,150**) | `JF01/JF06 · Frontier Research & GPU Kernels` |

---

## 6. What This Coverage Does Not Show (Honest Methodology Boundaries)

1. **Source-mix geography bias:** Because `Arbeitnow` is one of the largest open, unauthenticated JSON job APIs in the world and skews heavily toward European engineering hubs (Germany, France, Netherlands, UK), `53.2%` of our `357` postings are in `Europe / UK`, while US-heavy aggregators like LinkedIn, Indeed, and Glassdoor sit behind anti-bot WAFs and are intentionally not scraped. Meanwhile, `The Muse` returned `HTTP 403` and was logged honestly as `blocked_antibot`.
2. **Salary disclosure bias:** Only `33` of `357` postings disclosed explicit USD base ranges (mostly US remote boards and HN "Who is Hiring"), because European postings rarely publish numeric salary ranges in job text. All compensation medians strictly reflect the `33` USD-disclosed postings.
3. **Point-in-time snapshot:** Open job boards rotate weekly. Every receipt in `data/all_market_ai_jobs.sqlite` is timestamped (`2026-12-26 UTC`), and re-running `python scripts/run_all_market_sweep.py` appends/deduplicates fresh postings cleanly over time.

---

## 7. Actionable Takeaway: What to Build to Win Across *Every* Segment

If you want one portfolio that converts across **all three markets** — Fortune 1000 enterprises, AI startups, and the 79.3% open-market long tail — build systems at the intersection where all three curves meet:
1. **End-to-End Full-Stack Agent Harness (Python + TypeScript + MCP/Tool Runtime + Deterministic Evals):** Directly matches the #1 open-market surge (`JF04` Agents + `TypeScript/React` + `Anthropic Claude`).
2. **AI Security, Safety & Trust Control Plane:** Commands the **#1 median pay in the open market (\$247,500)** and is a board-level mandate in the Fortune 1000 (`CrowdStrike`, `Vercel`, `Salesforce`, `Nordstrom`).
3. **Production Inference & Grounded RAG Platform with Audit Receipts:** Commands the **#1 median pay in the Fortune 1000 (\$246,150)** and proves you can ship reliable, latency-benchmarked, citation-verified AI systems under real compliance constraints (`GDPR`, `EU AI Act`, `HIPAA`, `SOC 2`).
