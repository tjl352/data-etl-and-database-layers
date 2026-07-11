"""Tests for pipeline.py — split flow and enrich toggle."""

from unittest.mock import patch

import pandas as pd

from etl.config import GroqConfig, MongoConfig, PostgresConfig, Settings
from etl.pipeline import run


def _settings(*, enrich_enabled: bool = False) -> Settings:
    return Settings(
        mongo=MongoConfig(
            uri="mongodb://localhost:27017",
            database="test_db",
            collection="raw_jobs",
        ),
        groq=GroqConfig(api_key="k", model="m", max_tokens=64, temperature=0.0),
        postgres=PostgresConfig(
            host="localhost",
            port=5432,
            database="etl_db",
            user="u",
            password="p",
        ),
        enrich_enabled=enrich_enabled,
    )


def test_run_loads_orgs_then_jobs_and_skips_enrich():
    settings = _settings(enrich_enabled=False)
    docs = [{"_id": "1", "jobs": []}]
    orgs = pd.DataFrame(
        [
            {
                "organization_id": 1,
                "name": "Brex",
                "organization_type": "unknown",
                "industry": None,
                "website_url": None,
            }
        ]
    )
    jobs = pd.DataFrame(
        [{"job_id": 1, "organization_id": 1, "title": "AE", "job_status": "open", "apply_url": "https://x"}]
    )

    with (
        patch("etl.pipeline.extract", return_value=docs) as mock_extract,
        patch("etl.pipeline.split_jobs_payload", return_value=(orgs, jobs)),
        patch("etl.pipeline.clean_dataframe", side_effect=lambda df, dedupe_subset=None: df),
        patch("etl.pipeline.enrich") as mock_enrich,
        patch("etl.pipeline.load", side_effect=[1, 1]) as mock_load,
    ):
        stats = run(settings=settings)

    mock_extract.assert_called_once()
    mock_enrich.assert_not_called()
    assert mock_load.call_count == 2
    assert mock_load.call_args_list[0].kwargs["table"] == "organizations"
    assert mock_load.call_args_list[1].kwargs["table"] == "jobs"
    assert stats["organizations"]["loaded"] == 1
    assert stats["jobs"]["loaded"] == 1


def test_run_calls_enrich_when_enabled():
    settings = _settings(enrich_enabled=True)
    orgs = pd.DataFrame(
        [
            {
                "organization_id": 1,
                "name": "Brex",
                "organization_type": "unknown",
                "industry": None,
                "website_url": None,
            }
        ]
    )
    jobs = pd.DataFrame(
        [{"job_id": 1, "organization_id": 1, "title": "AE", "job_status": "open", "apply_url": "https://x"}]
    )

    with (
        patch("etl.pipeline.extract", return_value=[{"jobs": []}]),
        patch("etl.pipeline.split_jobs_payload", return_value=(orgs, jobs)),
        patch("etl.pipeline.clean_dataframe", side_effect=lambda df, dedupe_subset=None: df),
        patch("etl.pipeline.enrich", side_effect=lambda df, *a, **k: df) as mock_enrich,
        patch("etl.pipeline.load", return_value=1),
    ):
        run(settings=settings)

    assert mock_enrich.call_count == 2
