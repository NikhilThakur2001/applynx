from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import FetchLog, Job


@dataclass
class RawJob:
    url: str
    title: str
    company: str
    source: str
    location: str
    is_remote: bool
    jd_text: str


def save_if_new(raw: RawJob, db: Session) -> bool:
    """Returns True if job was new and saved, False if duplicate."""
    if not raw.url:
        return False
    exists = db.query(Job.id).filter_by(url=raw.url).first()
    if exists:
        return False
    job = Job(
        url=raw.url,
        title=raw.title,
        company=raw.company,
        source=raw.source,
        location=raw.location,
        is_remote=raw.is_remote,
        jd_text=raw.jd_text,
        status="new",
        fetched_at=datetime.utcnow(),
    )
    db.add(job)
    db.commit()
    return True


def log_fetch(source: str, found: int, new: int, error: str | None, db: Session) -> None:
    entry = FetchLog(
        source=source,
        run_at=datetime.utcnow(),
        jobs_found=found,
        jobs_new=new,
        jobs_skipped=found - new,
        error=error,
    )
    db.add(entry)
    db.commit()
