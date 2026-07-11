"""Tests for load.py — PostgreSQL write (mocked)."""

from unittest.mock import MagicMock, patch

import pandas as pd

from etl.load import load


def test_load_empty_dataframe_returns_zero(postgres_cfg):
    assert load(pd.DataFrame(), postgres_cfg, table="normalized_records") == 0


def test_load_uses_upsert_when_conflict_column_present(postgres_cfg):
    df = pd.DataFrame([{"_id": "abc", "name": "Widget"}])

    with (
        patch("etl.load.get_engine") as mock_get_engine,
        patch("etl.load._upsert", return_value=1) as mock_upsert,
    ):
        mock_get_engine.return_value = MagicMock()
        rows = load(df, postgres_cfg, table="normalized_records", conflict_column="_id")

    assert rows == 1
    mock_upsert.assert_called_once()


def test_load_uses_to_sql_without_conflict_column(postgres_cfg):
    df = pd.DataFrame([{"name": "Widget"}])

    with patch("etl.load.get_engine") as mock_get_engine:
        engine = MagicMock()
        mock_get_engine.return_value = engine
        with patch.object(df, "to_sql") as mock_to_sql:
            rows = load(
                df,
                postgres_cfg,
                table="normalized_records",
                conflict_column=None,
            )

    assert rows == 1
    mock_to_sql.assert_called_once()
