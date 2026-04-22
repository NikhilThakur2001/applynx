import logging
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import create_tables, get_db
from app.models import Job, Resume
from app.resume import upload_resume
from app.scheduler import setup_scheduler

logging.basicConfig(level=logging.INFO)

_scheduler = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    global _scheduler
    _scheduler = setup_scheduler()
    _scheduler.start()
    yield
    _scheduler.shutdown()


app = FastAPI(title="applynx", lifespan=lifespan)
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


# ── Overview ────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def overview(request: Request, db: Session = Depends(get_db)):
    stats = {
        "total": db.query(func.count(Job.id)).scalar() or 0,
        "strong": db.query(func.count(Job.id)).filter(Job.tier == "strong").scalar() or 0,
        "maybe": db.query(func.count(Job.id)).filter(Job.tier == "maybe").scalar() or 0,
        "skip": db.query(func.count(Job.id)).filter(Job.tier == "skip").scalar() or 0,
        "applied": db.query(func.count(Job.id)).filter(Job.status == "applied").scalar() or 0,
        "ignored": db.query(func.count(Job.id)).filter(Job.status == "ignored").scalar() or 0,
        "new_count": db.query(func.count(Job.id)).filter(Job.status.in_(["new", "screened"])).scalar() or 0,
    }
    last_job = db.query(Job).order_by(Job.fetched_at.desc()).first()
    return templates.TemplateResponse("overview.html", {
        "request": request,
        "stats": stats,
        "last_fetch": last_job.fetched_at if last_job else None,
    })


# ── Job list ─────────────────────────────────────────────────────────────────

@app.get("/jobs", response_class=HTMLResponse)
def jobs_list(
    request: Request,
    tab: str = "new",
    tier: str = "all",
    source: str = "all",
    q: str = "",
    show_ignored: bool = False,
    db: Session = Depends(get_db),
):
    query = db.query(Job)
    if tab == "applied":
        query = query.filter(Job.status == "applied")
    elif show_ignored:
        query = query.filter(Job.status.in_(["new", "screened", "ignored"]))
    else:
        query = query.filter(Job.status.in_(["new", "screened"]))

    if tier != "all":
        query = query.filter(Job.tier == tier)
    if source != "all":
        query = query.filter(Job.source == source)
    if q:
        like = f"%{q}%"
        query = query.filter(
            Job.title.ilike(like) | Job.company.ilike(like) | Job.location.ilike(like)
        )

    jobs = query.order_by(Job.fetched_at.desc()).all()
    new_count = db.query(func.count(Job.id)).filter(Job.status.in_(["new", "screened"])).scalar() or 0
    applied_count = db.query(func.count(Job.id)).filter(Job.status == "applied").scalar() or 0

    return templates.TemplateResponse("jobs.html", {
        "request": request,
        "jobs": jobs,
        "tab": tab,
        "tier": tier,
        "source": source,
        "q": q,
        "show_ignored": show_ignored,
        "new_count": new_count,
        "applied_count": applied_count,
    })


# ── Job detail ────────────────────────────────────────────────────────────────

@app.get("/jobs/{job_id}", response_class=HTMLResponse)
def job_detail(job_id: int, request: Request, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return templates.TemplateResponse("job_detail.html", {"request": request, "job": job})


@app.post("/jobs/{job_id}/status")
def update_job_status(job_id: int, status: str, db: Session = Depends(get_db)):
    if status not in ("applied", "ignored", "new", "screened"):
        raise HTTPException(status_code=400, detail="Invalid status")
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job.status = status
    job.status_updated_at = datetime.utcnow()
    db.commit()
    return {"ok": True, "status": status}


# ── Resume ────────────────────────────────────────────────────────────────────

@app.get("/resume", response_class=HTMLResponse)
def resume_page(request: Request, db: Session = Depends(get_db)):
    active = db.query(Resume).filter(Resume.is_active == True).first()
    return templates.TemplateResponse("resume.html", {"request": request, "resume": active})


@app.post("/resume")
async def upload_resume_endpoint(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files accepted")
    contents = await file.read()
    resume = upload_resume(contents, file.filename, db)
    return {"ok": True, "hash": resume.file_hash, "filename": resume.filename}


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "ts": datetime.utcnow().isoformat()}
