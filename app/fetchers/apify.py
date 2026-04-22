import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.fetchers.base import RawJob, log_fetch, save_if_new

APIFY_BASE = "https://api.apify.com/v2"

# Replace actor IDs with actual published actor IDs from Apify store
ACTORS: dict[str, str] = {
    "apify_naukri": "bebity/naukri-jobs-scraper",
    "apify_wellfound": "curious_coder/wellfound-scraper",
    "apify_arc": "apify/arc-jobs-scraper",
    "apify_instahire": "apify/instahire-scraper",
}

ACTOR_INPUTS: dict[str, dict] = {
    "apify_naukri": {
        "keywords": ["LangChain", "LangGraph", "RAG", "GenAI", "LLM Engineer", "AI Engineer"],
        "location": "India",
    },
    "apify_wellfound": {"role": "AI Engineer", "remote": True},
    "apify_arc": {"keyword": "AI Engineer LLM LangChain", "remote": True},
    "apify_instahire": {"query": "AI Engineer LangChain", "location": "India"},
}


def _get_monthly_spend() -> float:
    try:
        resp = httpx.get(
            f"{APIFY_BASE}/users/me",
            headers={"Authorization": f"Bearer {settings.apify_token}"},
            timeout=10,
        )
        resp.raise_for_status()
        return float(
            resp.json().get("data", {}).get("usageTotals", {}).get("ACTOR_COMPUTE_UNITS_USD", 0.0)
        )
    except Exception:
        return 0.0


def _run_actor(actor_id: str, input_data: dict) -> list[dict]:
    headers = {"Authorization": f"Bearer {settings.apify_token}"}
    run_resp = httpx.post(
        f"{APIFY_BASE}/acts/{actor_id}/runs",
        headers=headers,
        json={"input": input_data},
        params={"waitForFinish": 120},
        timeout=150,
    )
    run_resp.raise_for_status()
    run_id = run_resp.json()["data"]["id"]

    items_resp = httpx.get(
        f"{APIFY_BASE}/actor-runs/{run_id}/dataset/items",
        headers=headers,
        timeout=30,
    )
    items_resp.raise_for_status()
    return items_resp.json()


def fetch_apify(db: Session) -> int:
    if not settings.apify_token:
        return 0

    if _get_monthly_spend() >= settings.apify_monthly_budget:
        return 0

    new_count = 0

    for source_key, actor_id in ACTORS.items():
        total = 0
        actor_new = 0
        error = None
        try:
            items = _run_actor(actor_id, ACTOR_INPUTS[source_key])
            for item in items:
                total += 1
                raw = RawJob(
                    url=item.get("url") or item.get("jobUrl", ""),
                    title=item.get("title") or item.get("jobTitle", ""),
                    company=item.get("company") or item.get("companyName", ""),
                    source=source_key,
                    location=item.get("location", ""),
                    is_remote=bool(item.get("remote", False))
                    or "remote" in item.get("location", "").lower(),
                    jd_text=item.get("description") or item.get("jobDescription", ""),
                )
                saved = save_if_new(raw, db)
                actor_new += saved
                new_count += saved
        except Exception as exc:
            error = str(exc)
        log_fetch(source_key, total, actor_new, error, db)

    return new_count
