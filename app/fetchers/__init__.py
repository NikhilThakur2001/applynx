from sqlalchemy.orm import Session

from app.fetchers.adzuna import fetch_adzuna
from app.fetchers.apify import fetch_apify
from app.fetchers.jsearch import fetch_jsearch
from app.fetchers.remotive import fetch_remotive


def run_api_fetchers(db: Session) -> int:
    new = 0
    new += fetch_jsearch(db)
    new += fetch_adzuna(db)
    new += fetch_remotive(db)
    return new


def run_apify_fetchers(db: Session) -> int:
    return fetch_apify(db)
