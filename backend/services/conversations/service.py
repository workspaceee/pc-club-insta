"""Customers, conversations, messages, statuses and handoff to a human."""
from datetime import timedelta

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from core.audit import audit
from core.db import db
from core.utils import new_id, now_utc
from services import settings_store
from tasks.queue import enqueue

AUTO, WAITING_HUMAN, HUMAN_ACTIVE = "AUTO", "WAITING_HUMAN", "HUMAN_ACTIVE"
STATUSES = [AUTO, WAITING_HUMAN, HUMAN_ACTIVE]
STATUS_RU = {AUTO: "Автоматический", WAITING_HUMAN: "Ждёт менеджера", HUMAN_ACTIVE: "В работе у менеджера"}
IG_WINDOW = timedelta(hours=24)


async def get_or_create_customer(channel: str, external_id: str, name: str = "", username: str = "") -> dict:
    doc = await db.customers.find_one({"channel": channel, "external_id": external_id}, {"_id": 0})
    if doc:
        return doc
    doc = {"id": new_id(), "channel": channel, "external_id": external_id, "name": name, "username": username,
           "created_at": now_utc()}
    try:
        await db.customers.insert_one(doc)
    except DuplicateKeyError:
        return await db.customers.find_one({"channel": channel, "external_id": external_id}, {"_id": 0})
    doc.pop("_id", None)
    return doc


async def get_or_create_conversation(customer: dict) -> dict:
    conv = await db.conversations.find_one_and_update(
        {"customer_id": customer["id"]},
        {"$setOnInsert": {
            "id": new_id(), "customer_id": customer["id"], "channel": customer["channel"],
            "customer": {k: customer.get(k) for k in ("name", "username", "external_id")},
            "status": AUTO, "booking_draft": {}, "offered": None, "clarify_count": 0,
            "handoff": None, "unread": 0, "created_at": now_utc(), "last_message_at": now_utc(),
        }},
        upsert=True, projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    return conv


async def store_inbound(conv: dict, *, text: str | None, external_id: str | None, attachments: list | None = None,
                        sent_at=None) -> dict | None:
    """Persist an incoming message; returns None for a duplicate delivery."""
    msg = {"id": new_id(), "conversation_id": conv["id"], "direction": "in", "sender": "customer",
           "text": text, "attachments": attachments or [], "processing": "pending", "state": "received",
           "created_at": sent_at or now_utc()}
    if external_id:
        msg["external_id"] = external_id
    try:
        await db.messages.insert_one(msg)
    except DuplicateKeyError:
        return None
    await db.conversations.update_one({"id": conv["id"]}, {
        "$set": {"last_message_at": now_utc(), "last_inbound_at": now_utc(),
                 "last_text": text or "[вложение]", "last_direction": "in"},
        "$inc": {"unread": 1}})
    msg.pop("_id", None)
    from services.ai import language
    await language.remember_client_language(conv, text)
    await enqueue("process_conversation", {"conversation_id": conv["id"]}, dedupe_key=f"proc:{msg['id']}")
    return msg


async def queue_outbound(conv: dict, text: str, *, sender: str = "ai", kind: str = "reply",
                         dedupe_key: str | None = None, meta: dict | None = None, attachments: list | None = None) -> dict:
    """Create the outbound record and a delivery job (idempotent by dedupe_key)."""
    if dedupe_key:
        existing = await db.messages.find_one({"dedupe_key": dedupe_key}, {"_id": 0})
        if existing:
            return existing
    if sender in ("ai", "system"):  # automatic texts follow the client's language; staff replies stay as typed
        from services.ai import language
        text = await language.localize(conv, text)
    msg = {"id": new_id(), "conversation_id": conv["id"], "direction": "out", "sender": sender, "kind": kind,
           "text": text, "state": "queued", "processing": "n/a", "meta": meta or {}, "attachments": attachments or [],
           "created_at": now_utc()}
    if dedupe_key:
        msg["dedupe_key"] = dedupe_key
    await db.messages.insert_one(msg)
    msg.pop("_id", None)
    await db.conversations.update_one({"id": conv["id"]}, {"$set": {
        "last_message_at": now_utc(), "last_text": text or ("🧾 Чек брони" if any(a.get("kind") == "receipt" for a in attachments or [])
                                                            else "[вложение]"), "last_direction": "out"}})
    await enqueue("deliver_message", {"message_id": msg["id"]}, dedupe_key=f"deliver:{msg['id']}", max_attempts=4)
    return msg


async def set_status(conv_id: str, status: str, *, actor: str, reason: str = "") -> dict | None:
    upd = {"status": status, "status_changed_at": now_utc(), "status_changed_by": actor}
    if status == AUTO:
        upd.update({"handoff": None, "clarify_count": 0})
    conv = await db.conversations.find_one_and_update({"id": conv_id}, {"$set": upd}, projection={"_id": 0},
                                                     return_document=ReturnDocument.AFTER)
    if conv:
        if status == AUTO:  # messages that arrived during manual mode stay unanswered by AI
            await db.messages.update_many({"conversation_id": conv_id, "processing": "pending"},
                                          {"$set": {"processing": "skipped", "skip_reason": "manual_mode"}})
        await audit("conversation.status", f"Диалог → {STATUS_RU.get(status, status)}" + (f": {reason}" if reason else ""),
                    actor=actor, details={"conversation_id": conv_id, "status": status})
    return conv


async def handoff(conv: dict, *, reason: str, code: str, last_message: str, collected: dict | None = None,
                  notify_client: bool = True, dedupe_key: str | None = None) -> None:
    """Stop automation, tell the client (configured template), alert the manager."""
    templates = await settings_store.get("templates")
    risk = await settings_store.get("risk")
    info = {"reason": reason, "code": code, "at": now_utc(), "last_message": last_message,
            "collected": collected or {}, "telegram": "queued" if risk.get("telegram_notify") else "disabled"}
    await db.conversations.update_one({"id": conv["id"]}, {"$set": {
        "status": WAITING_HUMAN, "handoff": info, "status_changed_at": now_utc(), "status_changed_by": "ai"}})
    await db.messages.update_many({"conversation_id": conv["id"], "processing": "pending"},
                                  {"$set": {"processing": "skipped", "skip_reason": "handoff"}})
    client_text = templates.get({"group": "handoff_group", "limit_quantity": "handoff_group", "event": "handoff_event"}.get(code, ""), "") \
        or templates.get("handoff")
    if notify_client and client_text:
        await queue_outbound(conv, client_text, sender="ai", kind="handoff",
                             dedupe_key=(dedupe_key and f"{dedupe_key}:handoff"))
    if risk.get("telegram_notify"):
        await enqueue("telegram_notify", {"conversation_id": conv["id"]},
                      dedupe_key=f"tg:{conv['id']}:{info['at'].isoformat()}", max_attempts=5)
    await audit("conversation.handoff", f"Передача менеджеру: {reason}", actor="ai",
                details={"conversation_id": conv["id"], "code": code}, level="warn")


def in_window(conv: dict) -> bool:
    last = conv.get("last_inbound_at")
    if not last:
        return False
    if last.tzinfo is None:
        from datetime import timezone
        last = last.replace(tzinfo=timezone.utc)
    return now_utc() - last < IG_WINDOW
