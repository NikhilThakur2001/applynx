from datetime import datetime, timedelta

from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Job


def _send_email(subject: str, html_body: str) -> None:
    message = Mail(
        from_email=settings.alert_from_email,
        to_emails=settings.alert_to_email,
        subject=subject,
        html_content=html_body,
    )
    SendGridAPIClient(settings.sendgrid_api_key).send(message)


def _job_html_block(job: Job, base_url: str = "http://localhost:8000") -> str:
    return f"""
<div style="border:1px solid #ddd;padding:16px;margin:12px 0;border-radius:6px;font-family:sans-serif">
  <h3 style="margin:0 0 4px">{job.title} — {job.company}</h3>
  <p style="color:#555;margin:0 0 8px">{job.location} &nbsp;·&nbsp; Score: <strong>{job.score}/100</strong> &nbsp;·&nbsp; {(job.tier or "").upper()}</p>
  <p style="margin:0 0 8px"><strong>Why matched:</strong> {job.screening_note}</p>
  <p style="margin:0 0 12px"><strong>Cover note:</strong><br><em>{job.cover_note}</em></p>
  <a href="{base_url}/jobs/{job.id}" style="margin-right:12px">View in dashboard</a>
  <a href="{job.url}">Open job posting</a>
</div>"""


def send_strong_alert(job: Job) -> None:
    subject = f"[applynx] Strong Match ({job.score}/100): {job.title} at {job.company}"
    body = f"<h2>Strong job match found</h2>{_job_html_block(job)}"
    _send_email(subject, body)


def send_daily_digest(db: Session) -> None:
    since = datetime.utcnow() - timedelta(hours=24)
    maybe_jobs = (
        db.query(Job)
        .filter(Job.tier == "maybe", Job.screened_at >= since)
        .order_by(Job.score.desc())
        .all()
    )
    if not maybe_jobs:
        return
    blocks = "".join(_job_html_block(j) for j in maybe_jobs)
    subject = f"[applynx] Daily Digest — {len(maybe_jobs)} Maybe match{'es' if len(maybe_jobs) != 1 else ''}"
    body = f"<h2>Maybe matches from the last 24 hours</h2>{blocks}"
    _send_email(subject, body)
