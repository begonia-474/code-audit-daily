"""CLI entry point for code-audit-daily."""

import argparse
import logging
import os
import sys
from datetime import date
from pathlib import Path

from code_audit_daily import __version__
from code_audit_daily.analyzer import analyze_code, get_client
from code_audit_daily.reporter import generate_report
from code_audit_daily.scanner import scan_all
from code_audit_daily.storage import (
    get_db,
    has_today_audit,
    init_db,
    get_or_create_repo,
    save_audit,
)

logger = logging.getLogger(__name__)


def setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def run_scan(args: argparse.Namespace) -> int:
    """Execute the scan and analysis workflow."""
    scan_dir = Path(args.dir).expanduser().resolve()
    logger.info("Scanning directory: %s", scan_dir)
    logger.info("Using model: deepseek-v4-flash")

    # Initialize API client
    client = get_client()
    if client is None:
        logger.error(
            "DEEPSEEK_API_KEY not set. Please set it and try again."
        )
        return 1

    # Initialize database
    conn = get_db()
    init_db(conn)

    # Scan repos
    all_results = scan_all(scan_dir)

    if not all_results:
        logger.info("No changed files found in any repository.")
        conn.close()
        return 0

    total_files = sum(len(files) for _, files in all_results)
    analyzed = 0
    skipped = 0
    failed = 0

    for repo_path, files in all_results:
        repo_id = get_or_create_repo(conn, str(repo_path))
        today = date.today().isoformat()

        for file_path, content, diff_text in files:
            # Check cache
            if not args.force and has_today_audit(conn, repo_id, file_path):
                logger.debug("  [skip] %s (already cached for today)", file_path)
                skipped += 1
                continue

            logger.info("  Analyzing: %s/%s", repo_path.name, file_path)

            result = analyze_code(client, file_path, content)

            if result:
                save_audit(conn, repo_id, file_path, today, result)
                score = result.get("score", "?")
                issues = len(result.get("issues", []))
                logger.info("    -> score=%s, issues=%d", score, issues)
                analyzed += 1
            else:
                logger.warning("    -> analysis failed")
                failed += 1

    conn.close()

    logger.info(
        "Done: %d analyzed, %d skipped (cached), %d failed",
        analyzed,
        skipped,
        failed,
    )
    return 0


def run_report(args: argparse.Namespace) -> int:
    """Generate and output the Markdown report."""
    audit_date = args.date or date.today().isoformat()

    conn = get_db()
    init_db(conn)

    report = generate_report(conn, audit_date=audit_date, repo_filter=args.filter)
    conn.close()

    if args.output:
        output_path = Path(args.output).expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report, encoding="utf-8")
        logger.info("Report written to: %s", output_path)
    else:
        print(report)

    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="code-audit-daily",
        description="Daily code audit tool powered by DeepSeek API",
    )
    parser.add_argument(
        "--version", action="version", version=f"code-audit-daily {__version__}"
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")

    sub = parser.add_subparsers(dest="command", help="Sub-commands (default: scan)")

    # Scan command
    scan_parser = sub.add_parser("scan", help="Scan repositories and analyze changes")
    scan_parser.add_argument(
        "--dir",
        default="~/projects",
        help="Directory containing git repositories (default: ~/projects)",
    )
    scan_parser.add_argument(
        "--force",
        action="store_true",
        help="Re-analyze files even if cached for today",
    )

    # Report command
    report_parser = sub.add_parser("report", help="Generate audit report")
    report_parser.add_argument(
        "--date",
        help="Report date in YYYY-MM-DD format (default: today)",
    )
    report_parser.add_argument(
        "--output", "-o",
        help="Output file path (default: stdout)",
    )
    report_parser.add_argument(
        "--filter",
        help="Filter by repository name (case-insensitive substring match)",
    )

    args = parser.parse_args()

    setup_logging(args.verbose)

    if args.command == "report":
        sys.exit(run_report(args))
    else:
        sys.exit(run_scan(args))
