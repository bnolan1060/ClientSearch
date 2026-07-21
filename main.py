#!/usr/bin/env python3
"""Orchestrates the full daily pipeline:

    fetch -> extract -> match -> draft emails -> report -> update state -> summary email

Run once daily via cron/launchd (see README) — this script does not manage
its own scheduling. On any failure, logs locally to logs/ and emails
mailer.SUMMARY_RECIPIENTS with the step and traceback, then exits non-zero.
seen_dockets.json is only updated after a run completes successfully.
"""
import argparse
import logging
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

import draft_email
import fetch_filings
import extract_defendants
import generate_report
import mailer
import match_contacts
import send_summary
import state
from courtlistener_client import CourtListenerClient

load_dotenv()

DEFAULT_LOOKBACK_DAYS = 14  # overlaps with prior runs; seen_dockets.json dedupes the report


class PipelineStepError(Exception):
    def __init__(self, step, original):
        super().__init__(f"{step}: {original}")
        self.step = step
        self.original = original


def _step(name, fn, *args, **kwargs):
    logging.getLogger("main").info(f"Step: {name}")
    try:
        return fn(*args, **kwargs)
    except Exception as exc:
        raise PipelineStepError(name, exc) from exc


def setup_logging(log_dir, run_date):
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_dir / f"{run_date}_run.log"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def run(args, run_date):
    logger = logging.getLogger("main")

    reports_dir = Path(args.out_base) / "reports"
    drafts_dir = Path(args.out_base) / "drafts"
    if args.state_path:
        state_path = Path(args.state_path)
    elif args.mock:
        state_path = Path(args.out_base) / "seen_dockets.json"
    else:
        state_path = state.DEFAULT_STATE_PATH

    seen_docket_ids = _step("load_state", state.load_seen_dockets, state_path)
    since = date.today() - timedelta(days=args.since_days)

    if args.mock:
        from mock_client import MockCourtListenerClient

        client = MockCourtListenerClient()
    else:
        client = CourtListenerClient()

    filings = _step("fetch_filings", fetch_filings.fetch_new_filings, client, since, seen_docket_ids)
    logger.info(f"Found {len(filings)} candidate filings not already seen.")

    def _extract_all():
        cases = []
        for filing in filings:
            case = extract_defendants.extract_case(client, filing)
            if case:
                cases.append(case)
        return cases

    cases = _step("extract_defendants", _extract_all)
    logger.info(f"{len(cases)} cases had at least one company defendant.")

    connections_df = _step("load_connections", match_contacts.load_connections, args.connections_csv)

    def _match():
        return match_contacts.match_cases(cases, connections_df)

    all_matches = _step("match_contacts", _match)
    high_conf = [m for m in all_matches if m["confidence"] == "high"]
    logger.info(f"{len(all_matches)} total matches ({len(high_conf)} high-confidence).")

    draft_paths = _step("draft_email", draft_email.write_drafts, high_conf, drafts_dir)

    report_path = _step(
        "generate_report", generate_report.write_report, all_matches, run_date, draft_paths, reports_dir
    )
    logger.info(f"Report written to {report_path}")

    new_seen = seen_docket_ids | {c["docket_id"] for c in cases}
    _step("update_state", state.save_seen_dockets, new_seen, state_path)

    if args.preview_summary:
        composed = send_summary.compose_daily_summary(all_matches, run_date)
        if composed:
            subject, body = composed
            preview_path = Path(args.out_base) / "summary_email_preview.txt"
            preview_path.write_text(
                f"To: {', '.join(mailer.SUMMARY_RECIPIENTS)}\nSubject: {subject}\n\n{body}\n"
            )
            logger.info(f"Summary email preview (not sent) written to {preview_path}")
        else:
            logger.info("No new matches — summary email would be skipped.")
        sent = False
    else:
        sent = _step("send_summary", send_summary.send_daily_summary, all_matches, run_date)

    logger.info("Summary email sent." if sent else "Summary email not sent.")
    return {"cases": cases, "matches": all_matches, "report_path": report_path, "summary_sent": sent}


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since-days", type=int, default=DEFAULT_LOOKBACK_DAYS)
    parser.add_argument("--connections-csv", default=match_contacts.DEFAULT_CONNECTIONS_PATH)
    parser.add_argument("--out-base", default=".", help="Base dir for reports/, drafts/, logs/")
    parser.add_argument(
        "--state-path",
        default=None,
        help=(
            "Override the seen-dockets state file path. Defaults to "
            "data/seen_dockets.json for a real run (or <out-base>/seen_dockets.json "
            "for --mock). Use this for a live test run against the real API so it "
            "doesn't write into your real state file."
        ),
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Use fixture data instead of the live CourtListener API (offline demo mode).",
    )
    parser.add_argument(
        "--preview-summary",
        action="store_true",
        help="Write the composed summary email to a .txt file instead of sending it.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    run_started_at = datetime.now(timezone.utc).isoformat()
    run_date = date.today().isoformat()
    setup_logging(Path(args.out_base) / "logs", run_date)
    logger = logging.getLogger("main")

    try:
        run(args, run_date)
    except PipelineStepError as exc:
        logger.exception(f"Run failed at step: {exc.step}")
        send_summary.send_failure_email(exc.step, exc.original, run_started_at)
        sys.exit(1)
    except Exception as exc:
        logger.exception("Run failed at step: unknown")
        send_summary.send_failure_email("unknown", exc, run_started_at)
        sys.exit(1)


if __name__ == "__main__":
    main()
