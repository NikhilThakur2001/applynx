import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.fetchers.base import RawJob, log_fetch, save_if_new

ADZUNA_URL = "https://api.adzuna.com/v1/api/jobs/in/search/1"
SEARCH_TERMS = [
    "AI Engineer LangChain",
    "LLM Engineer",
    "Generative AI developer",
    "RAG engineer",
    "LangGraph developer",
    "Agentic AI engineer",
]


def fetch_adzuna(db: Session) -> int:
    if not settings.adzuna_app_id:
        return 0

    new_count = 0
    total = 0
    error = None

    try:
        for term in SEARCH_TERMS:
            params = {
                "app_id": settings.adzuna_app_id,
                "app_key": settings.adzuna_app_key,
                "what": term,
                "content-type": "application/json",
                "results_per_page": 20,
            }
            resp = httpx.get(ADZUNA_URL, params=params, timeout=30)
            resp.raise_for_status()
            for item in resp.json().get("results", []):
                total += 1
                location = item.get("location", {}).get("display_name", "")
                title = item.get("title", "")
                raw = RawJob(
                    url=item.get("redirect_url", ""),
                    title=title,
                    company=item.get("company", {}).get("display_name", ""),
                    source="adzuna",
                    location=location,
                    is_remote="remote" in location.lower() or "remote" in title.lower(),
                    jd_text=item.get("description", ""),
                )
                new_count += save_if_new(raw, db)
    except Exception as exc:
        error = str(exc)

    log_fetch("adzuna", total, new_count, error, db)
    return new_count
