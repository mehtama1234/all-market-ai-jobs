"""Build zero-CDN Signal Desk Longitudinal Market Trends & Track Velocity Dashboard (docs/trends.html)."""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_HISTORY_DIR = REPO_ROOT / "data" / "history"
DEFAULT_DELTAS = REPO_ROOT / "data" / "trend_deltas.json"
DEFAULT_OUT = REPO_ROOT / "docs" / "trends.html"

NICHE_HIGHLIGHT_IDS = ("JF02", "JF06", "JF08", "JF10")
ALL_FAMILY_IDS = tuple(f"JF{i:02d}" for i in range(1, 13))


def _safe_json_for_html(payload: Any) -> str:
    """Serialize JSON safely for embedding inside an HTML <script type='application/json'> block."""
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _family_id(label: str) -> str:
    return label.split("·", 1)[0].strip() if "·" in label else label.strip()


def _family_short_name(label: str) -> str:
    if "·" in label:
        return label.split("·", 1)[1].strip()
    return label.strip()


def _pct_change(prev: int | float, curr: int | float) -> float | None:
    if prev == 0:
        return None
    return round(((curr - prev) / prev) * 100.0, 1)


def load_trends_payload(
    history_dir: Path = DEFAULT_HISTORY_DIR,
    deltas_path: Path = DEFAULT_DELTAS,
) -> dict[str, Any]:
    """Load all dated longitudinal snapshots and trend_deltas.json into a normalized payload."""
    snap_files = sorted(history_dir.glob("*.json"))
    if not snap_files:
        raise FileNotFoundError(f"No snapshot JSON files found in {history_dir}")

    snapshots: list[dict[str, Any]] = []
    family_labels: dict[str, str] = {}
    all_stacks: set[str] = set()

    for path in snap_files:
        data = json.loads(path.read_text(encoding="utf-8"))
        cov = data.get("coverage", {})
        sal = data.get("salary_summary", {})
        raw_fams = data.get("by_job_family", {})
        fam_by_id: dict[str, int] = {}
        for fam_label, count in raw_fams.items():
            fid = _family_id(fam_label)
            family_labels[fid] = fam_label
            fam_by_id[fid] = int(count)

        stacks = {k: int(v) for k, v in data.get("cloud_ai_stack_mentions", {}).items()}
        all_stacks.update(stacks.keys())

        dedup = int(cov.get("deduplicated_ai_postings", 0))
        full_jd = int(cov.get("postings_with_full_jd", 0))
        full_jd_pct = round((full_jd / dedup) * 100.0, 1) if dedup > 0 else 0.0

        snapshots.append(
            {
                "date": str(data.get("date") or path.stem),
                "raw_items_scanned": int(cov.get("raw_items_scanned", 0)),
                "deduplicated_ai_postings": dedup,
                "unique_companies_hiring_ai": int(cov.get("unique_companies_hiring_ai", 0)),
                "postings_with_full_jd": full_jd,
                "full_jd_pct": full_jd_pct,
                "long_tail_company_share_pct": float(cov.get("long_tail_company_share_pct", 0.0)),
                "top10_company_posting_share_pct": float(cov.get("top10_company_posting_share_pct", 0.0)),
                "usd_postings_with_salary": int(sal.get("usd_postings_with_salary", 0)),
                "median_midpoint_usd": int(sal.get("median_midpoint_usd", 0)),
                "p25_midpoint_usd": int(sal.get("p25_midpoint_usd", 0)),
                "p75_midpoint_usd": int(sal.get("p75_midpoint_usd", 0)),
                "families": {fid: fam_by_id.get(fid, 0) for fid in ALL_FAMILY_IDS},
                "stacks": stacks,
                "top_companies": data.get("top_companies", []),
            }
        )

    deltas_data: dict[str, Any] = {}
    if deltas_path.exists():
        deltas_data = json.loads(deltas_path.read_text(encoding="utf-8"))

    first = snapshots[0]
    latest = snapshots[-1]
    prev = snapshots[-2] if len(snapshots) >= 2 else snapshots[0]

    families_meta: list[dict[str, Any]] = []
    for fid in ALL_FAMILY_IDS:
        full_label = family_labels.get(fid, fid)
        series_vals = [s["families"].get(fid, 0) for s in snapshots]
        c_first = series_vals[0]
        c_prev = series_vals[-2] if len(series_vals) >= 2 else series_vals[0]
        c_latest = series_vals[-1]
        families_meta.append(
            {
                "id": fid,
                "label": full_label,
                "short_name": _family_short_name(full_label),
                "is_niche": fid in NICHE_HIGHLIGHT_IDS,
                "series": series_vals,
                "first": c_first,
                "previous": c_prev,
                "latest": c_latest,
                "delta_span": c_latest - c_first,
                "pct_span": _pct_change(c_first, c_latest),
                "delta_step": c_latest - c_prev,
                "pct_step": _pct_change(c_prev, c_latest),
            }
        )

    metrics_meta = [
        {
            "key": "deduplicated_ai_postings",
            "label": "Deduplicated AI Postings",
            "short": "AI Postings",
            "unit": "postings",
            "accent": "#9a4a22",
            "description": "Deduplicated active AI job postings indexed across all audited open sources and niche sweeps.",
        },
        {
            "key": "unique_companies_hiring_ai",
            "label": "Unique Employers Hiring AI",
            "short": "Unique Employers",
            "unit": "companies",
            "accent": "#1f1b18",
            "description": "Distinct organizations with at least one active deduplicated AI posting in the snapshot.",
        },
        {
            "key": "postings_with_full_jd",
            "label": "Full-JD Coverage",
            "short": "Full JDs",
            "unit": "full JDs",
            "accent": "#783717",
            "description": "Postings containing complete parsed job description text used for stack, track, and salary extraction.",
        },
        {
            "key": "usd_postings_with_salary",
            "label": "Disclosed USD Salary Postings",
            "short": "USD Salary Bands",
            "unit": "USD bands",
            "accent": "#9a4a22",
            "description": "Postings with explicit USD base salary bands extracted directly from job feeds and full descriptions.",
        },
    ]

    return {
        "schema": "all_market_ai_jobs.trends_dashboard.v1",
        "snapshot_count": len(snapshots),
        "first_date": first["date"],
        "previous_date": prev["date"],
        "latest_date": latest["date"],
        "cron_schedule": deltas_data.get("cron_schedule", "Every Monday at 14:00 UTC"),
        "snapshots": snapshots,
        "metrics": metrics_meta,
        "families": families_meta,
        "niche_ids": list(NICHE_HIGHLIGHT_IDS),
        "deltas": deltas_data.get("deltas", {}),
    }


