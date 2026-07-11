"""
transform.py — clean pandas DataFrames (and optional raw-doc normalize).
"""

import logging
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


def clean_dataframe(
    df: pd.DataFrame,
    dedupe_subset: list[str] | None = None,
) -> pd.DataFrame:
    """
    Apply shared cleaning to an already-tabular DataFrame.

    Steps:
      1. Drop fully-empty columns.
      2. Strip whitespace from string columns.
      3. Parse obvious date columns.
      4. Deduplicate on dedupe_subset (if provided and columns exist).
    """
    if df.empty:
        return df.copy()

    out = df.copy()

    before = len(out.columns)
    out.dropna(axis=1, how="all", inplace=True)
    logger.debug("Dropped %d fully-null columns", before - len(out.columns))

    str_cols = out.select_dtypes(include="object").columns
    out[str_cols] = out[str_cols].apply(lambda col: col.str.strip() if col.dtype == object else col)

    date_hints = [c for c in out.columns if any(kw in c.lower() for kw in ("date", "_at", "time"))]
    for col in date_hints:
        try:
            out[col] = pd.to_datetime(out[col], errors="coerce", utc=True)
        except Exception:
            pass

    if dedupe_subset:
        keys = [c for c in dedupe_subset if c in out.columns]
        if keys:
            before_dedup = len(out)
            out.drop_duplicates(subset=keys, keep="first", inplace=True)
            logger.debug("Deduplication removed %d rows", before_dedup - len(out))

    out.reset_index(drop=True, inplace=True)
    logger.info("Clean complete: %d rows, %d columns", len(out), len(out.columns))
    return out


def transform(docs: list[dict[str, Any]], dedupe_subset: list[str] | None = None) -> pd.DataFrame:
    """
    Load raw documents into a DataFrame, flatten nested dicts, then clean.

    For the jobs board flow, prefer split_jobs_payload() then clean_dataframe().
    """
    if not docs:
        logger.warning("No documents to transform — returning empty DataFrame.")
        return pd.DataFrame()

    df = pd.json_normalize(docs, sep=".")
    logger.info("Loaded %d rows, %d columns after json_normalize", len(df), len(df.columns))

    if dedupe_subset is None and "_id" in df.columns:
        dedupe_subset = ["_id"]

    return clean_dataframe(df, dedupe_subset=dedupe_subset)
