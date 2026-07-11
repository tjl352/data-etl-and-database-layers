"""Shared fixtures for unit tests (no live Mongo / Groq / Postgres)."""

import pandas as pd
import pytest

from etl.config import GroqConfig, MongoConfig, PostgresConfig


@pytest.fixture
def mongo_cfg() -> MongoConfig:
    return MongoConfig(
        uri="mongodb://localhost:27017",
        database="test_db",
        collection="raw_jobs",
    )


@pytest.fixture
def groq_cfg() -> GroqConfig:
    return GroqConfig(
        api_key="test-key",
        model="llama3-8b-8192",
        max_tokens=512,
        temperature=0.0,
    )


@pytest.fixture
def postgres_cfg() -> PostgresConfig:
    return PostgresConfig(
        host="localhost",
        port=5432,
        database="etl_db",
        user="postgres",
        password="secret",
    )


@pytest.fixture
def sample_docs() -> list[dict]:
    return [
        {
            "_id": "abc123",
            "name": "  Widget  ",
            "description": "A useful widget",
            "address": {"city": "NY"},
            "created_at": "2024-01-15T12:00:00Z",
            "empty_col": None,
        },
        {
            "_id": "def456",
            "name": "Gadget",
            "description": "Another thing",
            "address": {"city": "SF"},
            "created_at": "2024-02-01T08:30:00Z",
            "empty_col": None,
        },
    ]


@pytest.fixture
def sample_df(sample_docs) -> pd.DataFrame:
    from etl.transform import transform

    return transform(sample_docs)
