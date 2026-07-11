"""
split.py — turn Greenhouse-style jobs payloads into organizations + jobs tables.

Source shape (per Mongo doc):
  { "payload": { "id", "title", "company_name", "absolute_url", ... }, "boardToken", ... }

Also supports a raw API body: { "jobs": [ ... ] }
"""

from __future__ import annotations

import hashlib
import logging
from typing import Any
from urllib.parse import urlparse

import pandas as pd

logger = logging.getLogger(__name__)


def organization_id_from_name(name: str) -> int:
    """Stable positive bigint-friendly id derived from company name."""
    normalized = name.strip().lower()
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return int(digest[:15], 16)


def website_from_job_url(url: str | None) -> str | None:
    if not url:
        return None
    host = urlparse(url).netloc.strip().lower()
    if not host:
        return None
    if host.startswith("www."):
        host = host[4:]
    return f"https://{host}"


def _iter_job_records(docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Collect job objects from common storage shapes:

    1. API body:           { "jobs": [ {...}, ... ] }
    2. Wrapped mono doc:   { "payload": { id, title, company_name, ... }, ... }
    3. Bare job document:  { "id", "title", "company_name", ... }
    """
    jobs: list[dict[str, Any]] = []
    for doc in docs:
        if isinstance(doc.get("jobs"), list):
            jobs.extend(j for j in doc["jobs"] if isinstance(j, dict))
            continue

        payload = doc.get("payload")
        if isinstance(payload, dict) and (
            "title" in payload or "id" in payload or "company_name" in payload
        ):
            jobs.append(payload)
            continue

        if "title" in doc and ("id" in doc or "company_name" in doc):
            jobs.append(doc)

    return jobs


def split_jobs_payload(docs: list[dict[str, Any]]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Split raw Mongo/API docs into (organizations_df, jobs_df) matching the Postgres schema.

    organizations: organization_id, name, organization_type, industry, website_url
    jobs:          job_id, organization_id, title, job_status, apply_url
    """
    raw_jobs = _iter_job_records(docs)
    if not raw_jobs:
        logger.warning("No jobs found in payload — returning empty DataFrames.")
        return pd.DataFrame(), pd.DataFrame()

    org_rows: dict[int, dict[str, Any]] = {}
    job_rows: list[dict[str, Any]] = []

    for job in raw_jobs:
        company_name = (job.get("company_name") or "").strip()
        if not company_name:
            logger.debug("Skipping job without company_name: id=%s", job.get("id"))
            continue

        org_id = organization_id_from_name(company_name)
        apply_url = job.get("absolute_url")
        if org_id not in org_rows:
            org_rows[org_id] = {
                "organization_id": org_id,
                "name": company_name,
                # NOT NULL in Postgres; Greenhouse payload has no type — placeholder until enrich/manual.
                "organization_type": "unknown",
                "industry": None,
                "website_url": website_from_job_url(apply_url),
            }
        elif not org_rows[org_id].get("website_url"):
            org_rows[org_id]["website_url"] = website_from_job_url(apply_url)

        job_id = job.get("id")
        if job_id is None:
            logger.debug("Skipping job without id for company=%s", company_name)
            continue

        job_rows.append(
            {
                "job_id": int(job_id) if not isinstance(job_id, int) else job_id,
                "organization_id": org_id,
                "title": (job.get("title") or "").strip() or None,
                "job_status": "open",
                "apply_url": apply_url,
            }
        )

    organizations_df = pd.DataFrame(list(org_rows.values()))
    jobs_df = pd.DataFrame(job_rows)

    logger.info(
        "Split payload into %d organizations and %d jobs",
        len(organizations_df),
        len(jobs_df),
    )
    return organizations_df, jobs_df
