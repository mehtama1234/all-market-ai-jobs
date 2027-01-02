#!/usr/bin/env python3
"""Playwright Chromium Browser QA runner for all 9 Signal Desk HTML pages.

Serves docs/ on 127.0.0.1 via an ephemeral-port ThreadingTCPServer, loads each
Signal Desk HTML page in headless Chromium at Desktop (1280x800) and Mobile
(390x844) viewports, verifies zero console errors, zero uncaught page errors,
zero external network requests, HTTP 200 status, and zero horizontal overflow
(scrollWidth <= innerWidth + 1), and writes a deterministic LF-only receipt to
docs/browser_qa_receipt.json.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import socketserver
import sys
import threading
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DOCS_DIR = REPO_ROOT / "docs"
DEFAULT_RECEIPT_PATH = DEFAULT_DOCS_DIR / "browser_qa_receipt.json"

CONTRACT_VERSION = "all_market_ai_jobs.browser_qa_receipt.v1"

SIGNAL_DESK_PAGES: tuple[str, ...] = (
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

VIEWPORTS: dict[str, dict[str, int]] = {
    "desktop": {"width": 1280, "height": 800},
    "mobile": {"width": 390, "height": 844},
}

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


def run_browser_qa(
    docs_dir: Path = DEFAULT_DOCS_DIR,
    receipt_path: Path | None = DEFAULT_RECEIPT_PATH,
    pages: tuple[str, ...] = SIGNAL_DESK_PAGES,
) -> dict[str, Any]:
    """Execute Playwright Chromium QA checks across all configured pages and viewports."""
    if not docs_dir.is_dir():
        raise FileNotFoundError(f"Docs directory not found: {docs_dir}")

    missing = [name for name in pages if not (docs_dir / name).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing expected HTML pages in {docs_dir}: {missing}")

    server, thread, port = _start_local_server(docs_dir)
    page_results: list[dict[str, Any]] = []

    total_viewports = 0
    total_passed = 0
    total_overflows = 0
    total_console_errors = 0
    total_page_errors = 0
    total_external_requests = 0

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                for page_name in pages:
                    viewport_results: dict[str, dict[str, Any]] = {}
                    page_passed = True

                    for vp_name, vp_size in VIEWPORTS.items():
                        total_viewports += 1
                        context = browser.new_context(
                            viewport={"width": vp_size["width"], "height": vp_size["height"]}
                        )
                        page = context.new_page()

                        console_errors: list[str] = []
                        page_errors: list[str] = []
                        external_requests: list[str] = []

                        def _on_console(msg: Any, errors: list[str] = console_errors) -> None:
                            if msg.type == "error":
                                errors.append(msg.text)

                        def _on_pageerror(err: Any, errors: list[str] = page_errors) -> None:
                            errors.append(str(err))

                        def _on_request(
                            req: Any,
                            externals: list[str] = external_requests,
                            bound_port: int = port,
                        ) -> None:
                            if _is_external_request(req.url, bound_port):
                                externals.append(req.url)

                        page.on("console", _on_console)
                        page.on("pageerror", _on_pageerror)
                        page.on("request", _on_request)

                        url = f"http://127.0.0.1:{port}/{page_name}"
                        response = page.goto(url, wait_until="networkidle", timeout=30000)
                        http_status = response.status if response is not None else 0

                        dims = page.evaluate(
                            "() => ({scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth})"
                        )
                        scroll_width = int(dims["scrollWidth"])
                        inner_width = int(dims["innerWidth"])
                        has_overflow = scroll_width > inner_width + 1

                        context.close()

                        vp_passed = (
                            http_status == 200
                            and not console_errors
                            and not page_errors
                            and not external_requests
                            and not has_overflow
                        )

                        if vp_passed:
                            total_passed += 1
                        else:
                            page_passed = False

                        if has_overflow:
                            total_overflows += 1
                        total_console_errors += len(console_errors)
                        total_page_errors += len(page_errors)
                        total_external_requests += len(external_requests)

                        viewport_results[vp_name] = {
                            "width": vp_size["width"],
                            "height": vp_size["height"],
                            "http_status": http_status,
                            "scroll_width": scroll_width,
                            "inner_width": inner_width,
                            "horizontal_overflow": has_overflow,
                            "console_errors": console_errors,
                            "page_errors": page_errors,
                            "external_requests": external_requests,
                            "passed": vp_passed,
                        }

                    page_results.append(
                        {
                            "page": page_name,
                            "passed": page_passed,
                            "viewports": viewport_results,
                        }
                    )
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    total_failed = total_viewports - total_passed
    receipt: dict[str, Any] = {
        "contract": CONTRACT_VERSION,
        "runner": "scripts/verify_pages_browser.py",
        "engine": "playwright-chromium",
        "viewports": VIEWPORTS,
        "summary": {
            "pages": len(pages),
            "viewports": total_viewports,
            "passed": total_passed,
            "failed": total_failed,
            "overflows": total_overflows,
            "console_errors": total_console_errors,
            "page_errors": total_page_errors,
            "external_requests": total_external_requests,
            "status": "PASS" if total_failed == 0 else "FAIL",
        },
        "results": page_results,
    }

    if receipt_path is not None:
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(receipt, indent=2) + "\n"
        with receipt_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(payload)

    return receipt


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run headless Chromium QA across all 9 Signal Desk HTML pages."
    )
    parser.add_argument(
        "--docs-dir",
        type=Path,
        default=DEFAULT_DOCS_DIR,
        help="Path to the docs/ directory to serve (default: docs/).",
    )
    parser.add_argument(
        "--receipt",
        type=Path,
        default=DEFAULT_RECEIPT_PATH,
        help="Output path for the deterministic LF-only JSON receipt.",
    )
    parser.add_argument(
        "--no-write-receipt",
        action="store_true",
        help="Run checks without writing the receipt file.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    receipt_path = None if args.no_write_receipt else args.receipt
    receipt = run_browser_qa(docs_dir=args.docs_dir, receipt_path=receipt_path)
    summary = receipt["summary"]

    for entry in receipt["results"]:
        page_name = entry["page"]
        for vp_name, vp_data in entry["viewports"].items():
            status = "PASS" if vp_data["passed"] else "FAIL"
            print(
                f"[{status}] {page_name} ({vp_name} {vp_data['width']}x{vp_data['height']}): "
                f"HTTP {vp_data['http_status']}, "
                f"width {vp_data['scroll_width']}/{vp_data['inner_width']}, "
                f"console_errors={len(vp_data['console_errors'])}, "
                f"page_errors={len(vp_data['page_errors'])}, "
                f"external_requests={len(vp_data['external_requests'])}"
            )

    print(
        f"\nSummary: {summary['passed']}/{summary['viewports']} PASS across {summary['pages']} pages "
        f"(overflows={summary['overflows']}, console_errors={summary['console_errors']}, "
        f"page_errors={summary['page_errors']}, external_requests={summary['external_requests']})"
    )
    if receipt_path is not None:
        print(f"Receipt written to: {receipt_path}")

    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
