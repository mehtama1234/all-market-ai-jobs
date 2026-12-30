"""Build deterministic Skill Co-Occurrence & Stack Pairing JSON from all_market_ai_jobs.sqlite."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.cooccurrence import build_stack_cooccurrence

DB_PATH = REPO_ROOT / "data" / "all_market_ai_jobs.sqlite"
OUT_PATH = REPO_ROOT / "data" / "stack_cooccurrence.json"


def run_build_cooccurrence(
    db_path: Path = DB_PATH,
    out_path: Path = OUT_PATH,
    top_n: int = 12,
) -> dict[str, Any]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT posting_hash, title, description_text FROM job_postings ORDER BY posting_hash ASC"
        ).fetchall()
    finally:
        conn.close()

    postings = [dict(r) for r in rows]
    result = build_stack_cooccurrence(postings, top_n=top_n)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(
        f"[OK] Wrote {out_path} ({result['top_n']} top skills, "
        f"{len(result['top_pairs'])} top pairs across {result['total_postings']} postings)"
    )
    return result


if __name__ == "__main__":
    run_build_cooccurrence()
