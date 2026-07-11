"""
load.py — upsert the enriched DataFrame into PostgreSQL.
"""

import logging
from typing import Literal

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .config import PostgresConfig

logger = logging.getLogger(__name__)


def get_engine(cfg: PostgresConfig) -> Engine:
    return create_engine(cfg.url, pool_pre_ping=True)


def ensure_table(engine: Engine, table: str, df: pd.DataFrame) -> None:
    """
    Create the target table if it doesn't exist, inferring column types
    from the DataFrame. For production, prefer explicit DDL migrations.
    """
    with engine.begin() as conn:
        # Use pandas to create table only if missing
        df.head(0).to_sql(
            table,
            con=conn,
            if_exists="replace" if False else "fail",  # never replace via this path
            index=False,
        )
    logger.debug("Table '%s' verified / created.", table)


def load(
    df: pd.DataFrame,
    cfg: PostgresConfig,
    table: str,
    if_exists: Literal["append", "replace", "fail"] = "append",
    conflict_column: str | None = "_id",
    chunk_size: int = 500,
) -> int:
    """
    Write the DataFrame to PostgreSQL.

    For simple append/replace, uses df.to_sql().
    For upsert (ON CONFLICT DO UPDATE), generates raw SQL via psycopg2.

    Args:
        df:               Enriched DataFrame from enrich().
        cfg:              PostgresConfig with connection details.
        table:            Target table name.
        if_exists:        Passed to to_sql when not upserting.
        conflict_column:  If set, perform INSERT … ON CONFLICT DO UPDATE
                          instead of a plain insert.
        chunk_size:       Rows per INSERT batch.

    Returns:
        Number of rows written.
    """
    if df.empty:
        logger.warning("Empty DataFrame — nothing to load.")
        return 0

    engine = get_engine(cfg)

    if conflict_column and conflict_column in df.columns:
        rows_written = _upsert(df, engine, table, conflict_column, chunk_size)
    else:
        df.to_sql(table, con=engine, if_exists=if_exists, index=False, chunksize=chunk_size)
        rows_written = len(df)

    logger.info("Loaded %d rows into '%s'", rows_written, table)
    return rows_written


# ---------------------------------------------------------------------------
# Upsert helper
# ---------------------------------------------------------------------------

def _upsert(
    df: pd.DataFrame,
    engine: Engine,
    table: str,
    conflict_col: str,
    chunk_size: int,
) -> int:
    """
    Perform a PostgreSQL INSERT … ON CONFLICT (conflict_col) DO UPDATE SET …
    for all other columns.
    """
    cols = list(df.columns)
    update_cols = [c for c in cols if c != conflict_col]

    col_names = ", ".join(f'"{c}"' for c in cols)
    placeholders = ", ".join(f":{c}" for c in cols)
    update_clause = ", ".join(f'"{c}" = EXCLUDED."{c}"' for c in update_cols)

    sql = text(
        f"""
        INSERT INTO "{table}" ({col_names})
        VALUES ({placeholders})
        ON CONFLICT ("{conflict_col}") DO UPDATE SET
            {update_clause}
        """
    )

    records = df.where(df.notna(), other=None).to_dict(orient="records")
    total = 0

    with engine.begin() as conn:
        for i in range(0, len(records), chunk_size):
            batch = records[i : i + chunk_size]
            conn.execute(sql, batch)
            total += len(batch)

    return total
