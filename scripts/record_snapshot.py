"""Record a dated longitudinal snapshot and recompute week-over-week trend deltas."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from all_market_ai_jobs.trends import compute_trend_deltas, save_dated_snapshot

DEFAULT_ANALYTICS = REPO_ROOT / "data" / "all_market_analytics.json"
DEFAULT_HISTORY_DIR = REPO_ROOT / "data" / "history"
DEFAULT_OUT = REPO_ROOT / "data" / "trend_deltas.json"


def record_snapshot(
    analytics_path: Path = DEFAULT_ANALYTICS,
    history_dir: Path = DEFAULT_HISTORY_DIR,
    out_path: Path = DEFAULT_OUT,
    date_str: str | None = None,
) -> tuple[Path, Path]:
    analytics = json.loads(analytics_path.read_text(encoding="utf-8"))
    snapshot_path = save_dated_snapshot(analytics, history_dir, date_str=date_str)
    trends = compute_trend_deltas(history_dir)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(trends, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"[OK] Recorded snapshot {snapshot_path.name} and wrote {out_path} "
        f"(mode={trends['mode']}, snapshots={trends['snapshot_count']})"
    )
    return snapshot_path, out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Archive a dated AI jobs snapshot and update trend deltas.")
    parser.add_argument("--analytics", type=Path, default=DEFAULT_ANALYTICS)
    parser.add_argument("--history-dir", type=Path, default=DEFAULT_HISTORY_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--date", type=str, default=None, help="Optional YYYY-MM-DD override")
    args = parser.parse_args()
    record_snapshot(
        analytics_path=args.analytics,
        history_dir=args.history_dir,
        out_path=args.out,
        date_str=args.date,
    )


if __name__ == "__main__":
    main()
