# All-Market AI Jobs Census — Company-Agnostic Live Sweep & Deep Research

Zero-dependency Python pipeline that scans live AI job postings **irrespective of company** across 9 public job sources (`LinkedIn (ScrapeCreators)`, `Arbeitnow`, `Hacker News Who is Hiring`, `Jobicy`, `Himalayas`, `RemoteOK`, `Working Nomads`, `Remotive`, plus an honest `403` receipt for `The Muse`), deduplicates across boards into SQLite, computes deterministic 12-family / stack / vertical / compliance / salary analytics, and compares the open market against the **Fortune 1000 Live Audit** and **Startup ATS Universe**.

## Snapshot Results (Full-Market Refresh — January 2, 2027 UTC)

- **Sources Audited:** `9` (`8` live `200 OK`, `1` honest `blocked_antibot` `403` on The Muse)
- **Raw Live Jobs Scanned:** `4,211`
- **Deduplicated AI Postings:** `1,362` across **`873` unique employers** (`75.8%` single-role long-tail companies)
- **Full Job Description Coverage:** `1,355 / 1,362` (**`99.49%`**) with full job descriptions
- **All 12 Job Families Covered (Expanded Niche Tracks):** `JF03 Applied AI` (`532`), `JF04 Agents` (`159`), `JF11 Forward-Deployed` (`150`), `JF08 Robotics & Physical AI` (`132`), `JF09 Security & Safety` (`100`), `JF05 Inference & Platform` (`70`), `JF01 Frontier Research` (`64`), `JF12 AI Product & Governance` (`52`), plus expanded specialist tracks `JF02 Post-Training, RL & Alignment` (`41`), `JF06 GPU Kernels, Compilers & Training Infra` (`36`), `JF10 Clinical, Bio & Regulated AI` (`19`), and `JF07 AI Hardware` (`7`)
- **Disclosed USD Base Median Midpoint:** **\$200,000** (`n = 364` USD disclosed salary postings, IQR \$170,000–\$231,150; `JF06 · GPU Kernels, Compilers & Training Infra` leads at **\$230,000** median, followed by `JF05 · Inference, Serving & AI Platform` at **\$210,000**, `JF10 · Clinical, Bio & Regulated AI` at **\$204,750**, and `JF02 · Post-Training, RL & Alignment` at **\$204,500**)

## Live Interactive Tools & Atlas

| Tool | Live URL | Description |
| --- | --- | --- |
| **17-Profile Master Web Atlas** | [mehtama1234.github.io/all-market-ai-jobs/](https://mehtama1234.github.io/all-market-ai-jobs/) | Interactive 3-way AI market atlas covering all 17 AI engineering profiles, live postings, and cross-cohort benchmarks |
| **12-Track 5-Round Interview Simulator** | [interviews.html](https://mehtama1234.github.io/all-market-ai-jobs/interviews.html) | Interactive 5-round technical interview simulator calibrated to all 12 job families (`JF01–JF12`) |
| **Offer & Comp Benchmark Calculator** | [comp-benchmark.html](https://mehtama1234.github.io/all-market-ai-jobs/comp-benchmark.html) | Interactive salary percentile and offer benchmarking tool grounded in 364 disclosed USD postings |
| **Stack Co-Occurrence & Skill Pay Matrix** | [skills.html](https://mehtama1234.github.io/all-market-ai-jobs/skills.html) | Framework co-occurrence graph and skill-to-compensation premium matrix across Python, PyTorch, cloud, RAG, and CUDA stacks |
| **Profile-to-Live-Job Matcher** | [matcher.html](https://mehtama1234.github.io/all-market-ai-jobs/matcher.html) | Filterable skill-and-profile matcher ranking live deduplicated AI openings against candidate stacks |
| **Longitudinal Market Trends** | [trends.html](https://mehtama1234.github.io/all-market-ai-jobs/trends.html) | Multi-snapshot market velocity, track expansion, and disclosed salary shift tracker |
| **Open-Data Feeds & SHA-256 Reproducibility Hub** | [open-data.html](https://mehtama1234.github.io/all-market-ai-jobs/open-data.html) | Direct downloads for CSV, JSON, and Atom feeds with SHA-256 verification manifests |

## Key Artifacts

- **Live Interactive 3-Way AI Jobs & 17-Profile Master Atlas (GitHub Pages):** https://mehtama1234.github.io/all-market-ai-jobs/
- **Unified 17-Profile Master AI Job Profiles Atlas:** [`reports/MASTER_AI_JOB_PROFILES_ATLAS.md`](reports/MASTER_AI_JOB_PROFILES_ATLAS.md)
- **Hand-Written All-Market Research Monograph:** [`reports/ALL_MARKET_AI_JOBS_DEEP_RESEARCH.md`](reports/ALL_MARKET_AI_JOBS_DEEP_RESEARCH.md)
- **SQLite Corpus (Receipts + Postings + Full JDs):** [`data/all_market_ai_jobs.sqlite`](data/all_market_ai_jobs.sqlite)
- **Deterministic Analytics & 3-Way Comparison JSON:** [`data/all_market_analytics.json`](data/all_market_analytics.json)
- **Live Sweep State:** [`STATE.json`](STATE.json)

## Quickstart

```bash
# 1. Run live company-agnostic sweep across all 8 public sources
python scripts/run_all_market_sweep.py

# 2. Recompute deterministic analytics and 3-way comparison
python scripts/analyze_all_market.py

# 3. Run unit/integrity tests and lint
pytest -q
ruff check src scripts tests
```
