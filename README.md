# data-etl-and-database-layers

MongoDB jobs-board payload → Pandas (+ optional Groq) → PostgreSQL **organizations** + **jobs**.

## Architecture

![Code architecture](docs/architecture.svg)

## Pipeline

1. **Extract** — one Mongo collection (docs with a Greenhouse job under `payload`)
2. **Split** — derive organizations from `payload.company_name`; map each `payload` to a job row
3. **Clean** — shared pandas cleaning on each DataFrame
4. **Enrich** — optional Groq fields (`ENRICH_ENABLED`, default off)
5. **Load** — upsert `organizations`, then `jobs`

People is out of scope until you have a people source.

### Split mapping (from your API sample)

| Postgres column | Source |
|-----------------|--------|
| `organizations.name` | `company_name` |
| `organizations.website_url` | host of `absolute_url` |
| `organizations.organization_id` | stable hash of company name |
| `jobs.job_id` | `id` |
| `jobs.title` | `title` |
| `jobs.apply_url` | `absolute_url` |
| `jobs.job_status` | default `open` |
| `jobs.organization_id` | FK to derived org |

### Transform before / after (generic cleaner)

`clean_dataframe` / `transform` reshape and clean tabular data (strip, dates, dedupe). Domain shaping for this board lives in `split.py`.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env   # fill in your credentials
```

## Usage

```bash
python -m etl.pipeline                 # organizations + jobs
python -m etl.pipeline organizations
python -m etl.pipeline jobs
```

```python
from etl.pipeline import run

run()                  # both tables
run(entity="jobs")     # jobs only (still derives orgs in-memory; loads jobs table)
```

Set `ENRICH_ENABLED=true` and `GROQ_API_KEY` to turn enrich on.

## Tests

```bash
python3 -m pytest
python3 -m pytest tests/test_extract.py   # one file
python3 -m pytest tests/test_split.py
```

## Layout

```
.
├── etl/
│   ├── config.py
│   ├── extract.py      # one Mongo pull
│   ├── split.py        # payload → orgs_df + jobs_df
│   ├── transform.py    # shared cleaning
│   ├── enrich.py       # optional Groq
│   ├── load.py         # shared Postgres upsert
│   └── pipeline.py     # orchestrator
├── tests/
├── .env.example
└── requirements.txt
```

## Environment variables

| Variable | Purpose |
|----------|---------|
| `MONGO_URI`, `MONGO_DB`, `MONGO_COLLECTION` | Single jobs-board source collection |
| `ENRICH_ENABLED` | `false` (default) skips Groq |
| `GROQ_*` | Groq settings when enrich is on |
| `PG_*` | PostgreSQL connection |
| `PG_TABLE_ORGANIZATIONS`, `PG_TABLE_JOBS` | Target table names |
