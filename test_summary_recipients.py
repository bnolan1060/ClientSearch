"""Guardrail: the mail-send function must always be called with exactly the
two fixed SUMMARY_RECIPIENTS addresses, for both the daily-summary path and
the failure-email path. Run this before wiring up any real SMTP send, and
whenever send_summary.py or mailer.py change.

    python test_summary_recipients.py
"""
from unittest.mock import patch

import send_summary
from mailer import SUMMARY_RECIPIENTS


def test_summary_recipients_are_the_fixed_pair():
    assert SUMMARY_RECIPIENTS == ["bnolan1060@aol.com", "bnolan@mayerbrown.com"]


def test_daily_summary_uses_exact_recipients():
    matches = [
        {
            "case_name": "Nimbus Optics, Inc. v. Vertex Cascade Robotics LLC",
            "defendant": "Vertex Cascade Robotics LLC",
            "case_type": "Patent",
            "filed_date": "2026-07-15",
            "court": "cand",
            "contact_name": "Alice Wong",
            "confidence": "high",
            "complaint_link": "https://storage.courtlistener.com/recap/example.pdf",
        }
    ]
    with patch("send_summary.send_email") as mock_send:
        sent = send_summary.send_daily_summary(matches, "2026-07-21")

    assert sent is True
    assert mock_send.call_count == 1
    recipients_arg = mock_send.call_args[0][0]
    assert recipients_arg == SUMMARY_RECIPIENTS


def test_no_new_matches_skips_send_entirely():
    with patch("send_summary.send_email") as mock_send:
        sent = send_summary.send_daily_summary([], "2026-07-21")

    assert sent is False
    mock_send.assert_not_called()


def test_failure_email_uses_exact_recipients():
    with patch("send_summary.send_email") as mock_send:
        ok = send_summary.send_failure_email(
            "fetch_filings", RuntimeError("boom"), "2026-07-21T07:00:00+00:00"
        )

    assert ok is True
    assert mock_send.call_count == 1
    recipients_arg = mock_send.call_args[0][0]
    assert recipients_arg == SUMMARY_RECIPIENTS


def test_failure_email_send_failure_is_swallowed_not_raised():
    with patch("send_summary.send_email", side_effect=RuntimeError("smtp auth failed")):
        ok = send_summary.send_failure_email(
            "send_summary", RuntimeError("original failure"), "2026-07-21T07:00:00+00:00"
        )
    assert ok is False  # logged locally, not raised — see send_summary.send_failure_email


if __name__ == "__main__":
    tests = [
        test_summary_recipients_are_the_fixed_pair,
        test_daily_summary_uses_exact_recipients,
        test_no_new_matches_skips_send_entirely,
        test_failure_email_uses_exact_recipients,
        test_failure_email_send_failure_is_swallowed_not_raised,
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print("\nAll recipient guardrail tests passed.")
