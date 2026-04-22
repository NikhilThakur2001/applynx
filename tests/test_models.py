import pytest
from sqlalchemy.exc import IntegrityError

from app.models import FetchLog, Job, Resume


def test_job_default_status(db_session):
    job = Job(url="https://example.com/job/1", title="AI Engineer", company="Razorpay", source="jsearch")
    db_session.add(job)
    db_session.commit()
    fetched = db_session.query(Job).filter_by(url="https://example.com/job/1").first()
    assert fetched.status == "new"
    assert fetched.title == "AI Engineer"


def test_job_url_unique_constraint(db_session):
    db_session.add(Job(url="https://example.com/job/2", title="LLM Eng"))
    db_session.commit()
    db_session.add(Job(url="https://example.com/job/2", title="Duplicate"))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_resume_created(db_session):
    r = Resume(filename="cv.pdf", file_hash="abc123", text="Python FastAPI", is_active=True)
    db_session.add(r)
    db_session.commit()
    found = db_session.query(Resume).filter_by(file_hash="abc123").first()
    assert found.is_active is True
    assert found.text == "Python FastAPI"


def test_fetch_log_created(db_session):
    log = FetchLog(source="jsearch", jobs_found=10, jobs_new=3, jobs_skipped=7)
    db_session.add(log)
    db_session.commit()
    found = db_session.query(FetchLog).filter_by(source="jsearch").first()
    assert found.jobs_new == 3
    assert found.jobs_skipped == 7