def _build_sparkline_svg(values: list[int], stroke: str) -> str:
    """Render a compact inline SVG sparkline for KPI cards."""
    if not values:
        return ""
    w, h = 160, 40
    pad_x, pad_y = 6, 6
    vmin = min(values)
    vmax = max(values)
    span = max(vmax - vmin, 1)
    n = len(values)
    pts: list[tuple[float, float]] = []
    for idx, val in enumerate(values):
        x = pad_x + (idx / max(n - 1, 1)) * (w - 2 * pad_x)
        y = (h - pad_y) - ((val - vmin) / span) * (h - 2 * pad_y)
        pts.append((round(x, 1), round(y, 1)))
    poly_pts = " ".join(f"{x},{y}" for x, y in pts)
    area_pts = f"{pts[0][0]},{h - pad_y} {poly_pts} {pts[-1][0]},{h - pad_y}"
    circles = "".join(
        f'<circle cx="{x}" cy="{y}" r="2.6" fill="{stroke}" />' for x, y in pts
    )
    return (
        f'<svg class="spark-svg" viewBox="0 0 {w} {h}" role="img" aria-hidden="true">'
        f'<polygon points="{area_pts}" fill="{stroke}" fill-opacity="0.12" />'
        f'<polyline points="{poly_pts}" fill="none" stroke="{stroke}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" />'
        f"{circles}"
        f"</svg>"
    )


def _render_initial_hero_svg(payload: dict[str, Any], metric_key: str = "deduplicated_ai_postings") -> str:
    """Pre-render the primary longitudinal inline SVG chart for immediate first paint and noscript support."""
    snaps = payload["snapshots"]
    metric = next(m for m in payload["metrics"] if m["key"] == metric_key)
    values = [int(s[metric_key]) for s in snaps]
    dates = [s["date"] for s in snaps]

    w, h = 760, 270
    pad_l, pad_r, pad_t, pad_b = 58, 30, 28, 40
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    vmax = max(values) if values else 1
    y_max = max(int(vmax * 1.15), 10)
    grid_lines: list[str] = []
    for step in range(5):
        frac = step / 4
        y_val = int(round(y_max * frac))
        y_pos = round(pad_t + plot_h - frac * plot_h, 1)
        grid_lines.append(
            f'<line x1="{pad_l}" y1="{y_pos}" x2="{w - pad_r}" y2="{y_pos}" '
            f'stroke="#d8cebe" stroke-width="1" stroke-dasharray="3,3" />'
            f'<text x="{pad_l - 8}" y="{y_pos + 4}" text-anchor="end" '
            f'fill="#786d63" font-size="11" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">{y_val:,}</text>'
        )

    pts: list[tuple[float, float]] = []
    n = len(values)
    for idx, val in enumerate(values):
        x = pad_l + (idx / max(n - 1, 1)) * plot_w
        y = pad_t + plot_h - (val / y_max) * plot_h
        pts.append((round(x, 1), round(y, 1)))

    line_pts = " ".join(f"{x},{y}" for x, y in pts)
    area_pts = f"{pts[0][0]},{pad_t + plot_h} {line_pts} {pts[-1][0]},{pad_t + plot_h}"
    stroke = metric["accent"]

    markers: list[str] = []
    for (x, y), val, dt in zip(pts, values, dates, strict=True):
        markers.append(
            f'<circle cx="{x}" cy="{y}" r="5" fill="#faf6ee" stroke="{stroke}" stroke-width="2.5" />'
            f'<text x="{x}" y="{y - 11}" text-anchor="middle" fill="#1f1b18" font-size="12" '
            f'font-weight="700" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">{val:,}</text>'
            f'<text x="{x}" y="{h - 14}" text-anchor="middle" fill="#574e46" font-size="11" '
            f'font-family="ui-monospace, SFMono-Regular, Menlo, monospace">{html.escape(dt)}</text>'
        )

    return (
        f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" '
        f'aria-label="{html.escape(metric["label"])} longitudinal trend chart">'
        f"{''.join(grid_lines)}"
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{w - pad_r}" y2="{pad_t + plot_h}" stroke="#b9ab96" stroke-width="1.2" />'
        f'<polygon points="{area_pts}" fill="{stroke}" fill-opacity="0.12" />'
        f'<polyline points="{line_pts}" fill="none" stroke="{stroke}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" />'
        f"{''.join(markers)}"
        f"</svg>"
    )


