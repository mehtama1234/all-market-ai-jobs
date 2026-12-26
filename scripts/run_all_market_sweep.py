"""Run live company-agnostic all-market AI jobs sweep and persist to SQLite."""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.collectors import run_all_collectors
from all_market_ai_jobs.db import AllMarketJobsDB

DB_PATH = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
STATE_PATH = REPO_ROOT / "STATE.json"


def main() -> int:
    t0 = time.perf_counter()
    db = AllMarketJobsDB(DB_PATH)
    try:
        results = run_all_collectors()
        for receipt, posts in results:
            db.upsert_receipt(receipt)
            for p in posts:
                db.upsert_posting(p)
            db.commit()
            print(
                f"[{receipt['source_name']:16s}] status={receipt['status']:15s} "
                f"http={receipt['http_status']:3d} scanned={receipt['raw_items_scanned']:4d} "
                f"ai_matched={receipt['ai_jobs_matched']:4d} full_jds={receipt['jds_with_text']:4d} "
                f"({receipt['elapsed_ms']:.0f}ms)",
                flush=True,
            )
        summary = db.summary_counts()
        state = {
            "project": "all-market-ai-jobs",
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            "elapsed_seconds": round(time.perf_counter() - t0, 1),
            **summary,
        }
        STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        print("ALL-MARKET SWEEP COMPLETE:", json.dumps(summary, indent=2), flush=True)
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
