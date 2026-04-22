import httpx
from sqlalchemy.orm import Session

from app.fetchers.base import RawJob, log_fetch, save_if_new

REMOTIVE_URL = "https://remotive.com/api/remote-jobs"
SEARCH_TAGS = ["software-dev", "data"]
AI_KEYWORDS = {
    "ai", "llm", "langchain", "langgraph", "rag", "generative",
    "machine learning", "gpt", "llm engineer", "agentic",
}


def _is_ai_role(title: str, description: str) -> bool:
    text = (title + " " + description).lower()
    return any(kw in text for kw in AI_KEYWORDS)


def fetch_remotive(db: Session) -> int:
    new_count = 0
    total = 0
    error = None

    try:
        for tag in SEARCH_TAGS:
            resp = httpx.get(REMOTIVE_URL, params={"category": tag}, timeout=30)
            resp.raise_for_status()
            for item in resp.json().get("jobs", []):
                if not _is_ai_role(item.get("title", ""), item.get("description", "")):
                    continue
                total += 1
                raw = RawJob(
                    url=item.get("url", ""),
                    title=item.get("title", ""),
                    company=item.get("company_name", ""),
                    source="remotive",
                    location=item.get("candidate_required_location", "Worldwide"),
                    is_remote=True,
                    jd_text=item.get("description", ""),
                )
                new_count += save_if_new(raw, db)
    except Exception as exc:
        error = str(exc)

    log_fetch("remotive", total, new_count, error, db)
    return new_count