def _render_niche_svg(payload: dict[str, Any]) -> str:
    """Render an inline multi-series SVG chart for JF02, JF06, JF08, and JF10 across all 5 snapshots."""
    snaps = payload["snapshots"]
    dates = [s["date"] for s in snaps]
    niche_fams = [f for f in payload["families"] if f["is_niche"]]

    # Ink-and-Paper distinct styles (zero green: rust, ink, dark rust dashed, muted warm brown dotted)
    series_styles = {
        "JF08": {"stroke": "#9a4a22", "dash": "", "width": "3"},
        "JF02": {"stroke": "#1f1b18", "dash": "", "width": "2.6"},
        "JF06": {"stroke": "#783717", "dash": "6,4", "width": "2.4"},
        "JF10": {"stroke": "#6c5d51", "dash": "2,3", "width": "2.4"},
    }

    w, h = 760, 270
    pad_l, pad_r, pad_t, pad_b = 50, 110, 24, 40
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    all_vals = [v for f in niche_fams for v in f["series"]]
    y_max = max(int(max(all_vals) * 1.15), 10) if all_vals else 10

    grid: list[str] = []
    for step in range(5):
        frac = step / 4
        y_val = int(round(y_max * frac))
        y_pos = round(pad_t + plot_h - frac * plot_h, 1)
        grid.append(
            f'<line x1="{pad_l}" y1="{y_pos}" x2="{w - pad_r}" y2="{y_pos}" '
            f'stroke="#d8cebe" stroke-width="1" stroke-dasharray="3,3" />'
            f'<text x="{pad_l - 8}" y="{y_pos + 4}" text-anchor="end" fill="#786d63" '
            f'font-size="11" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">{y_val}</text>'
        )

    n = len(dates)
    x_labels: list[str] = []
    for idx, dt in enumerate(dates):
        x = round(pad_l + (idx / max(n - 1, 1)) * plot_w, 1)
        x_labels.append(
            f'<text x="{x}" y="{h - 14}" text-anchor="middle" fill="#574e46" '
            f'font-size="11" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">{html.escape(dt)}</text>'
        )

    # Sort niche families by latest value descending for clean right-side label placement
    ordered = sorted(niche_fams, key=lambda x: -x["latest"])
    used_label_y: list[float] = []
    paths: list[str] = []

    for fam in ordered:
        fid = fam["id"]
        st = series_styles.get(fid, {"stroke": "#1f1b18", "dash": "", "width": "2.2"})
        pts: list[tuple[float, float]] = []
        for idx, val in enumerate(fam["series"]):
            x = round(pad_l + (idx / max(n - 1, 1)) * plot_w, 1)
            y = round(pad_t + plot_h - (val / y_max) * plot_h, 1)
            pts.append((x, y))
        poly = " ".join(f"{x},{y}" for x, y in pts)
        dash_attr = f' stroke-dasharray="{st["dash"]}"' if st["dash"] else ""
        paths.append(
            f'<polyline points="{poly}" fill="none" stroke="{st["stroke"]}" '
            f'stroke-width="{st["width"]}"{dash_attr} stroke-linejoin="round" stroke-linecap="round" />'
        )
        for x, y in pts:
            paths.append(
                f'<circle cx="{x}" cy="{y}" r="3.6" fill="#faf6ee" stroke="{st["stroke"]}" stroke-width="2" />'
            )

        end_x, end_y = pts[-1]
        label_y = end_y + 4
        for prev_y in used_label_y:
            if abs(label_y - prev_y) < 15:
                label_y = prev_y + 15
        used_label_y.append(label_y)
        paths.append(
            f'<text x="{end_x + 10}" y="{round(label_y, 1)}" fill="{st["stroke"]}" font-size="11.5" '
            f'font-weight="700" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">'
            f'{html.escape(fid)} ({fam["latest"]})</text>'
        )

    return (
        f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" '
        f'aria-label="Niche track expansion across snapshots for JF02, JF06, JF08, and JF10">'
        f"{''.join(grid)}"
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{w - pad_r}" y2="{pad_t + plot_h}" stroke="#b9ab96" stroke-width="1.2" />'
        f"{''.join(x_labels)}"
        f"{''.join(paths)}"
        f"</svg>"
    )


def render_trends_html(payload: dict[str, Any]) -> str:
    """Render the complete zero-CDN Signal Desk Longitudinal Trends HTML page."""
    snaps = payload["snapshots"]
    first = snaps[0]
    latest = snaps[-1]
    snap_count = payload["snapshot_count"]

    kpi_cards_html: list[str] = []
    for m in payload["metrics"]:
        key = m["key"]
        vals = [int(s[key]) for s in snaps]
        v_first = vals[0]
        v_latest = vals[-1]
        delta = v_latest - v_first
        pct = _pct_change(v_first, v_latest)
        pct_str = f"+{pct:.1f}%" if (pct is not None and pct >= 0) else (f"{pct:.1f}%" if pct is not None else "n/a")
        spark = _build_sparkline_svg(vals, m["accent"])
        active_cls = " is-active" if key == "deduplicated_ai_postings" else ""
        kpi_cards_html.append(
            f'<button type="button" class="kpi-card{active_cls}" data-metric="{html.escape(key)}">'
            f'<div class="kpi-top">'
            f'<span class="kpi-label">{html.escape(m["short"])}</span>'
            f'<span class="kpi-badge">+{delta:,} ({pct_str})</span>'
            f"</div>"
            f'<div class="kpi-value">{v_latest:,}</div>'
            f'<div class="kpi-sub">{html.escape(first["date"])}: {v_first:,} &rarr; {html.escape(latest["date"])}: {v_latest:,}</div>'
            f"{spark}"
            f"</button>"
        )

    niche_cards_html: list[str] = []
    niche_fams = [f for f in payload["families"] if f["is_niche"]]
    for fam in niche_fams:
        pct_span = fam["pct_span"]
        pct_txt = f"+{pct_span:,.1f}%" if pct_span is not None else "n/a"
        niche_cards_html.append(
            f'<div class="niche-card">'
            f'<div class="niche-head">'
            f'<span class="niche-id">{html.escape(fam["id"])}</span>'
            f'<span class="niche-pct">{pct_txt}</span>'
            f"</div>"
            f'<div class="niche-title">{html.escape(fam["short_name"])}</div>'
            f'<div class="niche-counts">{fam["first"]} &rarr; <strong>{fam["latest"]}</strong> '
            f'<span class="niche-delta">(+{fam["delta_span"]} across {snap_count} snapshots)</span></div>'
            f"</div>"
        )

    date_options_html = "\n".join(
        f'<option value="{idx}">{html.escape(s["date"])} ({s["deduplicated_ai_postings"]:,} postings)</option>'
        for idx, s in enumerate(snaps)
    )

    rising_stacks = payload.get("deltas", {}).get("fastest_rising_stacks", [])[:8]
    rising_stacks_html = "\n".join(
        f'<tr>'
        f'<td class="col-name">{html.escape(item["name"])}</td>'
        f'<td class="num">{int(item["previous"]):,}</td>'
        f'<td class="num"><strong>{int(item["current"]):,}</strong></td>'
        f'<td class="num"><span class="delta-pill">+{int(item["delta"]):,} (+{float(item["delta_pct"]):.1f}%)</span></td>'
        f"</tr>"
        for item in rising_stacks
    )

    new_companies = payload.get("deltas", {}).get("new_top_companies", [])
    new_companies_html = "\n".join(
        f'<span class="company-chip"><strong>{html.escape(c["company"])}</strong> &middot; {int(c["ai_postings"])} roles</span>'
        for c in new_companies
    )

    initial_hero_svg = _render_initial_hero_svg(payload, "deduplicated_ai_postings")
    niche_svg = _render_niche_svg(payload)
    embedded_json = _safe_json_for_html(payload)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Signal Desk &middot; Longitudinal Market Trends &amp; Track Velocity</title>
