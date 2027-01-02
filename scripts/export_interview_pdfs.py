#!/usr/bin/env python3
"""Deterministic Playwright Chromium US-Letter PDF exporter for Signal Desk 5-Round Interview Packs.

Reads reports/interview-packs/{JF02,JF04,JF05,JF06,JF08,JF09}_senior_interview_pack.md,
wraps each in a zero-CDN Signal Desk Ink-and-Paper print HTML template with an explicit
"What This Does Not Show" boundary footer, renders via headless Chromium
page.pdf(format="Letter", print_background=True) to:
  docs/interview-pdfs/<TRACK>_interview_pack_2027.pdf

Verifies %PDF- magic bytes and > 10 KB file size for every PDF, and writes an LF-only
manifest to docs/interview-pdfs/interview_pdf_manifest.json with filename, bytes, and sha256.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PACKS_DIR = REPO_ROOT / "reports" / "interview-packs"
DEFAULT_OUT_DIR = REPO_ROOT / "docs" / "interview-pdfs"
MANIFEST_FILENAME = "interview_pdf_manifest.json"
CONTRACT_VERSION = "all_market_ai_jobs.interview_pdf_manifest.v1"
MIN_PDF_BYTES = 10 * 1024

HIGH_DEMAND_TRACKS: tuple[str, ...] = (
    "JF02",
    "JF04",
    "JF05",
    "JF06",
    "JF08",
    "JF09",
)

INLINE_ALLOWED_SCHEMES = frozenset({"data", "blob", "about"})

ROUND_HEADING_RE = re.compile(
    r"^##\s+Round\s+(\d+):\s+(.+?)\s+[—-]\s+(.+?)\s+\((\d+)\s+min\)\s*$"
)
META_BULLET_RE = re.compile(r"^-\s+\*\*(.+?):\*\*\s*(.+?)\s*$")
INLINE_CODE_RE = re.compile(r"`([^`]+)`")


def _format_inline(text: str) -> str:
    """Escape HTML and render inline backtick code spans safely."""
    parts: list[str] = []
    last_end = 0
    for match in INLINE_CODE_RE.finditer(text):
        parts.append(html.escape(text[last_end : match.start()]))
        parts.append(f"<code>{html.escape(match.group(1))}</code>")
        last_end = match.end()
    parts.append(html.escape(text[last_end:]))
    return "".join(parts)


def parse_interview_pack_markdown(md_text: str, track_id: str) -> dict[str, Any]:
    """Parse a deterministic Signal Desk interview pack markdown document into structured data."""
    title = f"Live JD-Backed Interview Pack — {track_id}"
    metadata: list[tuple[str, str]] = []
    rounds: list[dict[str, Any]] = []

    current_round: dict[str, Any] | None = None
    in_signals = False

    for raw_line in md_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.startswith("# "):
            title = line[2:].strip()
            continue

        round_match = ROUND_HEADING_RE.match(line)
        if round_match:
            if current_round is not None:
                rounds.append(current_round)
            current_round = {
                "round_number": int(round_match.group(1)),
                "round_type": round_match.group(2).strip(),
                "title": round_match.group(3).strip(),
                "duration_min": int(round_match.group(4)),
                "prompt": "",
                "signals": [],
                "red_flag": "",
            }
            in_signals = False
            continue

        if current_round is None:
            meta_match = META_BULLET_RE.match(line)
            if meta_match:
                metadata.append((meta_match.group(1).strip(), meta_match.group(2).strip()))
            continue

        if line.startswith("**Prompt:**"):
            current_round["prompt"] = line[len("**Prompt:**") :].strip()
            in_signals = False
        elif line.startswith("**Strong-Hire Signals:**"):
            in_signals = True
        elif line.startswith("**Common Red Flag:**"):
            current_round["red_flag"] = line[len("**Common Red Flag:**") :].strip()
            in_signals = False
        elif in_signals and line.startswith("- "):
            current_round["signals"].append(line[2:].strip())

    if current_round is not None:
        rounds.append(current_round)

    if len(rounds) != 5:
        raise ValueError(f"Expected 5 rounds in {track_id} pack, parsed {len(rounds)}")

    # Extract concise track heading after the em-dash if present.
    track_heading = title.split("—", 1)[1].strip() if "—" in title else title

    return {
        "track_id": track_id,
        "title": title,
        "track_heading": track_heading,
        "metadata": metadata,
        "rounds": rounds,
    }


def render_interview_pack_print_html(parsed: dict[str, Any]) -> str:
    """Render a zero-CDN Signal Desk Ink-and-Paper US-Letter print HTML document."""
    track_id = str(parsed["track_id"])
    track_heading = str(parsed["track_heading"])
    metadata: list[tuple[str, str]] = parsed["metadata"]
    rounds: list[dict[str, Any]] = parsed["rounds"]

    meta_cards_html = "\n".join(
        f"""      <div class="meta-cell">
        <div class="meta-label">{html.escape(label)}</div>
        <div class="meta-val">{_format_inline(val)}</div>
      </div>"""
        for label, val in metadata
    )

    rounds_html_parts: list[str] = []
    for rnd in rounds:
        signals_li = "\n".join(
            f"""          <li class="signal-row">
            <span class="check-box" aria-hidden="true"></span>
            <span class="signal-text">{_format_inline(sig)}</span>
          </li>"""
            for sig in rnd["signals"]
        )
        rounds_html_parts.append(
            f"""    <article class="round-card">
      <header class="round-head">
        <div class="round-kicker">
          <span class="round-badge">Round {rnd["round_number"]}</span>
          <span class="round-type">{html.escape(rnd["round_type"])}</span>
        </div>
        <span class="round-time">{rnd["duration_min"]} min</span>
      </header>
      <h2 class="round-title">{html.escape(rnd["title"])}</h2>
      <div class="prompt-box">
        <div class="box-label">Interview Prompt</div>
        <p class="prompt-text">{_format_inline(rnd["prompt"])}</p>
      </div>
      <div class="rubric-box">
        <div class="box-label">Strong-Hire Signal Rubric</div>
        <ul class="signal-list">
{signals_li}
        </ul>
      </div>
      <div class="red-flag-box">
        <span class="red-flag-tag">Common Red Flag:</span>
        <span class="red-flag-text">{_format_inline(rnd["red_flag"])}</span>
      </div>
    </article>"""
        )

    rounds_html = "\n".join(rounds_html_parts)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Signal Desk · {html.escape(track_id)} 5-Round Interview Prep Pack (2027)</title>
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
  --font-serif: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "Times New Roman", serif;
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace;
}}

@page {{
  size: Letter;
  margin: 0.45in 0.5in 0.5in;
}}

*, *::before, *::after {{
  box-sizing: border-box;
}}

html, body {{
  margin: 0;
  padding: 0;
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 9.4pt;
  line-height: 1.44;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}}

code {{
  font-family: var(--font-mono);
  font-size: 8.4pt;
  background: var(--card-alt);
  border: 1px solid var(--rule);
  border-radius: 3px;
  padding: 0.5pt 3pt;
  color: var(--ink);
}}

.sheet {{
  width: 100%;
}}

/* Editorial Masthead */
.masthead {{
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-top: 3pt solid var(--ink);
  border-radius: 5pt;
  padding: 12pt 14pt 11pt;
  margin-bottom: 10pt;
}}

.masthead-top {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8pt;
  margin-bottom: 5pt;
}}

.brand-row {{
  display: flex;
  align-items: center;
  gap: 6pt;
}}

.brand-mark {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18pt;
  height: 18pt;
  border-radius: 3pt;
  background: var(--ink);
  color: var(--card);
  font-family: var(--font-mono);
  font-size: 8pt;
  font-weight: 700;
  letter-spacing: 0.04em;
}}

.eyebrow {{
  font-family: var(--font-mono);
  font-size: 7.5pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.09em;
  color: var(--rust);
}}

.edition-pill {{
  font-family: var(--font-mono);
  font-size: 7.5pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  color: var(--rust-dark);
  padding: 2pt 6pt;
  border-radius: 999px;
}}

h1 {{
  margin: 0 0 8pt;
  font-family: var(--font-serif);
  font-size: 17.5pt;
  line-height: 1.15;
  letter-spacing: -0.015em;
  color: var(--ink);
}}

.meta-grid {{
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6pt;
  padding-top: 8pt;
  border-top: 1px solid var(--rule);
}}

.meta-cell {{
  background: var(--paper);
  border: 1px solid var(--rule);
  border-radius: 4pt;
  padding: 5pt 7pt;
}}

.meta-label {{
  font-family: var(--font-mono);
  font-size: 6.8pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--ink-muted);
  margin-bottom: 2pt;
}}

.meta-val {{
  font-size: 8.3pt;
  color: var(--ink);
  line-height: 1.32;
}}

/* Round Cards */
.rounds-stack {{
  display: flex;
  flex-direction: column;
  gap: 9pt;
}}

.round-card {{
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-left: 3pt solid var(--rust);
  border-radius: 5pt;
  padding: 9pt 11pt 10pt;
  break-inside: avoid;
  page-break-inside: avoid;
}}

.round-head {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8pt;
  margin-bottom: 3pt;
}}

.round-kicker {{
  display: flex;
  align-items: center;
  gap: 6pt;
  font-family: var(--font-mono);
  font-size: 7.5pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}}

.round-badge {{
  background: var(--ink);
  color: var(--card);
  padding: 1.5pt 5.5pt;
  border-radius: 3pt;
}}

.round-type {{
  color: var(--rust);
}}

.round-time {{
  font-family: var(--font-mono);
  font-size: 7.8pt;
  font-weight: 700;
  color: var(--ink-muted);
  background: var(--card-alt);
  border: 1px solid var(--rule);
  border-radius: 3pt;
  padding: 1pt 5.5pt;
  white-space: nowrap;
}}

.round-title {{
  margin: 2pt 0 6pt;
  font-family: var(--font-serif);
  font-size: 12pt;
  line-height: 1.22;
  color: var(--ink);
}}

.box-label {{
  font-family: var(--font-mono);
  font-size: 7pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--rust);
  margin-bottom: 3pt;
}}

.prompt-box {{
  background: var(--paper);
  border: 1px solid var(--rule);
  border-left: 2.5pt solid var(--ink);
  border-radius: 3pt;
  padding: 6pt 8pt;
  margin-bottom: 6pt;
}}

.prompt-text {{
  margin: 0;
  font-size: 8.9pt;
  line-height: 1.44;
  color: var(--ink);
}}

.rubric-box {{
  margin-bottom: 6pt;
}}

.signal-list {{
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 3.5pt;
}}

.signal-row {{
  display: flex;
  align-items: flex-start;
  gap: 6pt;
  font-size: 8.7pt;
  line-height: 1.38;
}}

.check-box {{
  display: inline-block;
  width: 8.5pt;
  height: 8.5pt;
  margin-top: 2pt;
  border: 1.1pt solid var(--rust);
  border-radius: 2pt;
  background: var(--card);
  flex-shrink: 0;
}}

.signal-text {{
  color: var(--ink);
}}

.red-flag-box {{
  background: var(--rust-soft);
  border: 1px solid var(--rust-border);
  border-radius: 3.5pt;
  padding: 5pt 8pt;
  font-size: 8.5pt;
  line-height: 1.38;
}}

.red-flag-tag {{
  font-family: var(--font-mono);
  font-size: 7.5pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--rust-dark);
  margin-right: 4pt;
}}

.red-flag-text {{
  color: var(--ink);
}}

/* Explicit "What This Does Not Show" Footer */
.boundary-panel {{
  margin-top: 11pt;
  background: var(--card);
  border: 1px solid var(--rule-strong);
  border-left: 3pt solid var(--rust);
  border-radius: 5pt;
  padding: 9pt 11pt;
  break-inside: avoid;
  page-break-inside: avoid;
}}

.boundary-title {{
  margin: 0 0 5pt;
  font-family: var(--font-serif);
  font-size: 11pt;
  font-weight: 700;
  color: var(--ink);
}}

.boundary-list {{
  margin: 0;
  padding-left: 13pt;
  color: var(--ink-muted);
  font-size: 8.2pt;
  line-height: 1.38;
  display: flex;
  flex-direction: column;
  gap: 3pt;
}}

.boundary-list strong {{
  color: var(--ink);
}}

.doc-footer {{
  margin-top: 8pt;
  padding-top: 6pt;
  border-top: 1px solid var(--rule-strong);
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-family: var(--font-mono);
  font-size: 7.2pt;
  color: var(--ink-faint);
}}
</style>
</head>
<body>
<div class="sheet">
  <header class="masthead">
    <div class="masthead-top">
      <div class="brand-row">
        <span class="brand-mark">SD</span>
        <span class="eyebrow">Signal Desk · Live JD-Backed 5-Round Interview Prep Pack</span>
      </div>
      <span class="edition-pill">{html.escape(track_id)} · 2027 Edition</span>
    </div>
    <h1>{html.escape(track_heading)}</h1>
    <div class="meta-grid">
{meta_cards_html}
    </div>
  </header>

  <main class="rounds-stack">
{rounds_html}
  </main>

  <section class="boundary-panel" aria-label="What This Does Not Show">
    <h2 class="boundary-title">What This Does Not Show</h2>
    <ul class="boundary-list">
      <li><strong>No leaked proprietary question banks:</strong> Prompts and Strong-Hire rubrics are deterministic engineering drills parameterized by observed public job-description stacks and frequencies—not confidential scripts from any specific employer.</li>
      <li><strong>Open-market posting visibility only:</strong> Corpus counts, top observed stacks, and hiring employers reflect deduplicated public postings captured in the All-Market AI Jobs SQLite snapshot and exclude unlisted, referral-only, or internal requisitions.</li>
      <li><strong>No hiring or compensation guarantee:</strong> Completing all 15 Strong-Hire rubric signals prepares a candidate for recurring evaluation axes, while actual hiring committees weigh team-specific domain depth, level calibration, and headcount constraints.</li>
    </ul>
  </section>

  <footer class="doc-footer">
    <span>Signal Desk · All-Market AI Jobs Census · Print-Ready US-Letter Brief</span>
    <span>Track {html.escape(track_id)} · Zero-CDN Deterministic Export</span>
  </footer>
</div>
</body>
</html>
"""


