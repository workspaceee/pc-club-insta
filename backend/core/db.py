"""Database access. Repository-style helpers keep Mongo specifics in one place so
the storage layer can be swapped for PostgreSQL (SQLAlchemy) later."""
import logging

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, IndexModel

from core.config import DB_NAME, MONGO_URL

client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]
log = logging.getLogger("db")

INDEXES: dict[str, list[IndexModel]] = {
    "users": [IndexModel([("user_id", ASCENDING)], name="user_id", unique=True)],
    "knowledge_items": [IndexModel([("id", ASCENDING)], name="id", unique=True),
                        IndexModel([("updated_at", DESCENDING)], name="updated")],
    "knowledge_chunks": [IndexModel([("item_id", ASCENDING)], name="item_id")],
    "resource_categories": [IndexModel([("id", ASCENDING)], name="id", unique=True)],
    "tariffs": [IndexModel([("id", ASCENDING)], name="id", unique=True)],
    "customers": [IndexModel([("id", ASCENDING)], name="id", unique=True),
                  IndexModel([("channel", ASCENDING), ("external_id", ASCENDING)], name="channel_ext", unique=True)],
    "conversations": [IndexModel([("id", ASCENDING)], name="id", unique=True),
                      IndexModel([("customer_id", ASCENDING)], name="customer"),
                      IndexModel([("status", ASCENDING), ("last_message_at", DESCENDING)], name="status_last")],
    "messages": [IndexModel([("id", ASCENDING)], name="id", unique=True),
                 IndexModel([("external_id", ASCENDING)], name="external_id", unique=True,
                            partialFilterExpression={"external_id": {"$type": "string"}}),
                 IndexModel([("conversation_id", ASCENDING), ("created_at", ASCENDING)], name="conv_created")],
    "reservations": [IndexModel([("id", ASCENDING)], name="id", unique=True),
                     IndexModel([("category_id", ASCENDING), ("start_local", ASCENDING), ("end_local", ASCENDING)], name="cat_interval"),
                     IndexModel([("start_local", ASCENDING)], name="start")],
    "ai_runs": [IndexModel([("conversation_id", ASCENDING), ("created_at", DESCENDING)], name="conv_created")],
    "audit_events": [IndexModel([("created_at", DESCENDING)], name="created")],
    "jobs": [IndexModel([("status", ASCENDING), ("run_at", ASCENDING)], name="status_run"),
             IndexModel([("dedupe_key", ASCENDING)], name="dedupe", unique=True,
                        partialFilterExpression={"dedupe_key": {"$type": "string"}})],
    "webhook_events": [IndexModel([("received_at", DESCENDING)], name="received")],
    "oauth_states": [IndexModel([("expires_at", ASCENDING)], name="ttl", expireAfterSeconds=0)],
}


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:  # never block boot on an index
                log.error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)
