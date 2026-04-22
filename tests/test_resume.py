from unittest.mock import MagicMock, patch

import pytest

from app.models import Resume
from app.resume import compute_hash, get_active_resume_text, upload_resume


def test_compute_hash_deterministic():
    data = b"test pdf content"
    assert compute_hash(data) == compute_hash(data)


def test_compute_hash_different_inputs():
    assert compute_hash(b"content a") != compute_hash(b"content b")


def test_get_active_resume_text(db_session):
    db_session.add(Resume(filename="cv.pdf", file_hash="hash1", text="Python LangChain", is_active=True))
    db_session.commit()
    assert get_active_resume_text(db_session) == "Python LangChain"


def test_get_active_resume_text_none(db_session):
    assert get_active_resume_text(db_session) is None


def test_upload_resume_creates_active_record(db_session, tmp_path):
    fake_pdf = b"%PDF-1.4 fake"
    with patch("app.resume.fitz.open") as mock_fitz, \
         patch("app.resume.settings") as mock_settings:
        mock_settings.resume_dir = str(tmp_path)
        mock_doc = MagicMock()
        mock_page = MagicMock()
        mock_page.get_text.return_value = "Python FastAPI LangChain"
        mock_doc.__iter__ = MagicMock(return_value=iter([mock_page]))
        mock_fitz.return_value = mock_doc

        resume = upload_resume(fake_pdf, "cv.pdf", db_session)

    assert resume.is_active is True
    assert resume.filename == "cv.pdf"


def test_upload_resume_deactivates_previous(db_session, tmp_path):
    old = Resume(filename="old.pdf", file_hash="oldhash", text="old text", is_active=True)
    db_session.add(old)
    db_session.commit()

    with patch("app.resume.fitz.open") as mock_fitz, \
         patch("app.resume.settings") as mock_settings:
        mock_settings.resume_dir = str(tmp_path)
        mock_doc = MagicMock()
        mock_page = MagicMock()
        mock_page.get_text.return_value = "New resume text"
        mock_doc.__iter__ = MagicMock(return_value=iter([mock_page]))
        mock_fitz.return_value = mock_doc

        new_resume = upload_resume(b"%PDF-1.4 new", "new.pdf", db_session)

    db_session.refresh(old)
    assert old.is_active is False
    assert new_resume.is_active is True


def test_upload_same_hash_returns_existing(db_session, tmp_path):
    data = b"%PDF-1.4 same content"
    existing_hash = compute_hash(data)
    existing = Resume(filename="cv.pdf", file_hash=existing_hash, text="Same text", is_active=True)
    db_session.add(existing)
    db_session.commit()

    result = upload_resume(data, "cv.pdf", db_session)
    assert result.id == existing.id
