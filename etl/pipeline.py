"""
pipeline.py — jobs-board ETL orchestrator.

Flow:
  extract (one Mongo collection)
  → split into organizations + jobs DataFrames
  → clean each
  → optional enrich
  → load organizations, then jobs

Usage:
    python -m etl.pipeline                 # orgs + jobs
    python -m etl.pipeline organizations
    python -m etl.pipeline jobs
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from typing import Any, Literal

import pandas as pd

from .config import Settings, load_config
from .enrich import enrich
from .extract import extract
from .load import load
from .split import split_jobs_payload
from .transform import clean_dataframe

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

EntityName = Literal["organizations", "jobs"]


def _maybe_enrich(
    df: pd.DataFrame,
    settings: Settings,
    text_columns: tuple[str, ...],
    *,
    enabled: bool,
    batch_size: int,
) -> pd.DataFrame:
    if df.empty or not enabled:
        return df
    return enrich(df, settings.groq, text_columns=list(text_columns), batch_size=batch_size)


def run(
    entity: EntityName | None = None,
    *,
    settings: Settings | None = None,
    mongo_query: dict[str, Any] | None = None,
    mongo_projection: dict[str, Any] | None = None,
    enrich_enabled: bool | None = None,
    batch_size_extract: int = 500,
    batch_size_enrich: int = 20,
    batch_size_load: int = 500,
) -> dict[str, Any]:
    """
    Extract once, split into organizations + jobs, then load the requested tables.

    entity=None loads both (organizations first, then jobs).
    """
    t0 = time.perf_counter()
    settings = settings or load_config()
    do_enrich = settings.enrich_enabled if enrich_enabled is None else enrich_enabled
    load_orgs = entity in (None, "organizations")
    load_jobs = entity in (None, "jobs")

    # ── 1. Extract ────────────────────────────────────────────────────────
    logger.info("Step 1 — Extract from MongoDB.%s", settings.mongo.collection)
    docs = extract(
        settings.mongo,
        query=mongo_query,
        projection=mongo_projection,
        batch_size=batch_size_extract,
    )

    # ── 2. Split ──────────────────────────────────────────────────────────
    logger.info("Step 2 — Split payload into organizations + jobs")
    orgs_df, jobs_df = split_jobs_payload(docs)

    # ── 3. Clean ──────────────────────────────────────────────────────────
    logger.info("Step 3 — Clean DataFrames")
    orgs_df = clean_dataframe(orgs_df, dedupe_subset=["organization_id"])
    jobs_df = clean_dataframe(jobs_df, dedupe_subset=["job_id"])

    # ── 4. Enrich (optional) ──────────────────────────────────────────────
    if do_enrich:
        logger.info("Step 4 — Enrich with Groq API")
        if load_orgs:
            orgs_df = _maybe_enrich(
                orgs_df, settings, settings.org_text_columns, enabled=True, batch_size=batch_size_enrich
            )
        if load_jobs:
            jobs_df = _maybe_enrich(
                jobs_df, settings, settings.job_text_columns, enabled=True, batch_size=batch_size_enrich
            )
    else:
        logger.info("Step 4 — Enrich skipped (ENRICH_ENABLED=false)")

    # ── 5. Load ───────────────────────────────────────────────────────────
    stats: dict[str, Any] = {
        "extracted_docs": len(docs),
        "organizations": {"rows": len(orgs_df), "loaded": 0},
        "jobs": {"rows": len(jobs_df), "loaded": 0},
    }

    if load_orgs:
        logger.info("Step 5a — Load PostgreSQL.%s", settings.organizations_table)
        stats["organizations"]["loaded"] = load(
            orgs_df,
            settings.postgres,
            table=settings.organizations_table,
            conflict_column="organization_id",
            chunk_size=batch_size_load,
        )

    if load_jobs:
        logger.info("Step 5b — Load PostgreSQL.%s", settings.jobs_table)
        stats["jobs"]["loaded"] = load(
            jobs_df,
            settings.postgres,
            table=settings.jobs_table,
            conflict_column="job_id",
            chunk_size=batch_size_load,
        )

    elapsed = time.perf_counter() - t0
    logger.info("Pipeline complete in %.2fs — %s", elapsed, stats)
    return stats


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="ETL: one jobs-board extract → organizations + jobs tables."
    )
    parser.add_argument(
        "entity",
        nargs="?",
        choices=["organizations", "jobs"],
        help="Load only this table (default: both; orgs always derived for FK)",
    )
    args = parser.parse_args(argv)
    run(entity=args.entity)


if __name__ == "__main__":
    main()
