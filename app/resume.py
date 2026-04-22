import hashlib
from datetime import datetime
from pathlib import Path

import fitz  # PyMuPDF
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Resume


def extract_text(pdf_bytes: bytes) -> str:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    return "\n".join(page.get_text() for page in doc)


def compute_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def upload_resume(pdf_bytes: bytes, filename: str, db: Session) -> Resume:
    file_hash = compute_hash(pdf_bytes)

    existing = db.query(Resume).filter_by(file_hash=file_hash).first()
    if existing:
        return existing

    db.query(Resume).filter_by(is_active=True).update({"is_active": False})

    text = extract_text(pdf_bytes)

    resume_dir = Path(settings.resume_dir)
    resume_dir.mkdir(parents=True, exist_ok=True)
    (resume_dir / filename).write_bytes(pdf_bytes)

    resume = Resume(
        filename=filename,
        file_hash=file_hash,
        text=text,
        is_active=True,
        created_at=datetime.utcnow(),
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return resume


def get_active_resume_text(db: Session) -> str | None:
    resume = db.query(Resume).filter_by(is_active=True).first()
    return resume.text if resume else None
