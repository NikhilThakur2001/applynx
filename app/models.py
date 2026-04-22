from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text

from app.database import Base


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True)
    url = Column(String, unique=True, nullable=False)
    title = Column(String)
    company = Column(String)
    source = Column(String)
    location = Column(String)
    is_remote = Column(Boolean, default=False)
    jd_text = Column(Text)
    score = Column(Integer)
    tier = Column(String)
    status = Column(String, default="new")
    screening_note = Column(Text)
    cover_note = Column(Text)
    fetched_at = Column(DateTime, default=datetime.utcnow)
    screened_at = Column(DateTime)
    status_updated_at = Column(DateTime)


class Resume(Base):
    __tablename__ = "resume"

    id = Column(Integer, primary_key=True)
    filename = Column(String)
    file_hash = Column(String, unique=True)
    text = Column(Text)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class FetchLog(Base):
    __tablename__ = "fetch_log"

    id = Column(Integer, primary_key=True)
    run_at = Column(DateTime, default=datetime.utcnow)
    source = Column(String)
    jobs_found = Column(Integer, default=0)
    jobs_new = Column(Integer, default=0)
    jobs_skipped = Column(Integer, default=0)
    error = Column(Text)