def _is_external_request(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme in INLINE_ALLOWED_SCHEMES:
        return False
    return True


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verify_pdf(pdf_path: Path, min_bytes: int = MIN_PDF_BYTES) -> int:
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Expected PDF not found: {pdf_path}")
    size = pdf_path.stat().st_size
    if size <= min_bytes:
        raise ValueError(f"PDF too small ({size:,} bytes <= {min_bytes:,} bytes): {pdf_path}")
    with pdf_path.open("rb") as fh:
        header = fh.read(5)
    if header != b"%PDF-":
        raise ValueError(f"Invalid PDF header {header!r} in {pdf_path}")
    return size


def export_interview_pdfs(
    packs_dir: Path = DEFAULT_PACKS_DIR,
    out_dir: Path = DEFAULT_OUT_DIR,
    tracks: tuple[str, ...] = HIGH_DEMAND_TRACKS,
) -> dict[str, Any]:
    """Render high-demand interview packs to US-Letter PDFs and write LF-only manifest."""
    if not packs_dir.is_dir():
        raise FileNotFoundError(f"Interview packs directory not found: {packs_dir}")

    missing = [
        f"{tid}_senior_interview_pack.md"
        for tid in tracks
        if not (packs_dir / f"{tid}_senior_interview_pack.md").is_file()
    ]
    if missing:
        raise FileNotFoundError(f"Missing interview pack markdown files in {packs_dir}: {missing}")

    out_dir.mkdir(parents=True, exist_ok=True)
    files_manifest: list[dict[str, Any]] = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            for track_id in tracks:
                md_name = f"{track_id}_senior_interview_pack.md"
                md_path = packs_dir / md_name
                md_text = md_path.read_text(encoding="utf-8")
                parsed = parse_interview_pack_markdown(md_text, track_id=track_id)
                html_doc = render_interview_pack_print_html(parsed)

                pdf_filename = f"{track_id}_interview_pack_2027.pdf"
                pdf_path = out_dir / pdf_filename

                context = browser.new_context(viewport={"width": 1024, "height": 1320})
                page = context.new_page()

                external_requests: list[str] = []
                page_errors: list[str] = []

                def _on_request(req: Any, externals: list[str] = external_requests) -> None:
                    if _is_external_request(req.url):
                        externals.append(req.url)

                def _on_pageerror(err: Any, errors: list[str] = page_errors) -> None:
                    errors.append(str(err))

                page.on("request", _on_request)
                page.on("pageerror", _on_pageerror)

                page.set_content(html_doc, wait_until="networkidle")

                if external_requests:
                    raise RuntimeError(
                        f"External network requests detected while rendering {track_id}: {external_requests}"
                    )
                if page_errors:
                    raise RuntimeError(f"Page errors detected while rendering {track_id}: {page_errors}")

                page.pdf(
                    path=str(pdf_path),
                    format="Letter",
                    print_background=True,
                )
                context.close()

                byte_size = _verify_pdf(pdf_path)
                sha256 = _sha256_file(pdf_path)
                files_manifest.append(
                    {
                        "track_id": track_id,
                        "source_markdown": f"reports/interview-packs/{md_name}",
                        "filename": pdf_filename,
                        "bytes": byte_size,
                        "sha256": sha256,
                    }
                )
        finally:
            browser.close()

    manifest: dict[str, Any] = {
        "contract": CONTRACT_VERSION,
        "generator": "scripts/export_interview_pdfs.py",
        "engine": "playwright-chromium",
        "page_format": "Letter",
        "count": len(files_manifest),
        "files": files_manifest,
    }

    manifest_path = out_dir / MANIFEST_FILENAME
    payload = json.dumps(manifest, indent=2) + "\n"
    with manifest_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(payload)

    return manifest


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export Signal Desk 5-Round Interview Prep Packs to US-Letter PDFs."
    )
    parser.add_argument(
        "--packs-dir",
        type=Path,
        default=DEFAULT_PACKS_DIR,
        help="Directory containing JF*_senior_interview_pack.md files.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Output directory for generated PDFs and manifest JSON.",
    )
    parser.add_argument(
        "--tracks",
        nargs="+",
        default=list(HIGH_DEMAND_TRACKS),
        help="Track IDs to export (default: JF02 JF04 JF05 JF06 JF08 JF09).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    manifest = export_interview_pdfs(
        packs_dir=args.packs_dir,
        out_dir=args.out_dir,
        tracks=tuple(args.tracks),
    )
    for item in manifest["files"]:
        print(
            f"[OK] {item['track_id']} -> {item['filename']} "
            f"({item['bytes']:,} bytes, sha256={item['sha256'][:16]}...)"
        )
    print(f"Manifest written to: {args.out_dir / MANIFEST_FILENAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
