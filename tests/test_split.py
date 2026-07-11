"""Tests for split.py — Greenhouse jobs payload → orgs + jobs."""

from etl.split import organization_id_from_name, split_jobs_payload, website_from_job_url


SAMPLE_DOC = {
    "_id": "mongo1",
    "jobs": [
        {
            "id": 8377280002,
            "title": "Account Executive, Mid Market",
            "company_name": "Brex",
            "absolute_url": "https://www.brex.com/careers/8377280002?gh_jid=8377280002",
            "location": {"name": "Seattle, Washington, United States"},
        },
        {
            "id": 7704444002,
            "title": "Account Executive, Mid Market",
            "company_name": "Brex",
            "absolute_url": "https://www.brex.com/careers/7704444002?gh_jid=7704444002",
            "location": {"name": "New York, New York, United States"},
        },
        {
            "id": 999,
            "title": "Engineer",
            "company_name": "Acme",
            "absolute_url": "https://acme.example/jobs/999",
        },
    ],
}


def test_organization_id_is_stable():
    assert organization_id_from_name("Brex") == organization_id_from_name("  brex  ")


def test_website_from_job_url():
    assert website_from_job_url("https://www.brex.com/careers/1") == "https://brex.com"


def test_split_jobs_payload_builds_orgs_and_jobs():
    orgs, jobs = split_jobs_payload([SAMPLE_DOC])

    assert len(orgs) == 2
    assert set(orgs["name"]) == {"Brex", "Acme"}
    assert set(orgs["organization_type"]) == {"unknown"}
    assert list(orgs.columns) == [
        "organization_id",
        "name",
        "organization_type",
        "industry",
        "website_url",
    ]

    assert len(jobs) == 3
    assert list(jobs.columns) == [
        "job_id",
        "organization_id",
        "title",
        "job_status",
        "apply_url",
    ]
    assert set(jobs["job_status"]) == {"open"}

    brex_id = organization_id_from_name("Brex")
    assert (jobs.loc[jobs["job_id"] == 8377280002, "organization_id"] == brex_id).all()


def test_split_empty_payload():
    orgs, jobs = split_jobs_payload([])
    assert orgs.empty and jobs.empty


def test_split_mongo_payload_wrapper_docs():
    """Mongo stores one job per doc under payload (market_intelligence_raw shape)."""
    docs = [
        {
            "_id": "1",
            "boardToken": "coinbase",
            "source": "greenhouse",
            "payload": {
                "id": 7809557,
                "title": "Software Engineer",
                "company_name": "Coinbase",
                "absolute_url": "https://www.coinbase.com/careers/jobs/7809557",
            },
        },
        {
            "_id": "2",
            "payload": {
                "id": 7809558,
                "title": "Designer",
                "company_name": "Coinbase",
                "absolute_url": "https://www.coinbase.com/careers/jobs/7809558",
            },
        },
    ]
    orgs, jobs = split_jobs_payload(docs)
    assert len(orgs) == 1
    assert orgs.iloc[0]["name"] == "Coinbase"
    assert len(jobs) == 2
    assert set(jobs["job_id"]) == {7809557, 7809558}
