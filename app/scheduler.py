import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.database import SessionLocal
from app.fetchers import run_api_fetchers, run_apify_fetchers
from app.models import Job
from app.notifier import send_daily_digest, send_strong_alert
from app.resume import get_active_resume_text
from app.screener import screen_job

log = logging.getLogger(__name__)


def _screen_new_jobs(db) -> None:
    resume_text = get_active_resume_text(db)
    if not resume_text:
        log.warning("No active resume — skipping screening")
        return
    pending = db.query(Job).filter_by(status="new").all()
    for job in pending:
        try:
            result = screen_job(job, resume_text, db)
            if result.tier == "strong":
                try:
                    send_strong_alert(job)
                except Exception as exc:
                    log.error("SendGrid error for job %s: %s", job.id, exc)
        except Exception as exc:
            log.error("Screening failed for job %s: %s", job.id, exc)


def _api_fetch_cycle() -> None:
    db = SessionLocal()
    try:
        run_api_fetchers(db)
        _screen_new_jobs(db)
    except Exception as exc:
        log.error("API fetch cycle error: %s", exc)
    finally:
        db.close()


def _apify_fetch_cycle() -> None:
    db = SessionLocal()
    try:
        run_apify_fetchers(db)
        _screen_new_jobs(db)
    except Exception as exc:
        log.error("Apify fetch cycle error: %s", exc)
    finally:
        db.close()


def _daily_digest_job() -> None:
    db = SessionLocal()
    try:
        send_daily_digest(db)
    except Exception as exc:
        log.error("Daily digest error: %s", exc)
    finally:
        db.close()


def setup_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler()
    scheduler.add_job(_api_fetch_cycle, IntervalTrigger(hours=2), id="api_fetch")
    scheduler.add_job(_apify_fetch_cycle, IntervalTrigger(hours=8), id="apify_fetch")
    # 8am IST = 2:30am UTC
    scheduler.add_job(_daily_digest_job, CronTrigger(hour=2, minute=30), id="daily_digest")
    return scheduler
