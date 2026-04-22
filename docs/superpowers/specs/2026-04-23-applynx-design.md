# applynx — Design Spec
**Author:** Nikhil Thakur  
**Date:** 2026-04-23  
**Status:** Approved

---

## 1. Problem

Manual job searching across 5 portals (LinkedIn, Naukri, Wellfound, Instahire, Arc) is time-intensive. Good matches get missed. No tracking of what was seen, skipped, or applied to. Goal: automate discovery, screening, and tracking so Nikhil only touches jobs worth his time.

---

## 2. Goals

- Hourly job discovery from all 5 target portals
- LLM-based resume-vs-JD screening with scored tiers
- Deduplication — never process same job twice
- Pre-generated cover note for every flagged job
- Email alerts for strong matches; daily digest for maybe matches
- Dashboard: full job list with tabs, filters, tier labels, status management
- Deploy: single Docker container on Contabo VPS, ~1-1.5GB footprint
- Stay within Apify $5/month free tier

---

## 3. Non-Goals

- Auto-applying to jobs (account ban risk, reputation risk)
- Scraping job portals directly (ToS violation, ban risk)
- Multi-user support
- Mobile app

---

## 4. Data Sourcing Strategy

Direct scraping is prohibited by all 5 target sites' ToS. LinkedIn has litigated against scrapers. Strategy: use legitimate APIs and a commercial scraping service.

| Source | Covers | Cost | Frequency |
|---|---|---|---|
| JSearch API (RapidAPI) | LinkedIn, Indeed, Glassdoor | Free 200 req/mo (option: paid ~$10/mo for 500) | Every 4hr (180 req/mo — fits free tier); drop to 2hr if on paid plan |
| Adzuna API | Broad aggregator | Free 5k req/mo | Every 2hr |
| Remotive API | Remote-only roles | Free, no auth | Every 2hr |
| Apify actors | Naukri, Wellfound, Arc, Instahire | ~$3/mo within free $5 | Every 8hr |

**Apify budget guard:** check monthly spend via Apify API before each run. Skip if spend ≥ $4.50.

**Search queries:**
- Primary: `"AI Engineer"`, `"LLM Engineer"`, `"Generative AI Engineer"`, `"AI-powered SDE"`
- Secondary: `"LangChain"`, `"LangGraph"`, `"RAG Engineer"`, `"GenAI SDE"`, `"Agentic AI"`
- Location: India OR remote/work-from-anywhere

---

## 5. Architecture

```
┌─────────────────────────────────────────────────────┐
│                   Contabo VPS                        │
│                                                      │
│  ┌──────────────┐    ┌─────────────────────────┐    │
│  │   applynx    │    │  Ollama                 │    │
│  │  container   │───▶│  DeepSeek-R1-Distill    │    │
│  │              │    │  Qwen-7B                │    │
│  └──────┬───────┘    └─────────────────────────┘    │
│         │                                            │
│    SQLite volume (jobs.db + resume/)                 │
└─────────┼───────────────────────────────────────────┘
          │
    ┌─────┴──────────────────────────────┐
    │  External APIs                     │
    │  JSearch · Adzuna · Remotive       │
    │  Apify (Naukri/Wellfound/Arc/      │
    │         Instahire actors)          │
    └────────────────────────────────────┘
          │
    ┌─────┴──────────────────┐
    │  SendGrid email alerts  │
    └─────────────────────────┘
```

**Four subsystems inside the container:**

| Subsystem | Role |
|---|---|
| APScheduler | Triggers fetch cycles (4hr JSearch / 2hr Adzuna+Remotive / 8hr Apify) |
| Fetchers | One module per source; dedup against SQLite on ingest |
| Screener | Calls Ollama/DeepSeek, scores JD vs resume, assigns tier, generates cover note |
| FastAPI | Serves dashboard + REST API for status updates |

**Data flow:**
```
Scheduled tick
  → fetch jobs from sources (4hr JSearch / 2hr Adzuna+Remotive / 8hr Apify)
  → dedup: SELECT 1 FROM jobs WHERE url = ?
  → new jobs → Screener (sequential, one at a time)
  → score + tier + cover_note written to SQLite
  → strong (>85%) → immediate SendGrid alert
  → maybe (70-85%) → daily 8am IST digest
  → dashboard reflects live state
```

---

## 6. Data Model

```sql
jobs (
  id                INTEGER PRIMARY KEY,
  url               TEXT UNIQUE NOT NULL,
  title             TEXT,
  company           TEXT,
  source            TEXT,          -- jsearch|adzuna|remotive|apify_naukri|apify_wellfound|apify_arc|apify_instahire
  location          TEXT,
  is_remote         BOOLEAN,
  jd_text           TEXT,
  score             INTEGER,       -- 0-100
  tier              TEXT,          -- strong|maybe|skip
  status            TEXT DEFAULT 'new',  -- new|screened|applied|ignored|expired
  screening_note    TEXT,          -- DeepSeek reasoning (2-3 sentences)
  cover_note        TEXT,          -- pre-generated cover note (3-4 sentences)
  fetched_at        DATETIME,
  screened_at       DATETIME,
  status_updated_at DATETIME
)

resume (
  id          INTEGER PRIMARY KEY,
  filename    TEXT,
  file_hash   TEXT UNIQUE,         -- SHA256, detect changes
  text        TEXT,                -- cached extracted text
  is_active   BOOLEAN DEFAULT 1,
  created_at  DATETIME
)

fetch_log (
  id             INTEGER PRIMARY KEY,
  run_at         DATETIME,
  source         TEXT,
  jobs_found     INTEGER,
  jobs_new       INTEGER,
  jobs_skipped   INTEGER,
  error          TEXT
)
```

