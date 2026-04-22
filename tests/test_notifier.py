from unittest.mock import MagicMock, patch

from app.models import Job
from app.notifier import _job_html_block, send_daily_digest, send_strong_alert


def _make_job(**kwargs):
    defaults = dict(
        id=1, title="AI Engineer", company="Razorpay", score=88,
        tier="strong", location="Bangalore", screening_note="Great fit.",
        cover_note="I bring LangGraph experience.", url="https://example.com/1",
        status="screened",
    )
    defaults.update(kwargs)
    return Job(**defaults)


def test_job_html_block_contains_key_fields():
    job = _make_job()
    html = _job_html_block(job)
    assert "AI Engineer" in html
    assert "Razorpay" in html
    assert "88/100" in html
    assert "Great fit." in html
    assert "LangGraph experience" in html


def test_send_strong_alert_calls_sendgrid():
    job = _make_job()
    with patch("app.notifier.SendGridAPIClient") as mock_sg:
        mock_client = MagicMock()
        mock_sg.return_value = mock_client
        send_strong_alert(job)
        mock_client.send.assert_called_once()


def test_send_strong_alert_subject_contains_score():
    job = _make_job(score=91)
    with patch("app.notifier.SendGridAPIClient") as mock_sg:
        mock_client = MagicMock()
        mock_sg.return_value = mock_client
        send_strong_alert(job)
        call_args = mock_client.send.call_args[0][0]
        assert "91" in call_args.subject


def test_send_daily_digest_no_jobs_skips_email(db_session):
    with patch("app.notifier.SendGridAPIClient") as mock_sg:
        mock_client = MagicMock()
        mock_sg.return_value = mock_client
        send_daily_digest(db_session)
        mock_client.send.assert_not_called()
