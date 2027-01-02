"""Regression invariant tests for interactive HTML pages, interview packs, and exports."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
EXPORTS_DIR = DOCS_DIR / "exports"
INTERVIEW_PACKS_DIR = REPO_ROOT / "reports" / "interview-packs"

NEW_PAGES = (
    "interviews.html",
    "comp-benchmark.html",
    "skills.html",
    "matcher.html",
    "trends.html",
    "open-data.html",
    "cross-census.html",
    "negotiation.html",
    "employers.html",
)

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)

SIGNAL_DESK_TOKENS = (
    "#f3ede2",
    "#9a4a22",
)

INTERVIEW_PACK_FILES = tuple(
    f"JF{i:02d}_senior_interview_pack.md" for i in range(1, 13)
)

EXTERNAL_CDN_RE = re.compile(
    r"https?://(?:"
    r"cdn\.|cdnjs\.|unpkg\.com|jsdelivr\.net|cdn\.jsdelivr\.net|"
    r"fonts\.googleapis\.com|fonts\.gstatic\.com|ajax\.googleapis\.com|"
    r"stackpath\.|maxcdn\.|code\.jquery\.com"
    r")",
    re.IGNORECASE,
)

EXTERNAL_SCRIPT_RE = re.compile(
    r"<script\b[^>]*\bsrc=[\"']https?://[^\"']+[\"']",
    re.IGNORECASE,
)

EXTERNAL_STYLESHEET_RE = re.compile(
    r"<link\b[^>]*\bhref=[\"']https?://[^\"']+[\"']",
    re.IGNORECASE,
)


def _find_banned_cliches(text: str) -> list[str]:
    lowered = text.lower()
    return [phrase for phrase in BANNED_CLICHES if phrase in lowered]


@pytest.mark.parametrize("page_name", NEW_PAGES)
def test_new_html_page_invariants(page_name: str) -> None:
    page_path = DOCS_DIR / page_name
    assert page_path.is_file(), f"Missing page: {page_path}"

    raw = page_path.read_bytes()
    assert len(raw) > 0, f"Empty page: {page_path}"
    assert b"\r" not in raw, f"Page must use LF-only line endings: {page_path}"

    text = raw.decode("utf-8")
    lowered = text.lower()

    assert not EXTERNAL_CDN_RE.search(text), f"External CDN reference found in {page_name}"
    assert not EXTERNAL_SCRIPT_RE.search(text), f"External <script src> found in {page_name}"
    assert not EXTERNAL_STYLESHEET_RE.search(text), f"External <link href> found in {page_name}"

    banned_hits = _find_banned_cliches(text)
    assert not banned_hits, f"Banned cliches {banned_hits} found in {page_name}"

    for token in SIGNAL_DESK_TOKENS:
        assert token in lowered, f"Missing Signal Desk palette token {token} in {page_name}"

    assert "what this does not show" in lowered, (
        f"Missing explicit 'What This Does Not Show' section in {page_name}"
    )


def test_index_links_to_new_pages() -> None:
    index_path = DOCS_DIR / "index.html"
    assert index_path.is_file(), "Missing docs/index.html"
    index_html = index_path.read_text(encoding="utf-8")

    for page_name in NEW_PAGES:
        assert re.search(rf'href=["\'](?:\./)?{re.escape(page_name)}["\']', index_html), (
            f"docs/index.html must link to {page_name}"
        )


def test_all_12_interview_packs_exist_and_non_empty() -> None:
    assert INTERVIEW_PACKS_DIR.is_dir(), f"Missing directory: {INTERVIEW_PACKS_DIR}"

    for filename in INTERVIEW_PACK_FILES:
        pack_path = INTERVIEW_PACKS_DIR / filename
        assert pack_path.is_file(), f"Missing interview pack: {pack_path}"
        text = pack_path.read_text(encoding="utf-8")
        assert text.strip(), f"Empty interview pack: {pack_path}"


def test_docs_exports_have_lf_only_endings() -> None:
    assert EXPORTS_DIR.is_dir(), f"Missing directory: {EXPORTS_DIR}"
    export_files = sorted(p for p in EXPORTS_DIR.iterdir() if p.is_file())
    assert export_files, f"No export files found in {EXPORTS_DIR}"

    for export_path in export_files:
        raw = export_path.read_bytes()
        assert b"\r" not in raw, f"Export file must use LF-only line endings: {export_path.name}"


def test_cross_census_report_and_fallback_snapshot(tmp_path: Path) -> None:
    report_path = REPO_ROOT / "reports" / "CROSS_CENSUS_REPORT.md"
    snapshot_path = REPO_ROOT / "data" / "f1000_reference_snapshot.json"
    assert report_path.is_file(), f"Missing report: {report_path}"
    assert snapshot_path.is_file(), f"Missing F1000 fallback snapshot: {snapshot_path}"

    raw_report = report_path.read_bytes()
    assert b"\r" not in raw_report, "CROSS_CENSUS_REPORT.md must use LF-only line endings"
    report_text = raw_report.decode("utf-8")
    assert "what this does not show" in report_text.lower()
    assert not _find_banned_cliches(report_text)

    # Verify self-contained fallback works when sibling F1000 repo is absent (e.g., GitHub Actions CI)
    import sys

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import build_cross_census as bcc

    out_md = tmp_path / "CROSS_CENSUS_REPORT.md"
    out_html = tmp_path / "cross-census.html"
    data = bcc.build_cross_census(
        f1000_live_path=tmp_path / "nonexistent_f1000.json",
        f1000_snapshot_path=snapshot_path,
        report_out=out_md,
        html_out=out_html,
    )
    assert data["f1000_source_mode"] == "embedded_snapshot_fallback"
    assert data["headline"]["median_gap_usd"] == 26800
    assert out_md.is_file() and out_html.is_file()

