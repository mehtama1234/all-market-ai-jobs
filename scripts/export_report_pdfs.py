#!/usr/bin/env python3
"""Deterministic Playwright Chromium PDF exporter for Signal Desk reports.

Serves docs/ on 127.0.0.1 via an ephemeral-port ThreadingTCPServer and renders:
  - docs/digest.html -> docs/ALL_MARKET_PULSE_DIGEST_2027.pdf
  - docs/cross-census.html -> docs/CROSS_CENSUS_REPORT_2027.pdf

Verifies that every generated PDF exists, starts with %PDF-, and exceeds 10 KB.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import http.server
import socketserver
import sys
import threading
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DOCS_DIR = REPO_ROOT / "docs"
MIN_PDF_BYTES = 10 * 1024

PDF_TARGETS: tuple[tuple[str, str], ...] = (
    ("digest.html", "ALL_MARKET_PULSE_DIGEST_2027.pdf"),
    ("cross-census.html", "CROSS_CENSUS_REPORT_2027.pdf"),
)

INLINE_ALLOWED_SCHEMES = frozenset({"data", "blob", "about"})


class _QuietHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Static file handler that suppresses per-request stderr logging."""

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class _LocalThreadingTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def _is_external_request(url: str, local_port: int) -> bool:
    parsed = urlparse(url)
    if parsed.scheme in INLINE_ALLOWED_SCHEMES:
        return False
    if parsed.scheme in {"http", "https"}:
        if parsed.hostname in {"127.0.0.1", "localhost"} and parsed.port == local_port:
            return False
        return True
    return True


def _start_local_server(docs_dir: Path) -> tuple[_LocalThreadingTCPServer, threading.Thread, int]:
    handler = functools.partial(_QuietHTTPRequestHandler, directory=str(docs_dir))
    server = _LocalThreadingTCPServer(("127.0.0.1", 0), handler)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, port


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


def export_report_pdfs(
    docs_dir: Path = DEFAULT_DOCS_DIR,
    targets: tuple[tuple[str, str], ...] = PDF_TARGETS,
) -> list[dict[str, Any]]:
    """Render configured HTML reports to Letter PDFs via headless Chromium."""
    if not docs_dir.is_dir():
        raise FileNotFoundError(f"Docs directory not found: {docs_dir}")

    missing = [src for src, _ in targets if not (docs_dir / src).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing source HTML pages in {docs_dir}: {missing}")

    server, thread, port = _start_local_server(docs_dir)
    results: list[dict[str, Any]] = []

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                for src_html, out_pdf in targets:
                    context = browser.new_context(viewport={"width": 1280, "height": 900})
                    page = context.new_page()

                    external_requests: list[str] = []
                    page_errors: list[str] = []

                    def _on_request(
                        req: Any,
                        externals: list[str] = external_requests,
                        bound_port: int = port,
                    ) -> None:
                        if _is_external_request(req.url, bound_port):
                            externals.append(req.url)

                    def _on_pageerror(err: Any, errors: list[str] = page_errors) -> None:
                        errors.append(str(err))

                    page.on("request", _on_request)
                    page.on("pageerror", _on_pageerror)

                    url = f"http://127.0.0.1:{port}/{src_html}"
                    response = page.goto(url, wait_until="networkidle", timeout=30000)
                    http_status = response.status if response is not None else 0
                    if http_status != 200:
                        raise RuntimeError(f"Unexpected HTTP {http_status} loading {url}")
                    if external_requests:
                        raise RuntimeError(
                            f"External network requests detected while rendering {src_html}: {external_requests}"
                        )
                    if page_errors:
                        raise RuntimeError(f"Page errors detected while rendering {src_html}: {page_errors}")

                    out_path = docs_dir / out_pdf
                    page.pdf(
                        path=str(out_path),
                        format="Letter",
                        print_background=True,
                    )
                    context.close()

                    byte_size = _verify_pdf(out_path)
                    sha256 = _sha256_file(out_path)
                    results.append(
                        {
                            "source_html": src_html,
                            "output_pdf": out_pdf,
                            "path": str(out_path),
                            "byte_size": byte_size,
                            "sha256": sha256,
                        }
                    )
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    return results


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export Signal Desk HTML reports to Letter PDFs via headless Chromium."
    )
    parser.add_argument(
        "--docs-dir",
        type=Path,
        default=DEFAULT_DOCS_DIR,
        help="Path to the docs/ directory to serve and write PDFs into (default: docs/).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    results = export_report_pdfs(docs_dir=args.docs_dir)
    for item in results:
        print(
            f"[OK] {item['source_html']} -> {item['output_pdf']} "
            f"({item['byte_size']:,} bytes, sha256={item['sha256'][:16]}...)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
