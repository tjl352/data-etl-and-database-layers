"""Tests for transform.py — DataFrame cleaning."""

import pandas as pd

from etl.transform import transform


def test_transform_empty_docs():
    df = transform([])
    assert isinstance(df, pd.DataFrame)
    assert df.empty


def test_transform_flattens_nested_and_strips(sample_docs):
    df = transform(sample_docs)

    assert "address.city" in df.columns
    assert df.loc[0, "name"] == "Widget"
    assert "empty_col" not in df.columns


def test_transform_parses_date_columns(sample_docs):
    df = transform(sample_docs)

    assert pd.api.types.is_datetime64_any_dtype(df["created_at"])


def test_transform_deduplicates_on_id():
    docs = [
        {"_id": "same", "name": "first"},
        {"_id": "same", "name": "second"},
    ]
    df = transform(docs)

    assert len(df) == 1
    assert df.iloc[0]["name"] == "first"
