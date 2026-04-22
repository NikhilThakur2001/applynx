import json
import re
from dataclasses import dataclass
from datetime import datetime

import ollama
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Job

PROMPT_TEMPLATE = """You are a technical recruiter. Evaluate this candidate for the job.

RESUME:
{resume_text}

JOB DESCRIPTION:
{jd_text}

Score the candidate 0-100 for this specific role.
Return ONLY valid JSON — no explanation, no markdown, no preamble:
{{
  "score": <integer 0-100>,
  "tier": "<strong|maybe|skip>",
  "reasoning": "<2-3 sentences explaining the match or mismatch>",
  "cover_note": "<3-4 sentence first-person cover note tailored to this specific role and company>"
}}

Scoring rules: score>=85 is strong, 70-84 is maybe, <70 is skip. tier must match score."""


@dataclass
class ScreenResult:
    score: int
    tier: str
    reasoning: str
    cover_note: str


def assign_tier(score: int, strong_threshold: int, maybe_threshold: int) -> str:
    if score >= strong_threshold:
        return "strong"
    if score >= maybe_threshold:
        return "maybe"
    return "skip"


def parse_screener_response(raw: str) -> ScreenResult:
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON found in LLM response: {raw[:300]}")
    data = json.loads(match.group())
    return ScreenResult(
        score=int(data["score"]),
        tier=data["tier"],
        reasoning=data["reasoning"],
        cover_note=data["cover_note"],
    )


def screen_job(job: Job, resume_text: str, db: Session) -> ScreenResult:
    prompt = PROMPT_TEMPLATE.format(
        resume_text=resume_text,
        jd_text=job.jd_text or "(no description provided)",
    )
    response = ollama.chat(
        model=settings.ollama_model,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0.1},
    )
    raw = response["message"]["content"]
    result = parse_screener_response(raw)
    result.tier = assign_tier(result.score, settings.strong_threshold, settings.maybe_threshold)

    job.score = result.score
    job.tier = result.tier
    job.screening_note = result.reasoning
    job.cover_note = result.cover_note
    job.status = "screened"
    job.screened_at = datetime.utcnow()
    db.commit()
    return result
