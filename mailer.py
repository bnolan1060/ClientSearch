"""SMTP send, and the single hardcoded recipient list for every notification
this tool ever sends.

SUMMARY_RECIPIENTS is intentionally a plain module-level constant, not a
config value, not loaded from a file, and never touched by case/contact
data. See test_summary_recipients.py, which guards against a future edit
accidentally widening it.
"""
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

SUMMARY_RECIPIENTS = ["bnolan1060@aol.com", "bnolan@mayerbrown.com"]


def send_email(recipients, subject, body):
    """Send a plaintext email via SMTP. `recipients` is used verbatim as the
    To list — no CC, no BCC, no additions from any other source."""
    host = os.environ["SMTP_HOST"]
    port = int(os.environ["SMTP_PORT"])
    user = os.environ["SMTP_USER"]
    password = os.environ["SMTP_PASSWORD"]

    msg = MIMEMultipart()
    msg["From"] = user
    msg["To"] = ", ".join(recipients)
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    with smtplib.SMTP(host, port, timeout=30) as server:
        server.starttls()
        server.login(user, password)
        server.sendmail(user, recipients, msg.as_string())