<meta name="description" content="Zero-CDN Signal Desk longitudinal trend dashboard tracking {latest['deduplicated_ai_postings']:,} deduplicated AI postings, {latest['unique_companies_hiring_ai']:,} unique employers, {latest['postings_with_full_jd']:,} full JDs, and {latest['usd_postings_with_salary']:,} USD salary bands across {snap_count} dated snapshots.">
<style>
:root {{
  --paper: #f3ede2;
  --card: #faf6ee;
  --card-alt: #ede4d5;
  --ink: #1f1b18;
  --ink-muted: #574e46;
  --ink-faint: #786d63;
  --rule: #d8cebe;
  --rule-strong: #b9ab96;
  --rust: #9a4a22;
  --rust-dark: #783717;
  --rust-soft: #f2e1d5;
  --rust-border: #d4a48a;
  --shadow: 0 1px 2px rgba(31, 27, 24, 0.06), 0 8px 22px rgba(31, 27, 24, 0.05);
  --radius: 8px;
  --font-serif: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "Times New Roman", serif;
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace;
}}

*, *::before, *::after {{ box-sizing: border-box; }}
html {{ scroll-behavior: smooth; }}

body {{
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 14.5px;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}}

a {{
  color: var(--rust);
  text-decoration: none;
}}

a:hover {{
  color: var(--rust-dark);
  text-decoration: underline;
}}

code {{
  font-family: var(--font-mono);
  font-size: 0.9em;
  background: var(--card-alt);
  padding: 1px 5px;
  border-radius: 4px;
}}

.wrap {{
  max-width: 1180px;
  margin: 0 auto;
  padding: 0 20px;
}}

/* Topbar */
.topbar {{
  position: sticky;
  top: 0;
  z-index: 40;
  background: rgba(243, 237, 226, 0.95);
  backdrop-filter: blur(6px);
  border-bottom: 1px solid var(--rule);
}}

.topbar-inner {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 11px 0;
  flex-wrap: wrap;
}}

.brand {{
  display: flex;
  align-items: baseline;
  gap: 9px;
}}

.brand-mark {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: var(--ink);
  color: var(--card);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
}}

.brand-name {{
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 700;
  color: var(--ink);
  letter-spacing: -0.01em;
}}

.brand-sub {{
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--rust);
  font-weight: 700;
}}

.top-nav {{
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}}

.nav-link {{
  display: inline-flex;
  align-items: center;
  padding: 5px 10px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink);
  font-size: 12px;
  font-weight: 600;
  font-family: var(--font-sans);
  transition: border-color 0.14s ease, color 0.14s ease, background 0.14s ease;
}}

.nav-link:hover {{
  border-color: var(--rust);
  color: var(--rust);
  text-decoration: none;
}}

.nav-link.active {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

/* Masthead */
.masthead {{
  padding: 28px 0 18px;
  border-bottom: 1px solid var(--rule);
}}

.eyebrow {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--rust);
  margin-bottom: 8px;
}}

.masthead h1 {{
  margin: 0 0 10px;
  font-family: var(--font-serif);
  font-size: clamp(26px, 3.6vw, 36px);
  line-height: 1.16;
  color: var(--ink);
  letter-spacing: -0.015em;
}}

.lede {{
  margin: 0;
  max-width: 820px;
  color: var(--ink-muted);
  font-size: 15px;
}}

/* KPI Strip */
.kpi-grid {{
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin: 22px 0;
}}

@media (max-width: 900px) {{
  .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}

@media (max-width: 540px) {{
  .kpi-grid {{ grid-template-columns: minmax(0, 1fr); }}
}}

.kpi-card {{
  text-align: left;
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius);
  padding: 14px 15px 10px;
  box-shadow: var(--shadow);
  cursor: pointer;
  font-family: inherit;
  color: inherit;
  min-width: 0;
  transition: border-color 0.15s ease, transform 0.12s ease;
}}

.kpi-card:hover {{
  border-color: var(--rust);
  transform: translateY(-1px);
}}

.kpi-card.is-active {{
  border-color: var(--rust);
  box-shadow: 0 0 0 2px rgba(154, 74, 34, 0.16), var(--shadow);
}}

.kpi-top {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}}

.kpi-label {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-muted);
}}

.kpi-badge {{
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 999px;
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  color: var(--rust-dark);
  white-space: nowrap;
}}

.kpi-value {{
  font-family: var(--font-serif);
  font-size: 30px;
  font-weight: 700;
  line-height: 1.1;
  color: var(--ink);
  font-variant-numeric: tabular-nums;
}}

.kpi-sub {{
  margin-top: 4px;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}}

.spark-svg {{
  display: block;
  width: 100%;
  height: 38px;
  margin-top: 6px;
}}

/* Panels */
.panel {{
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius);
  padding: 20px 22px;
  margin-bottom: 20px;
  box-shadow: var(--shadow);
  min-width: 0;
  max-width: 100%;
}}

.panel-header {{
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
  flex-wrap: wrap;
  margin-bottom: 14px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--rule);
}}

.panel-header h2 {{
  margin: 0 0 4px;
  font-family: var(--font-serif);
  font-size: 21px;
  color: var(--ink);
}}

.panel-sub {{
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-muted);
}}

.pill-bar {{
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}}

.pill-btn {{
  padding: 6px 11px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.14s ease, border-color 0.14s ease, color 0.14s ease;
}}

.pill-btn:hover {{
  border-color: var(--rust);
  color: var(--rust);
}}

.pill-btn.active {{
  background: var(--rust);
  border-color: var(--rust);
  color: var(--card);
}}

.chart-stage {{
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 7px;
  padding: 12px 14px;
  overflow-x: auto;
}}

.chart-svg {{
  display: block;
  width: 100%;
  min-width: 560px;
  height: auto;
}}

.chart-meta {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 10px;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-muted);
}}

/* Niche Track Cards */
.niche-grid {{
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}}

@media (max-width: 860px) {{
  .niche-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}

@media (max-width: 520px) {{
  .niche-grid {{ grid-template-columns: minmax(0, 1fr); }}
}}

.niche-card {{
  background: var(--paper);
  border: 1px solid var(--rule-strong);
  border-left: 3px solid var(--rust);
  border-radius: 6px;
  padding: 11px 12px;
  min-width: 0;
}}

.niche-head {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}}

.niche-id {{
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--ink);
}}

.niche-pct {{
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 700;
  color: var(--rust-dark);
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  border-radius: 999px;
  padding: 1px 7px;
}}

.niche-title {{
  font-size: 13px;
  font-weight: 700;
  color: var(--ink);
  margin-bottom: 4px;
}}

.niche-counts {{
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-muted);
}}

.niche-delta {{
  display: block;
  font-size: 11px;
  color: var(--ink-faint);
  margin-top: 2px;
}}

/* Tables */
.table-wrap {{
  overflow-x: auto;
  border: 1px solid var(--rule);
  border-radius: 7px;
  background: var(--card);
}}

table.data-table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}}

