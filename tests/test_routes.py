from app.models import Job, Resume


def test_overview_loads(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"applynx" in resp.content


def test_jobs_new_tab(client):
    resp = client.get("/jobs?tab=new")
    assert resp.status_code == 200


def test_jobs_applied_tab(client):
    resp = client.get("/jobs?tab=applied")
    assert resp.status_code == 200


def test_job_detail_not_found(client):
    resp = client.get("/jobs/99999")
    assert resp.status_code == 404


def test_job_detail_found(client, db_session):
    job = Job(url="https://example.com/j1", title="AI Eng", company="Corp",
              status="screened", tier="strong", score=88)
    db_session.add(job)
    db_session.commit()
    resp = client.get(f"/jobs/{job.id}")
    assert resp.status_code == 200
    assert b"AI Eng" in resp.content


def test_update_status_applied(client, db_session):
    job = Job(url="https://example.com/j2", title="LLM Eng", status="screened")
    db_session.add(job)
    db_session.commit()
    resp = client.post(f"/jobs/{job.id}/status?status=applied")
    assert resp.status_code == 200
    assert resp.json()["status"] == "applied"
    db_session.refresh(job)
    assert job.status == "applied"


def test_update_status_invalid(client, db_session):
    job = Job(url="https://example.com/j3", title="Eng")
    db_session.add(job)
    db_session.commit()
    resp = client.post(f"/jobs/{job.id}/status?status=banana")
    assert resp.status_code == 400


def test_resume_page_no_resume(client):
    resp = client.get("/resume")
    assert resp.status_code == 200


def test_upload_non_pdf_rejected(client):
    resp = client.post(
        "/resume",
        files={"file": ("cv.docx", b"fake content", "application/octet-stream")},
    )
    assert resp.status_code == 400


def test_jobs_search_filter(client, db_session):
    db_session.add(Job(url="https://example.com/j4", title="LangChain Dev", company="Zepto", status="screened"))
    db_session.add(Job(url="https://example.com/j5", title="Frontend Eng", company="Swiggy", status="screened"))
    db_session.commit()
    resp = client.get("/jobs?q=LangChain")
    assert resp.status_code == 200
    assert b"LangChain Dev" in resp.content
    assert b"Frontend Eng" not in resp.content


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
