from core.db import db
from core.utils import new_id, now_utc


async def audit(kind: str, summary: str, actor: str = "system", details: dict | None = None, level: str = "info") -> None:
    """AuditEvent: key settings changes and results of important operations.
    Never put secrets into details."""
    await db.audit_events.insert_one({
        "id": new_id(), "kind": kind, "summary": summary, "actor": actor,
        "details": details or {}, "level": level, "created_at": now_utc(),
    })
