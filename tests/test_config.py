"""Tests for config.py."""

import pytest

from etl.config import PostgresConfig, load_config


def _set_base_env(monkeypatch) -> None:
    monkeypatch.setenv("MONGO_URI", "mongodb://localhost:27017")
    monkeypatch.setenv("MONGO_DB", "mydb")
    monkeypatch.setenv("MONGO_COLLECTION", "raw_jobs")
    monkeypatch.setenv("PG_DB", "etl_db")
    monkeypatch.setenv("PG_USER", "postgres")
    monkeypatch.setenv("PG_PASSWORD", "secret")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("PG_HOST", raising=False)
    monkeypatch.delenv("PG_PORT", raising=False)


def test_postgres_url():
    cfg = PostgresConfig(
        host="db.example",
        port=5433,
        database="etl",
        user="u",
        password="p",
    )
    assert cfg.url == "postgresql+psycopg2://u:p@db.example:5433/etl"


def test_load_config_enrich_disabled_by_default(monkeypatch):
    _set_base_env(monkeypatch)
    monkeypatch.delenv("ENRICH_ENABLED", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    settings = load_config()

    assert settings.enrich_enabled is False
    assert settings.mongo.database == "mydb"
    assert settings.mongo.collection == "raw_jobs"
    assert settings.groq.api_key == ""
    assert settings.organizations_table == "organizations"
    assert settings.jobs_table == "jobs"


def test_load_config_enrich_enabled_requires_groq_key(monkeypatch):
    _set_base_env(monkeypatch)
    monkeypatch.setenv("ENRICH_ENABLED", "true")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")

    settings = load_config()

    assert settings.enrich_enabled is True
    assert settings.groq.api_key == "gsk_test"


def test_load_config_missing_required_env(monkeypatch):
    for key in (
        "MONGO_URI",
        "MONGO_DB",
        "MONGO_COLLECTION",
        "PG_DB",
        "PG_USER",
        "PG_PASSWORD",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.delenv("ENRICH_ENABLED", raising=False)

    with pytest.raises(KeyError):
        load_config()
