"""
extract.py — pull raw documents from MongoDB.
"""

import logging
from typing import Any

from pymongo import MongoClient
from pymongo.collection import Collection

from .config import MongoConfig

logger = logging.getLogger(__name__)


def get_collection(cfg: MongoConfig, collection: str | None = None) -> Collection:
    name = collection or cfg.collection
    client: MongoClient = MongoClient(cfg.uri)
    return client[cfg.database][name]


def extract(
    cfg: MongoConfig,
    collection: str | None = None,
    query: dict[str, Any] | None = None,
    projection: dict[str, Any] | None = None,
    batch_size: int = 500,
) -> list[dict[str, Any]]:
    """
    Fetch documents from MongoDB and return them as a list of dicts.

    Args:
        cfg:         MongoConfig with connection details.
        collection:  Optional override (defaults to cfg.collection).
        query:       Optional MongoDB filter dict (default: fetch all).
        projection:  Optional field projection dict.
        batch_size:  Cursor batch size for memory efficiency.

    Returns:
        List of raw document dicts (ObjectId converted to str).
    """
    coll_name = collection or cfg.collection
    coll = get_collection(cfg, coll_name)
    cursor = coll.find(
        filter=query or {},
        projection=projection,
        batch_size=batch_size,
    )

    docs: list[dict[str, Any]] = []
    for doc in cursor:
        doc["_id"] = str(doc["_id"])
        docs.append(doc)

    logger.info("Extracted %d documents from %s.%s", len(docs), cfg.database, coll_name)
    return docs
