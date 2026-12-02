import uuid
from datetime import datetime, timezone
from typing import Any


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def new_id() -> str:
    return uuid.uuid4().hex


def clean(doc: Any) -> Any:
    """Make a Mongo doc JSON-safe: drop _id, datetimes -> ISO strings."""
    if isinstance(doc, list):
        return [clean(d) for d in doc]
    if isinstance(doc, dict):
        out = {}
        for k, v in doc.items():
            if k == "_id":
                continue
            out[k] = clean(v)
        return out
    if isinstance(doc, datetime):
        return iso(doc)
    return doc
