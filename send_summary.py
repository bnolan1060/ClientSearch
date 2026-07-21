"""Compose and send the daily summary email, and the failure email — both go
to mailer.SUMMARY_RECIPIENTS and nowhere else.
"""
import logging
import re
import traceback

from mailer import SUMMARY_RECIPIENTS, send_email

logger = logging.getLogger(__name__)


def _format_match_line(match):
    return (
        f"- {match.get('case_name', '')} | {match.get('defendant', '')} | "
        f"{match.get('case_type', '')} | {match.get('filed_date', '')} | "
        f"{match.get('court', '')} | {match.get('contact_name', '')} | "
        f"{match.get('confidence', '')} | {match.get('complaint_link', '')}"
    )


def compose_daily_summary(new_matches, run_date):
    """Returns (subject, body), or None if there's nothing to report (the
    daily run found zero new matches — per your preference, we skip sending
    on those days rather than emailing a 'nothing today' note)."""
    if not new_matches:
        return None
    subject = f"Litigation/LinkedIn matches — {run_date} ({len(new_matches)} new)"
    lines = [f"New matches found on {run_date}:", ""]
    lines += [_format_match_line(m) for m in new_matches]
    return subject, "\n".join(lines)


def send_daily_summary(new_matches, run_date):
    """Returns True if an email was sent, False if skipped (no new matches)."""
    composed = compose_daily_summary(new_matches, run_date)
    if composed is None:
        logger.info("No new matches today — skipping summary email.")
        return False
    subject, body = composed
    send_email(SUMMARY_RECIPIENTS, subject, body)
    return True


def _scrub(text):
    """Redact anything that looks like a credential before it goes in an
    email body."""
    text = re.sub(r"(Authorization:\s*Token\s+)\S+", r"\1[REDACTED]", text)
    text = re.sub(r"(?i)(password|api[_-]?key|token|secret)(\s*[:=]\s*)\S+", r"\1\2[REDACTED]", text)
    return text


def send_failure_email(step_name, exc, run_started_at):
    """Sends a failure notification to SUMMARY_RECIPIENTS. Never raises: if
    the send itself fails (e.g. bad SMTP creds), that's logged and swallowed
    here rather than propagated, since the tool can't email about its own
    inability to email. Returns True/False for whether it actually sent."""
    tb = _scrub("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
    subject = f"[FAILED] Litigation/LinkedIn matcher run — {run_started_at}"
    body = (
        f"The daily run starting at {run_started_at} failed at step: {step_name}\n\n"
        f"Error: {_scrub(str(exc))}\n\n"
        f"Traceback:\n{tb}\n"
    )
    try:
        send_email(SUMMARY_RECIPIENTS, subject, body)
        return True
    except Exception:
        logger.exception(
            "Could not send the failure-notification email itself (likely an SMTP "
            "problem) — this is the one failure mode that's silent by design. "
            "Check logs/ and cron output directly."
        )
        return False
