from app.fetchers.base import RawJob, save_if_new
from app.fetchers.remotive import _is_ai_role
from app.models import Job


def test_save_new_job(db_session):
    raw = RawJob(
        url="https://example.com/job/1",
        title="AI Engineer",
        company="Razorpay",
        source="jsearch",
        location="Bangalore, India",
        is_remote=False,
        jd_text="LangChain LangGraph RAG experience required",
    )
    result = save_if_new(raw, db_session)
    assert result is True
    assert db_session.query(Job).filter_by(url="https://example.com/job/1").count() == 1


def test_skip_duplicate_job(db_session):
    raw = RawJob(
        url="https://example.com/job/2",
        title="LLM Engineer",
        company="Sarvam AI",
        source="adzuna",
        location="Remote",
        is_remote=True,
        jd_text="LLM experience required",
    )
    first = save_if_new(raw, db_session)
    second = save_if_new(raw, db_session)
    assert first is True
    assert second is False
    assert db_session.query(Job).filter_by(url="https://example.com/job/2").count() == 1


def test_empty_url_not_saved(db_session):
    raw = RawJob(url="", title="Ghost Job", company="Ghost", source="jsearch",
                 location="", is_remote=False, jd_text="")
    result = save_if_new(raw, db_session)
    assert result is False


def test_is_ai_role_positive():
    assert _is_ai_role("AI Engineer", "") is True
    assert _is_ai_role("Backend Developer", "LangChain RAG pipeline") is True
    assert _is_ai_role("LLM Engineer", "") is True


def test_is_ai_role_negative():
    assert _is_ai_role("Frontend Developer", "React TypeScript CSS") is False
    assert _is_ai_role("Product Manager", "Roadmap planning stakeholders") is False