table.data-table thead th {{
  background: var(--card-alt);
  color: var(--ink-muted);
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  text-align: left;
  padding: 10px 12px;
  border-bottom: 1px solid var(--rule-strong);
  white-space: nowrap;
}}

table.data-table thead th.num,
table.data-table tbody td.num {{
  text-align: right;
  font-variant-numeric: tabular-nums;
  font-family: var(--font-mono);
}}

table.data-table tbody td {{
  padding: 9px 12px;
  border-bottom: 1px solid var(--rule);
  vertical-align: middle;
}}

table.data-table tbody tr:last-child td {{
  border-bottom: none;
}}

table.data-table tbody tr:hover {{
  background: var(--paper);
}}

table.data-table tbody tr.is-niche {{
  background: rgba(154, 74, 34, 0.05);
}}

.col-name {{
  font-weight: 600;
  color: var(--ink);
}}

.niche-tag {{
  display: inline-block;
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 4px;
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 700;
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  color: var(--rust-dark);
  text-transform: uppercase;
}}

.bar-track {{
  width: 120px;
  height: 9px;
  border-radius: 999px;
  background: var(--card-alt);
  border: 1px solid var(--rule);
  overflow: hidden;
  display: inline-block;
  vertical-align: middle;
}}

.bar-fill {{
  height: 100%;
  border-radius: 999px;
  background: var(--rust);
}}

.bar-fill.ink {{
  background: var(--ink);
}}

.delta-pill {{
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  color: var(--rust-dark);
  white-space: nowrap;
}}

.delta-pill.flat {{
  background: var(--card-alt);
  border-color: var(--rule-strong);
  color: var(--ink-muted);
}}

/* Comparison Controls */
.compare-controls {{
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}}

.select-group {{
  display: flex;
  align-items: center;
  gap: 6px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}}

.select-group select {{
  padding: 6px 9px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 600;
  max-width: 100%;
}}

.two-col {{
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
  gap: 18px;
}}

@media (max-width: 880px) {{
  .two-col {{ grid-template-columns: minmax(0, 1fr); }}
}}

.chip-wrap {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}}

.company-chip {{
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 10px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--paper);
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink);
}}

/* Boundary Box */
.boundary-box {{
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-left: 4px solid var(--rust);
  border-radius: var(--radius);
  padding: 18px 20px;
  margin-top: 22px;
}}

.boundary-box h2 {{
  margin: 0 0 10px;
  font-family: var(--font-serif);
  font-size: 18px;
  color: var(--ink);
}}

.boundary-list {{
  margin: 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  color: var(--ink-muted);
}}

.boundary-list strong {{
  color: var(--ink);
}}

/* Footer */
.page-footer {{
  margin: 24px 0 36px;
  padding-top: 16px;
  border-top: 1px solid var(--rule);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-faint);
}}

.footer-links {{
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}}

.footer-pill {{
  padding: 4px 10px;
  border-radius: 6px;
  border: 1px solid var(--rule-strong);
  background: var(--card);
  color: var(--ink);
  font-weight: 600;
}}

.footer-pill:hover {{
  border-color: var(--rust);
  color: var(--rust);
  text-decoration: none;
}}

