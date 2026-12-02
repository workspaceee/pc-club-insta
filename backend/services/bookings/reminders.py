"""Booking reminders: one message per booking, `reminder_minutes_before` before the start (club time)."""
from datetime import timedelta

from core.audit import audit
from core.db import db
from core.utils import now_utc
from services import settings_store
from services.bookings import service as bk
from services.conversations import service as cs


def _render(tpl: str, **kw) -> str:
    try:
        return (tpl or "").format(**kw)
    except (KeyError, IndexError, ValueError):
        return tpl or ""


async def send_due(*, force_ids: list[str] | None = None) -> dict:
    rules = await settings_store.get("booking_rules")
    templates = await settings_store.get("templates")
    if not rules.get("reminders_enabled", True) and not force_ids:
        return {"sent": 0, "skipped": 0, "disabled": True}
    now_local = bk.club_now(rules.get("timezone", "Europe/Moscow"))
    horizon = now_local + timedelta(minutes=int(rules.get("reminder_minutes_before", 60)))
    q = {"status": {"$in": list(bk.ACTIVE_STATUSES)}, "conversation_id": {"$ne": None}, "reminder_sent_at": None}
    if force_ids:
        q["id"] = {"$in": force_ids}
    else:
        q["start_local"] = {"$gt": bk.fmt(now_local), "$lte": bk.fmt(horizon)}
    sent = skipped = 0
    for b in await db.reservations.find(q, {"_id": 0}).to_list(500):
        # claim atomically so overlapping runs never send twice
        claimed = await db.reservations.find_one_and_update({"id": b["id"], "reminder_sent_at": None},
                                                            {"$set": {"reminder_sent_at": now_utc()}})
        if not claimed:
            continue
        conv = await db.conversations.find_one({"id": b["conversation_id"]}, {"_id": 0})
        if not conv or (conv["channel"] == "instagram" and not cs.in_window(conv)):
            skipped += 1
            await db.reservations.update_one({"id": b["id"]}, {"$set": {"reminder_state": "skipped_window"}})
            continue
        day = "сегодня" if b["start_local"][:10] == bk.fmt(now_local)[:10] else "завтра"
        text = _render(templates.get("reminder"), date=day, start=b["start_local"][11:16], end=b["end_local"][11:16],
                       category=b["category_name"], quantity=b["quantity"])
        await cs.queue_outbound(conv, text, sender="system", kind="reminder", dedupe_key=None if force_ids else f"reminder:{b['id']}",
                                meta={"reservation_id": b["id"]})
        await db.reservations.update_one({"id": b["id"]}, {"$set": {"reminder_state": "sent"}})
        sent += 1
    if sent or skipped:
        await audit("booking.reminder", f"Напоминания о бронях: отправлено {sent}, пропущено {skipped}", actor="system")
    return {"sent": sent, "skipped": skipped}
