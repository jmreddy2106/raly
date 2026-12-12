"""Author notification email service (SMTP, AWS SES, or local log fallback)."""

from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage
from typing import Any

logger = logging.getLogger("raly.notifications")

DECISION_DISPLAY = {
    "accept": "Accepted",
    "minor_revision": "Minor Revision Required",
    "major_revision": "Major Revision Required",
    "reject": "Rejected",
}


def build_decision_email_body(
    *,
    paper_id: str,
    paper_title: str | None,
    review_id: str,
    decision: str,
    overall_score: float | None,
    grade: str | None,
    editor_notes: str | None,
    report_url: str | None = None,
) -> tuple[str, str]:
    """Build email subject and plain-text body for an editorial decision."""
    label = DECISION_DISPLAY.get(decision, decision)
    title_str = paper_title or paper_id
    subject = f"[Raly] Editorial Decision for '{title_str}': {label}"
    score_str = f"{overall_score:.1f}/100 ({grade})" if overall_score is not None else "N/A"
    lines = [
        "Dear Author(s),",
        "",
        f"An editorial decision has been recorded for your manuscript ({title_str}).",
        "",
        f"Decision: {label}",
        f"Review ID: {review_id}",
        f"Quality Score: {score_str}",
    ]
    if editor_notes:
        lines.extend(["", "Editor Notes:", editor_notes])
    if report_url:
        lines.extend(["", f"Download Full Review Report (PDF): {report_url}"])
    lines.extend(["", "Best regards,", "Raly Editorial & Review Platform"])
    return subject, "\n".join(lines)


def send_editor_decision_email(
    *,
    to_email: str,
    paper_id: str,
    paper_title: str | None,
    review_id: str,
    decision: str,
    overall_score: float | None,
    grade: str | None,
    editor_notes: str | None = None,
    report_url: str | None = None,
) -> dict[str, Any]:
    """
    Send an editorial decision email via configured provider:
    - EMAIL_PROVIDER=smtp (uses SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM)
    - EMAIL_PROVIDER=ses (uses boto3 SES client + SES_FROM_EMAIL)
    - EMAIL_PROVIDER=log (default local/Docker mode: logs payload without external SMTP)
    """
    provider = os.getenv("EMAIL_PROVIDER", "log").strip().lower()
    from_email = os.getenv("SMTP_FROM", os.getenv("SES_FROM_EMAIL", "editorial@raly.local"))
    subject, body = build_decision_email_body(
        paper_id=paper_id,
        paper_title=paper_title,
        review_id=review_id,
        decision=decision,
        overall_score=overall_score,
        grade=grade,
        editor_notes=editor_notes,
        report_url=report_url,
    )

    if provider == "smtp":
        host = os.getenv("SMTP_HOST", "localhost")
        port = int(os.getenv("SMTP_PORT", "587"))
        user = os.getenv("SMTP_USER")
        password = os.getenv("SMTP_PASSWORD")

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = from_email
        msg["To"] = to_email
        msg.set_content(body)

        with smtplib.SMTP(host, port, timeout=15) as server:
            server.starttls()
            if user and password:
                server.login(user, password)
            server.send_message(msg)
        return {"status": "sent", "provider": "smtp", "to": to_email, "subject": subject}

    if provider == "ses":
        import boto3

        ses = boto3.client("ses", region_name=os.getenv("AWS_REGION", "us-east-1"))
        ses.send_email(
            Source=from_email,
            Destination={"ToAddresses": [to_email]},
            Message={
                "Subject": {"Data": subject},
                "Body": {"Text": {"Data": body}},
            },
        )
        return {"status": "sent", "provider": "ses", "to": to_email, "subject": subject}

    logger.info("Editorial decision email (logged): to=%s subject=%s\n%s", to_email, subject, body)
    return {"status": "logged", "provider": "log", "to": to_email, "subject": subject}
