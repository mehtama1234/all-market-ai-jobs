"""Broad company-agnostic LinkedIn AI job sweep via ScrapeCreators API for all-market-ai-jobs."""
from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.collectors import _build_posting  # noqa: E402
from all_market_ai_jobs.db import AllMarketJobsDB  # noqa: E402
from all_market_ai_jobs.extractor import is_ai_posting  # noqa: E402

DB_PATH = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
STATE_PATH = REPO_ROOT / "STATE.json"
API_URL = "https://api.scrapecreators.com/v1/linkedin/search/jobs"

LINKEDIN_QUERIES = (
    "AI Engineer",
    "Machine Learning Engineer",
    "Agentic AI Engineer",
    "AI Security Engineer",
    "LLM Inference Engineer",
    "GPU Kernel Engineer",
    "Forward Deployed AI Engineer",
    "Robotics Physical AI Engineer",
    "Post-Training RL Engineer",
    "Clinical AI Healthcare",
    "AI Product Manager",
    "Chief AI Officer",
    "AI Safety Alignment",
    "RAG Applied AI Scientist",
    "AI Solutions Architect",
)

NICHE_LINKEDIN_QUERIES = (
    # JF02 · Post-Training, RL & Alignment
    "RLHF Post-Training Engineer",
    "Reinforcement Learning Alignment LLM",
    "LLM Evaluation Synthetic Data Engineer",
    # JF06 · GPU Kernels, Compilers & Training Infra
    "CUDA Kernel Engineer",
    "Triton MLIR AI Compiler Engineer",
    "Distributed Training NCCL GPU Infrastructure",
    # JF08 · Robotics & Physical AI
    "Embodied AI Robotics Engineer",
    "Autonomous Vehicle Perception SLAM",
    "Robotics Manipulation Sim-to-Real",
    # JF10 · Clinical, Bio & Regulated AI
    "Clinical AI Engineer HIPAA",
    "Computational Biology Drug Discovery AI",
    "Bioinformatics Genomics Machine Learning",
    "Medical Imaging Radiology AI Engineer",
)


def _fetch_page(query: str, location: str, api_key: str, cursor: str | None = None) -> tuple[int, dict[str, Any] | None]:
    params: dict[str, str] = {"query": query, "location": location}
    if cursor:
        params["cursor"] = cursor
    url = f"{API_URL}?{urllib.parse.urlencode(params)}"
    ctx = ssl.create_default_context()
    for attempt in range(3):
        req = urllib.request.Request(
            url,
            headers={"x-api-key": api_key, "User-Agent": "all-market-ai-jobs/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=25, context=ctx) as resp:
                return int(resp.status), json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            code = int(exc.code)
            if code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            return code, None
        except Exception:
            if attempt < 2:
                time.sleep(1.0 * (attempt + 1))
                continue
            return 0, None
    return 0, None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="All-Market LinkedIn AI sweep via ScrapeCreators.")
    parser.add_argument("--pages", type=int, default=6, help="Max pages per query (~10 jobs/page).")
    parser.add_argument("--location", type=str, default="United States")
    parser.add_argument(
        "--niche-only",
        action="store_true",
        help="Run only targeted niche-track queries (JF02, JF06, JF08, JF10).",
    )
    parser.add_argument(
        "--include-niche",
        action="store_true",
        default=True,
        help="Include targeted niche-track queries in full sweep (default: True).",
    )
    args = parser.parse_args(argv)

    api_key = (
        os.environ.get("SCRAPECREATORS_RAW_KEY")
        or os.environ.get("SCRAPECREATORS_API_KEY")
        or os.environ.get("SCRAPE_CREATORS_API_KEY")
    )
    if not api_key:
        print("ERROR: SCRAPECREATORS_API_KEY not set.", file=sys.stderr)
        return 1

    queries = NICHE_LINKEDIN_QUERIES if args.niche_only else (
        LINKEDIN_QUERIES + NICHE_LINKEDIN_QUERIES if args.include_niche else LINKEDIN_QUERIES
    )

    db = AllMarketJobsDB(DB_PATH)
    t0 = time.perf_counter()
    now_utc = datetime.now(timezone.utc).isoformat()
    total_scanned = 0
    total_matched = 0
    last_credits: int | None = None

    try:
        for q in queries:
            cursor: str | None = None
            q_scanned = 0
            q_matched = 0
            for _ in range(args.pages):
                status, data = _fetch_page(q, args.location, api_key, cursor=cursor)
                if status != 200 or not isinstance(data, dict):
                    break
                if data.get("credits_remaining") is not None:
                    last_credits = int(data["credits_remaining"])
                jobs = data.get("jobs") or []
                if not jobs:
                    break
                for j in jobs:
                    if not isinstance(j, dict):
                        continue
                    q_scanned += 1
                    title = str(j.get("title") or "").strip()
                    comp_obj = j.get("company") or {}
                    comp_name = str(comp_obj.get("name") or "Unknown") if isinstance(comp_obj, dict) else str(comp_obj)
                    if not title or not is_ai_posting(title):
                        continue
                    post = _build_posting(
                        source_name="linkedin_scrapecreators",
                        external_id=f"li_{j.get('id') or j.get('url') or title}",
                        company_name=comp_name,
                        title=title,
                        location=str(j.get("location") or ""),
                        description_raw="",
                        url=str(j.get("url") or ""),
                        posted_at=str(j.get("date_posted") or ""),
                        tags=["linkedin", q.lower()],
                        now_utc=now_utc,
                    )
                    db.upsert_posting(post)
                    q_matched += 1
                cursor = data.get("cursor")
                if not cursor:
                    break
            db.commit()
            total_scanned += q_scanned
            total_matched += q_matched
            print(
                f"[{q:30s}] scanned={q_scanned:3d} matched={q_matched:3d} credits_remaining={last_credits}",
                flush=True,
            )

        receipt = {
            "source_key": "linkedin_scrapecreators",
            "source_name": "LinkedIn (ScrapeCreators)",
            "endpoint": API_URL,
            "status": "ok" if total_matched > 0 else "empty",
            "http_status": 200,
            "raw_items_scanned": total_scanned,
            "ai_jobs_matched": total_matched,
            "jds_with_text": 0,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "error_note": "",
            "checked_at_utc": now_utc,
        }
        db.upsert_receipt(receipt)
        db.commit()

        summary = db.summary_counts()
        state = {
            "project": "all-market-ai-jobs",
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            "elapsed_seconds": round(time.perf_counter() - t0, 1),
            **summary,
        }
        STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8", newline="\n")
        print("ALL-MARKET LINKEDIN SWEEP COMPLETE:", json.dumps(summary, indent=2), flush=True)
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
