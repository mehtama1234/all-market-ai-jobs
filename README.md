# All-Market AI Jobs Census — Company-Agnostic Live Sweep & Deep Research

Zero-dependency Python pipeline that scans live AI job postings **irrespective of company** across 8 open, public job APIs (`Arbeitnow`, `Hacker News Who is Hiring`, `Jobicy`, `Himalayas`, `RemoteOK`, `Working Nomads`, `Remotive`, plus an honest `403` receipt for `The Muse`), deduplicates across boards into SQLite, computes deterministic 12-family / stack / vertical / compliance / salary analytics, and compares the open market against the **Fortune 1000 Live Audit** and **Startup ATS Universe**.

## Snapshot Results (December 26, 2026 UTC)

- **Sources Audited:** `8` (`7` live `200 OK`, `1` honest `blocked_antibot` `403` on The Muse)
- **Raw Live Jobs Scanned:** `4,254`
- **Deduplicated AI Postings:** `357` (**`100%`** with full job descriptions) across **`246` unique employers** (`79.3%` single-role long-tail companies)
- **All 12 Job Families Covered:** `JF03 Applied AI` (`38.9%`), `JF04 Agents` (`15.1%`), `JF11 Forward-Deployed` (`14.0%`), `JF09 Security & Safety` (`8.4%`), `JF08 Robotics` (`7.3%`), `JF05 Platform/Inference` (`5.9%`), plus `JF01`, `JF02`, `JF06`, `JF07`, `JF10`, `JF12`
- **Disclosed USD Base Median Midpoint:** **\$185,000** (`n = 33`, IQR \$146,250–\$218,975; `JF09 · Security, Safety & Model Risk` median **\$247,500**)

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