**Job status lifecycle:**
```
new → screened → applied
               → ignored
               → expired
```

---

## 7. Screener

**LLM:** DeepSeek-R1-Distill-Qwen-7B via Ollama at `http://localhost:11434`

**Prompt structure:**
```
RESUME:
{cached resume text}

JOB DESCRIPTION:
{jd_text}

Score this candidate 0-100 for this role.
Return valid JSON only:
{
  "score": <int 0-100>,
  "tier": "<strong|maybe|skip>",
  "reasoning": "<2-3 sentences explaining the match>",
  "cover_note": "<3-4 sentence first-person cover note tailored to this role>"
}
```

**Tier thresholds (configurable via .env):**
| Tier | Score | Action |
|---|---|---|
| strong | ≥85 | Immediate email alert |
| maybe | 70-84 | Daily digest email |
| skip | <70 | Logged, not surfaced |

Screener runs **sequentially** — local LLM, one job at a time, no parallelism needed.

---

## 8. Notifications

**SendGrid triggers:**
- **Strong match** → immediate email with: title, company, location, score, reasoning, cover note, job URL
- **Maybe matches** → daily digest at 8am IST, batched list with scores and links
- **No skip notifications**

---

## 9. Dashboard

**Stack:** FastAPI + Jinja2 templates + minimal vanilla JS (no framework)

### Overview page `/`
- Cards: Total Scanned, Strong count, Maybe count, Skip count
- Cards: Applied, Ignored, New (unreviewed)
- Last scan timestamp + next scan countdown

### Job List `/jobs`
- **Two tabs:** `New (N)` | `Applied (N)`
- Filters: tier (All / Strong / Maybe), source, free-text search (title/company/location)
- Sort: latest fetched → oldest (fixed, no override)
- Columns: Tier badge | Title | Company | Location | Source | Fetched
- Click row → Job Detail page
- `Show ignored` toggle on New tab reveals ignored jobs

### Job Detail `/jobs/{id}`
- Header: title, company, location, score badge, tier badge, source, fetched timestamp
- Actions: `[Mark as Applied]` | `[Ignore]`
  - Mark as Applied → job moves to Applied tab instantly (JS fetch, no reload)
  - Applied tab shows same columns + `Applied at` timestamp column
- Sections: JD Summary | Screening Reasoning | Cover Note (with copy button) | Full JD (expandable)

### Resume `/resume`
- Upload new PDF
- Shows active resume: filename, upload date, hash
- On upload: extract text, store hash, mark previous inactive

---

## 10. Project Structure

```
applynx/
├── app/
│   ├── main.py              # FastAPI app + lifespan startup
│   ├── scheduler.py         # APScheduler: 2hr API cycle, 8hr Apify cycle
│   ├── config.py            # env vars, thresholds, search queries
│   ├── database.py          # SQLite connection, table creation
│   ├── models.py            # SQLAlchemy ORM models
│   ├── fetchers/
│   │   ├── __init__.py
│   │   ├── jsearch.py
│   │   ├── adzuna.py
│   │   ├── remotive.py
│   │   └── apify.py         # 4 actors + usage budget check
│   ├── screener.py          # Ollama call, JSON parse, tier assignment
│   ├── notifier.py          # SendGrid immediate + daily digest
│   ├── resume.py            # PDF upload, PyMuPDF text extract, hash check
│   └── templates/
│       ├── base.html
│       ├── overview.html
│       ├── jobs.html
│       └── job_detail.html
├── data/                    # Docker volume mount
│   ├── jobs.db
│   └── resume/
├── docs/
│   └── superpowers/
│       └── specs/
│           └── 2026-04-23-applynx-design.md
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env
```

---

## 11. Deployment

**Dockerfile:**
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./app/
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**docker-compose.yml:**
```yaml
services:
  applynx:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./data:/data
    env_file: .env
    restart: unless-stopped
```

Ollama runs as a separate process on the VPS host (not containerized). Screener connects via `http://localhost:11434`.

**`.env` keys:**
```
JSEARCH_API_KEY=
ADZUNA_APP_ID=
ADZUNA_APP_KEY=
APIFY_TOKEN=
SENDGRID_API_KEY=
ALERT_FROM_EMAIL=
ALERT_TO_EMAIL=
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=deepseek-r1-distill-qwen-7b
STRONG_THRESHOLD=85
MAYBE_THRESHOLD=70
APIFY_MONTHLY_BUDGET=4.50
```

---

## 12. Key Constraints

| Constraint | Decision |
|---|---|
| No auto-apply | Account ban risk + reputation risk from unreviewed applications |
| No direct scraping | ToS violation on all 5 sites; LinkedIn litigated |
| Apify budget ≤ $5/mo | Every 8hr Apify runs + $4.50 circuit breaker |
| Local LLM only | Zero API cost; DeepSeek-R1-Distill-Qwen-7B via Ollama |
| Single container | ~1-1.5GB footprint target |
