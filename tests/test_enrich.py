"""Tests for enrich.py — Groq enrichment (mocked)."""

import json
from unittest.mock import MagicMock, patch

import pandas as pd

from etl.enrich import _parse_response, enrich


def test_parse_response_valid_json():
    payload = [
        {"category": "tools", "sentiment": "positive", "tags": ["a"], "summary": "ok"},
    ]
    assert _parse_response(json.dumps(payload), 1) == payload


def test_parse_response_invalid_json_returns_empty_dicts():
    assert _parse_response("not-json", 2) == [{}, {}]


def test_enrich_empty_dataframe(groq_cfg):
    result = enrich(pd.DataFrame(), groq_cfg, text_columns=["name"])
    assert result.empty


def test_enrich_skips_when_text_columns_missing(groq_cfg, sample_df):
    result = enrich(sample_df, groq_cfg, text_columns=["missing_col"])
    assert list(result.columns) == list(sample_df.columns)


def test_enrich_merges_llm_fields(groq_cfg, sample_df):
    llm_rows = [
        {
            "category": "product",
            "sentiment": "positive",
            "tags": ["widget"],
            "summary": "A widget.",
        },
        {
            "category": "product",
            "sentiment": "neutral",
            "tags": ["gadget"],
            "summary": "A gadget.",
        },
    ]
    mock_response = MagicMock()
    mock_response.choices[0].message.content = json.dumps(llm_rows)

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = mock_response

    with patch("etl.enrich.Groq", return_value=mock_client):
        result = enrich(sample_df, groq_cfg, text_columns=["name", "description"], batch_size=20)

    assert "category" in result.columns
    assert "sentiment" in result.columns
    assert "tags" in result.columns
    assert "summary" in result.columns
    assert result.iloc[0]["category"] == "product"
    mock_client.chat.completions.create.assert_called_once()
