"""Last known state of the AI provider, shown to staff as a banner ("AI не отвечает: закончился баланс")."""
from core.db import db
from core.utils import now_utc

_ID = "llm"


async def record_ok() -> None:
    await db.system_status.update_one({"_id": _ID, "ok": {"$ne": True}},
                                      {"$set": {"ok": True, "kind": "", "message": "", "recovered_at": now_utc()}})


async def record_error(kind: str, message: str) -> None:
    await db.system_status.update_one({"_id": _ID}, {"$set": {"ok": False, "kind": kind, "message": message, "at": now_utc()},
                                                    "$inc": {"failures": 1}}, upsert=True)


async def get() -> dict:
    doc = await db.system_status.find_one({"_id": _ID}) or {}
    doc.pop("_id", None)
    return {"ok": doc.get("ok", True), "kind": doc.get("kind", ""), "message": doc.get("message", ""), "at": doc.get("at")}
