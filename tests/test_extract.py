"""Tests for extract.py — MongoDB fetch (mocked)."""

from unittest.mock import MagicMock, patch

from bson import ObjectId

from etl.extract import extract


def test_extract_returns_docs_and_stringifies_object_id(mongo_cfg):
    oid = ObjectId()
    mock_collection = MagicMock()
    mock_collection.find.return_value = [{"_id": oid, "name": "Widget"}]

    with patch("etl.extract.get_collection", return_value=mock_collection):
        docs = extract(mongo_cfg)

    assert len(docs) == 1
    assert docs[0]["_id"] == str(oid)
    assert docs[0]["name"] == "Widget"
    mock_collection.find.assert_called_once_with(
        filter={},
        projection=None,
        batch_size=500,
    )


def test_extract_passes_query_and_projection(mongo_cfg):
    mock_collection = MagicMock()
    mock_collection.find.return_value = []

    query = {"status": "active"}
    projection = {"name": 1}

    with patch("etl.extract.get_collection", return_value=mock_collection) as mock_get:
        docs = extract(
            mongo_cfg,
            collection="raw_jobs",
            query=query,
            projection=projection,
            batch_size=100,
        )

    assert docs == []
    mock_get.assert_called_once_with(mongo_cfg, "raw_jobs")
    mock_collection.find.assert_called_once_with(
        filter=query,
        projection=projection,
        batch_size=100,
    )