@media print {{
  .topbar, .pill-bar, .compare-controls {{ display: none !important; }}
  body {{ background: #ffffff; }}
  .panel, .kpi-card {{ box-shadow: none; break-inside: avoid; }}
}}
</style>
</head>
<body>

<header class="topbar">
  <div class="wrap topbar-inner">
    <div class="brand">
      <span class="brand-mark">SD</span>
      <span class="brand-name">Signal Desk</span>
      <span class="brand-sub">Longitudinal Trends &amp; Velocity</span>
    </div>
    <nav class="top-nav" aria-label="Primary Navigation">
      <a class="nav-link" href="index.html">3-Way Web Atlas</a>
      <a class="nav-link" href="digest.html">Market Pulse Digest</a>
      <a class="nav-link" href="interviews.html">12-Track Interviews</a>
      <a class="nav-link" href="comp-benchmark.html">Comp Benchmark</a>
      <a class="nav-link" href="skills.html">Skills Matrix</a>
      <a class="nav-link" href="matcher.html">Profile Matcher</a>
      <a class="nav-link active" href="trends.html" aria-current="page">Market Trends</a>
    </nav>
  </div>
</header>

<main class="wrap">
  <section class="masthead">
    <div class="eyebrow">Longitudinal Corpus Telemetry &middot; {snap_count} Dated Snapshots ({html.escape(first['date'])} &rarr; {html.escape(latest['date'])}) &middot; Zero External CDNs</div>
    <h1>Longitudinal Market Trends &amp; Track Velocity</h1>
    <p class="lede">
      Empirical snapshot history across <code>data/history/*.json</code> and <code>data/trend_deltas.json</code>, tracking deduplicated AI postings ({first['deduplicated_ai_postings']:,} &rarr; {latest['deduplicated_ai_postings']:,}), unique employers ({first['unique_companies_hiring_ai']:,} &rarr; {latest['unique_companies_hiring_ai']:,}), full-JD extraction ({first['postings_with_full_jd']:,} &rarr; {latest['postings_with_full_jd']:,}), disclosed USD salary bands ({first['usd_postings_with_salary']:,} &rarr; {latest['usd_postings_with_salary']:,}), and niche-track expansion across JF01&ndash;JF12.
    </p>
  </section>

  <!-- 4-Up KPI + Sparkline Strip (acts as interactive metric selector) -->
  <section class="kpi-grid" aria-label="Core Longitudinal Metrics">
    {''.join(kpi_cards_html)}
  </section>

  <!-- Primary Longitudinal Metric Chart -->
  <section class="panel" id="metric-panel">
    <div class="panel-header">
      <div>
        <h2 id="heroChartTitle">Deduplicated AI Postings ({html.escape(first['date'])} &rarr; {html.escape(latest['date'])})</h2>
        <p class="panel-sub" id="heroChartDesc">Deduplicated active AI job postings indexed across all audited open sources and niche sweeps.</p>
      </div>
      <div class="pill-bar" role="group" aria-label="Metric Selector" id="metricSelector">
        <button type="button" class="pill-btn active" data-metric="deduplicated_ai_postings">AI Postings</button>
        <button type="button" class="pill-btn" data-metric="unique_companies_hiring_ai">Unique Employers</button>
        <button type="button" class="pill-btn" data-metric="postings_with_full_jd">Full-JD Coverage</button>
        <button type="button" class="pill-btn" data-metric="usd_postings_with_salary">USD Salary Bands</button>
      </div>
    </div>
    <div class="chart-stage" id="heroChartStage">
      {initial_hero_svg}
    </div>
    <div class="chart-meta">
      <span id="heroChartStat">Latest: {latest['deduplicated_ai_postings']:,} postings &middot; Span change: +{latest['deduplicated_ai_postings'] - first['deduplicated_ai_postings']:,}</span>
      <span>Schedule: {html.escape(payload['cron_schedule'])}</span>
    </div>
  </section>

  <!-- Track Velocity & Niche-Track Expansion -->
  <section class="panel" id="track-velocity">
    <div class="panel-header">
      <div>
        <h2>Track Velocity &amp; Niche-Track Expansion (JF02, JF06, JF08, JF10)</h2>
        <p class="panel-sub">Multi-snapshot trajectory of specialized frontier tracks alongside all 12 technical job families.</p>
      </div>
      <div class="pill-bar" role="group" aria-label="Velocity Window" id="velocityModeBar">
        <button type="button" class="pill-btn active" data-window="span">Full Span ({html.escape(first['date'])} &rarr; {html.escape(latest['date'])})</button>
        <button type="button" class="pill-btn" data-window="step">Latest Step ({html.escape(payload['previous_date'])} &rarr; {html.escape(latest['date'])})</button>
      </div>
    </div>

    <div class="niche-grid">
      {''.join(niche_cards_html)}
    </div>

    <div class="chart-stage" style="margin-bottom: 16px;">
      {niche_svg}
    </div>

    <div class="table-wrap">
      <table class="data-table" id="familyVelocityTable">
        <thead>
          <tr>
            <th>Job Family</th>
            <th class="num" id="famFromCol">{html.escape(first['date'])}</th>
            <th class="num">{html.escape(latest['date'])}</th>
            <th class="num">Delta</th>
            <th class="num">Growth</th>
            <th>Volume Share</th>
          </tr>
        </thead>
        <tbody id="familyVelocityBody"></tbody>
      </table>
    </div>
  </section>

  <!-- Interactive Snapshot Comparison Table -->
  <section class="panel" id="snapshot-compare">
    <div class="panel-header">
      <div>
        <h2>Interactive Snapshot Comparison</h2>
        <p class="panel-sub">Compare coverage, salary disclosure bands, and market concentration between any two archived census snapshots.</p>
      </div>
      <div class="compare-controls">
        <label class="select-group">
          Baseline
          <select id="snapFromSelect" aria-label="Baseline snapshot">
            {date_options_html}
          </select>
        </label>
        <label class="select-group">
          Target
          <select id="snapToSelect" aria-label="Target snapshot">
            {date_options_html}
          </select>
        </label>
      </div>
    </div>

    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>Census Metric</th>
            <th class="num" id="cmpFromHead">{html.escape(first['date'])}</th>
            <th class="num" id="cmpToHead">{html.escape(latest['date'])}</th>
            <th class="num">Change</th>
          </tr>
        </thead>
        <tbody id="snapshotCompareBody"></tbody>
      </table>
    </div>
  </section>

  <!-- Latest-Step Stack Velocity & Newly Entering Top Employers -->
  <section class="two-col">
    <div class="panel">
      <div class="panel-header">
        <div>
          <h2>Fastest-Rising Cloud &amp; AI Stacks</h2>
          <p class="panel-sub">Latest snapshot step ({html.escape(payload['previous_date'])} &rarr; {html.escape(latest['date'])}) from <code>trend_deltas.json</code>.</p>
        </div>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Stack / Tooling</th>
              <th class="num">{html.escape(payload['previous_date'])}</th>
              <th class="num">{html.escape(latest['date'])}</th>
              <th class="num">Delta</th>
            </tr>
          </thead>
          <tbody>
            {rising_stacks_html}
          </tbody>
        </table>
      </div>
    </div>

    <div class="panel">
      <div class="panel-header">
        <div>
          <h2>Newly Entering Top Employers</h2>
          <p class="panel-sub">Organizations entering the top-20 active AI hiring board on {html.escape(latest['date'])}.</p>
        </div>
      </div>
      <p class="panel-sub">
        Top-10 employer concentration remains low at <strong>{latest['top10_company_posting_share_pct']}%</strong> of all postings, while single-role long-tail employers represent <strong>{latest['long_tail_company_share_pct']}%</strong> of unique hiring companies.
      </p>
      <div class="chip-wrap">
        {new_companies_html}
      </div>
    </div>
  </section>

  <!-- Explicit Boundary Statement -->
  <section class="boundary-box" id="what-this-does-not-show">
    <h2>What This Does Not Show</h2>
    <ul class="boundary-list">
      <li><strong>Corpus expansion &amp; JD enrichment vs. organic hiring velocity:</strong> Snapshot-over-snapshot increases reflect both live job market activity and pipeline coverage upgrades (such as adding niche LinkedIn sweeps on 2026-12-31 and enriching full-JD text from 470 to 1,355 postings by 2027-01-02). Do not read raw corpus expansion as pure net hiring growth.</li>
      <li><strong>USD-only salary disclosure subset:</strong> Disclosed salary counts plotted here track explicit USD base salary bands (<code>usd_postings_with_salary</code> = {latest['usd_postings_with_salary']:,} in the latest snapshot) and exclude non-USD ranges, equity/RSU grants, sign-on bonuses, and variable cash.</li>
      <li><strong>Short observation window:</strong> Five dated snapshots spanning {html.escape(first['date'])} to {html.escape(latest['date'])} cannot establish seasonal hiring cycles, multi-quarter macroeconomic trends, or forward hiring forecasts.</li>
      <li><strong>Postings are not hires:</strong> Active job requisitions do not measure filled headcount, interview conversion rates, or reposted evergreen listings.</li>
    </ul>
  </section>

  <footer class="page-footer">
    <span>Signal Desk &middot; Longitudinal Market Trends &middot; Latest snapshot: {html.escape(latest['date'])}</span>
    <div class="footer-links">
      <a class="footer-pill" href="index.html">3-Way Atlas</a>
      <a class="footer-pill" href="digest.html">Market Pulse</a>
      <a class="footer-pill" href="interviews.html">Interviews</a>
      <a class="footer-pill" href="comp-benchmark.html">Comp Benchmark</a>
      <a class="footer-pill" href="skills.html">Skills Matrix</a>
      <a class="footer-pill" href="matcher.html">Profile Matcher</a>
    </div>
  </footer>
</main>

<script id="trends-data" type="application/json">{embedded_json}</script>
<script>
(function () {{
  "use strict";
  const rawEl = document.getElementById("trends-data");
  if (!rawEl) return;
  const DATA = JSON.parse(rawEl.textContent || "{{}}");
  const SNAPS = DATA.snapshots || [];
  const METRICS = DATA.metrics || [];
  const FAMILIES = DATA.families || [];
  if (!SNAPS.length) return;

  const fmtInt = (n) => Number(n || 0).toLocaleString("en-US");
  const fmtUsd = (n) => "$" + Number(n || 0).toLocaleString("en-US");
  const esc = (s) => String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");

  let activeMetricKey = "deduplicated_ai_postings";
  let velocityWindow = "span";

  function buildHeroSvg(metricKey) {{
    const metric = METRICS.find((m) => m.key === metricKey) || METRICS[0];
    const values = SNAPS.map((s) => Number(s[metric.key] || 0));
    const dates = SNAPS.map((s) => s.date);
    const w = 760, h = 270;
    const padL = 58, padR = 30, padT = 28, padB = 40;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;
    const vmax = Math.max.apply(null, values.concat([1]));
    const yMax = Math.max(Math.round(vmax * 1.15), 10);

    let grid = "";
    for (let step = 0; step <= 4; step += 1) {{
      const frac = step / 4;
      const yVal = Math.round(yMax * frac);
      const yPos = (padT + plotH - frac * plotH).toFixed(1);
      grid +=
        '<line x1="' + padL + '" y1="' + yPos + '" x2="' + (w - padR) + '" y2="' + yPos + '" stroke="#d8cebe" stroke-width="1" stroke-dasharray="3,3" />' +
        '<text x="' + (padL - 8) + '" y="' + (Number(yPos) + 4) + '" text-anchor="end" fill="#786d63" font-size="11" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">' + fmtInt(yVal) + "</text>";
    }}

    const pts = values.map((val, idx) => {{
      const x = padL + (idx / Math.max(values.length - 1, 1)) * plotW;
      const y = padT + plotH - (val / yMax) * plotH;
      return [Number(x.toFixed(1)), Number(y.toFixed(1))];
    }});

    const linePts = pts.map((p) => p[0] + "," + p[1]).join(" ");
    const areaPts = pts[0][0] + "," + (padT + plotH) + " " + linePts + " " + pts[pts.length - 1][0] + "," + (padT + plotH);
    const stroke = metric.accent || "#9a4a22";

    let markers = "";
    pts.forEach((p, idx) => {{
      markers +=
        '<circle cx="' + p[0] + '" cy="' + p[1] + '" r="5" fill="#faf6ee" stroke="' + stroke + '" stroke-width="2.5" />' +
        '<text x="' + p[0] + '" y="' + (p[1] - 11) + '" text-anchor="middle" fill="#1f1b18" font-size="12" font-weight="700" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">' + fmtInt(values[idx]) + "</text>" +
        '<text x="' + p[0] + '" y="' + (h - 14) + '" text-anchor="middle" fill="#574e46" font-size="11" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">' + esc(dates[idx]) + "</text>";
    }});

    return (
      '<svg viewBox="0 0 ' + w + " " + h + '" class="chart-svg" role="img" aria-label="' + esc(metric.label) + ' longitudinal trend chart">' +
      grid +
      '<line x1="' + padL + '" y1="' + (padT + plotH) + '" x2="' + (w - padR) + '" y2="' + (padT + plotH) + '" stroke="#b9ab96" stroke-width="1.2" />' +
      '<polygon points="' + areaPts + '" fill="' + stroke + '" fill-opacity="0.12" />' +
      '<polyline points="' + linePts + '" fill="none" stroke="' + stroke + '" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" />' +
      markers +
      "</svg>"
    );
  }}

  function renderHero(metricKey) {{
    activeMetricKey = metricKey;
    const metric = METRICS.find((m) => m.key === metricKey) || METRICS[0];
    const firstVal = Number(SNAPS[0][metric.key] || 0);
    const latestVal = Number(SNAPS[SNAPS.length - 1][metric.key] || 0);
    const delta = latestVal - firstVal;
    const pct = firstVal > 0 ? ((delta / firstVal) * 100).toFixed(1) : "n/a";

    const titleEl = document.getElementById("heroChartTitle");
    const descEl = document.getElementById("heroChartDesc");
    const stageEl = document.getElementById("heroChartStage");
    const statEl = document.getElementById("heroChartStat");

    if (titleEl) titleEl.textContent = metric.label + " (" + SNAPS[0].date + " -> " + SNAPS[SNAPS.length - 1].date + ")";
    if (descEl) descEl.textContent = metric.description;
    if (stageEl) stageEl.innerHTML = buildHeroSvg(metric.key);
    if (statEl) {{
      const sign = delta >= 0 ? "+" : "";
      statEl.textContent =
        "Latest: " + fmtInt(latestVal) + " " + metric.unit +
        " · Span change: " + sign + fmtInt(delta) + " (" + sign + pct + "%)";
    }}

    document.querySelectorAll("#metricSelector .pill-btn").forEach((btn) => {{
      btn.classList.toggle("active", btn.getAttribute("data-metric") === metric.key);
    }});
    document.querySelectorAll(".kpi-card[data-metric]").forEach((card) => {{
      card.classList.toggle("is-active", card.getAttribute("data-metric") === metric.key);
    }});
  }}

  function renderFamilyTable(mode) {{
    velocityWindow = mode;
    const body = document.getElementById("familyVelocityBody");
    const fromCol = document.getElementById("famFromCol");
    if (!body) return;
    if (fromCol) {{
      fromCol.textContent = mode === "span" ? DATA.first_date : DATA.previous_date;
    }}

    const maxLatest = Math.max.apply(null, FAMILIES.map((f) => f.latest).concat([1]));
    const sorted = FAMILIES.slice().sort((a, b) => {{
      const da = mode === "span" ? a.delta_span : a.delta_step;
      const db = mode === "span" ? b.delta_span : b.delta_step;
      if (db !== da) return db - da;
      return b.latest - a.latest;
    }});

    body.innerHTML = sorted.map((f) => {{
      const baseVal = mode === "span" ? f.first : f.previous;
      const delta = mode === "span" ? f.delta_span : f.delta_step;
      const pct = mode === "span" ? f.pct_span : f.pct_step;
      const sign = delta >= 0 ? "+" : "";
      const pctStr = pct === null ? "n/a" : (pct >= 0 ? "+" : "") + pct.toFixed(1) + "%";
      const barPct = Math.max(2, Math.round((f.latest / maxLatest) * 100));
      const badge = f.is_niche ? '<span class="niche-tag">Niche Focus</span>' : "";
      const pillCls = delta === 0 ? "delta-pill flat" : "delta-pill";
      const barCls = f.is_niche ? "bar-fill" : "bar-fill ink";
      return (
        '<tr class="' + (f.is_niche ? "is-niche" : "") + '">' +
        '<td class="col-name">' + esc(f.label) + badge + "</td>" +
        '<td class="num">' + fmtInt(baseVal) + "</td>" +
        '<td class="num"><strong>' + fmtInt(f.latest) + "</strong></td>" +
        '<td class="num">' + sign + fmtInt(delta) + "</td>" +
        '<td class="num"><span class="' + pillCls + '">' + pctStr + "</span></td>" +
        '<td><span class="bar-track"><span class="' + barCls + '" style="width:' + barPct + '%"></span></span></td>' +
        "</tr>"
      );
    }}).join("");

    document.querySelectorAll("#velocityModeBar .pill-btn").forEach((btn) => {{
      btn.classList.toggle("active", btn.getAttribute("data-window") === mode);
    }});
  }}

  function renderComparison() {{
    const fromSel = document.getElementById("snapFromSelect");
    const toSel = document.getElementById("snapToSelect");
    const body = document.getElementById("snapshotCompareBody");
    const fromHead = document.getElementById("cmpFromHead");
    const toHead = document.getElementById("cmpToHead");
    if (!fromSel || !toSel || !body) return;

    const a = SNAPS[Number(fromSel.value)] || SNAPS[0];
    const b = SNAPS[Number(toSel.value)] || SNAPS[SNAPS.length - 1];
    if (fromHead) fromHead.textContent = a.date;
    if (toHead) toHead.textContent = b.date;

    const rows = [
      ["Deduplicated AI Postings", a.deduplicated_ai_postings, b.deduplicated_ai_postings, "int"],
      ["Unique Employers Hiring AI", a.unique_companies_hiring_ai, b.unique_companies_hiring_ai, "int"],
      ["Postings with Full JD", a.postings_with_full_jd, b.postings_with_full_jd, "int"],
      ["Full-JD Coverage Share", a.full_jd_pct, b.full_jd_pct, "pct"],
      ["Disclosed USD Salary Bands", a.usd_postings_with_salary, b.usd_postings_with_salary, "int"],
      ["Median USD Base Midpoint", a.median_midpoint_usd, b.median_midpoint_usd, "usd"],
      ["P25 USD Base Midpoint", a.p25_midpoint_usd, b.p25_midpoint_usd, "usd"],
      ["P75 USD Base Midpoint", a.p75_midpoint_usd, b.p75_midpoint_usd, "usd"],
      ["Long-Tail Single-Role Company Share", a.long_tail_company_share_pct, b.long_tail_company_share_pct, "pct"],
      ["Top-10 Company Posting Share", a.top10_company_posting_share_pct, b.top10_company_posting_share_pct, "pct"]
    ];

    body.innerHTML = rows.map((r) => {{
      const label = r[0], va = Number(r[1]), vb = Number(r[2]), kind = r[3];
      const diff = vb - va;
      let fmtA = fmtInt(va), fmtB = fmtInt(vb), diffTxt = "";
      if (kind === "usd") {{
        fmtA = fmtUsd(va);
        fmtB = fmtUsd(vb);
        diffTxt = (diff >= 0 ? "+" : "-") + fmtUsd(Math.abs(diff));
      }} else if (kind === "pct") {{
        fmtA = va.toFixed(1) + "%";
        fmtB = vb.toFixed(1) + "%";
        diffTxt = (diff >= 0 ? "+" : "") + diff.toFixed(1) + " pp";
      }} else {{
        const pct = va > 0 ? " (" + (diff >= 0 ? "+" : "") + ((diff / va) * 100).toFixed(1) + "%)" : "";
        diffTxt = (diff >= 0 ? "+" : "") + fmtInt(diff) + pct;
      }}
      const pillCls = diff === 0 ? "delta-pill flat" : "delta-pill";
      return (
        "<tr>" +
        '<td class="col-name">' + esc(label) + "</td>" +
        '<td class="num">' + fmtA + "</td>" +
        '<td class="num"><strong>' + fmtB + "</strong></td>" +
        '<td class="num"><span class="' + pillCls + '">' + diffTxt + "</span></td>" +
        "</tr>"
      );
    }}).join("");
  }}

  // Wire listeners
  document.querySelectorAll("#metricSelector .pill-btn, .kpi-card[data-metric]").forEach((el) => {{
    el.addEventListener("click", () => {{
      const key = el.getAttribute("data-metric");
      if (key) renderHero(key);
    }});
  }});

  document.querySelectorAll("#velocityModeBar .pill-btn").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      const win = btn.getAttribute("data-window");
      if (win) renderFamilyTable(win);
    }});
  }});

  const fromSel = document.getElementById("snapFromSelect");
  const toSel = document.getElementById("snapToSelect");
  if (fromSel && toSel) {{
    fromSel.value = "0";
    toSel.value = String(SNAPS.length - 1);
    fromSel.addEventListener("change", renderComparison);
    toSel.addEventListener("change", renderComparison);
  }}

  renderHero(activeMetricKey);
  renderFamilyTable(velocityWindow);
  renderComparison();
}})();
</script>
</body>
</html>
"""


def build_trends_page(
    history_dir: Path = DEFAULT_HISTORY_DIR,
    deltas_path: Path = DEFAULT_DELTAS,
    out_path: Path = DEFAULT_OUT,
) -> Path:
    payload = load_trends_payload(history_dir=history_dir, deltas_path=deltas_path)
    html_text = render_trends_html(payload)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(html_text)
    print(
        f"[OK] Built {out_path} ({payload['snapshot_count']} snapshots, "
        f"{payload['first_date']} -> {payload['latest_date']}, "
        f"{out_path.stat().st_size:,} bytes)"
    )
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Signal Desk Longitudinal Market Trends HTML page.")
    parser.add_argument("--history-dir", type=Path, default=DEFAULT_HISTORY_DIR)
    parser.add_argument("--deltas", type=Path, default=DEFAULT_DELTAS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    build_trends_page(history_dir=args.history_dir, deltas_path=args.deltas, out_path=args.out)


if __name__ == "__main__":
    main()
