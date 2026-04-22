import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.fetchers.base import RawJob, log_fetch, save_if_new

JSEARCH_URL = "https://jsearch.p.rapidapi.com/search"
SEARCH_QUERIES = [
    "AI Engineer India",
    "LLM Engineer India",
    "Generative AI Engineer India",
    "LangChain developer India",
    "RAG Engineer India",
    "AI Engineer remote",
    "LangGraph developer remote",
]


def fetch_jsearch(db: Session) -> int:
    if not settings.jsearch_api_key:
        return 0

    headers = {
        "X-RapidAPI-Key": settings.jsearch_api_key,
        "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
    }
    new_count = 0
    total = 0
    error = None

    try:
        for query in SEARCH_QUERIES:
            params = {"query": query, "num_pages": "1", "date_posted": "today"}
            resp = httpx.get(JSEARCH_URL, headers=headers, params=params, timeout=30)
            resp.raise_for_status()
            for item in resp.json().get("data", []):
                total += 1
                raw = RawJob(
                    url=item.get("job_apply_link") or item.get("job_id", ""),
                    title=item.get("job_title", ""),
                    company=item.get("employer_name", ""),
                    source="jsearch",
                    location=f"{item.get('job_city', '')} {item.get('job_country', '')}".strip(),
                    is_remote=bool(item.get("job_is_remote", False)),
                    jd_text=item.get("job_description", ""),
                )
                new_count += save_if_new(raw, db)
    except Exception as exc:
        error = str(exc)

    log_fetch("jsearch", total, new_count, error, db)
    return new_count
