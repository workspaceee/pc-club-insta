"""Staff confirmation of bookings made by the AI ("two-step" booking):

1. AI checks the seats and creates the booking as `pending` — the seats are already held, so two
   clients can never get the same seats (the capacity check counts pending bookings too).
2. Staff get a Telegram card with ✅ Confirm / ❌ Cancel (also possible in the panel).
3. Confirm → the client gets the receipt picture (English, «CONFIRMED») — exactly ONCE per booking, only after
   a staff confirmation; Cancel → a cancellation message (text only).
Every decision is atomic: the first press wins, a second press only reports the current state.
"""
import logging
import secrets

from core.audit import audit
from core.db import db
from core.money import fmt_money
from core.utils import now_utc
from services import settings_store
from services.bookings import service as bk
from services.conversations.common import render, ru_date
from tasks.queue import enqueue

log = logging.getLogger("confirm")


def staff_required(rules: dict) -> bool:
    return rules.get("default_status") == "pending"


async def notify_staff(booking: dict, kind: str = "new", last_message: str = "") -> None:
    """Send (kind=new|changed) or refresh (kind=update) the Telegram card of a booking."""
    if kind != "update":
        await db.reservations.update_one({"id": booking["id"]}, {"$set": {"tg_kind": kind, "tg_last_message": last_message[:300]}})
    await enqueue("telegram_booking", {"reservation_id": booking["id"], "kind": kind},
                  dedupe_key=f"tgbk:{booking['id']}:{kind}:{now_utc().timestamp():.3f}", max_attempts=5)


def receipt_url(base: str, token: str) -> str:
    return f"{base.rstrip('/')}/api/receipts/{token}.png"


async def decide(rid: str, decision: str, *, who: str, base: str, via: str) -> tuple[bool, dict | None]:
    """decision: "confirm" | "cancel". Returns (changed_now, booking). Only a pending booking can be decided."""
    if decision not in ("confirm", "cancel"):
        raise ValueError(decision)
    rules = await settings_store.get("booking_rules")
    now_local = bk.fmt(bk.club_now(rules.get("timezone", "Europe/Moscow")))
    upd = {"decided_by": who, "decided_via": via, "decided_at": now_utc(), "decided_at_local": now_local, "updated_at": now_utc()}
    if decision == "confirm":
        cur = await db.reservations.find_one({"id": rid}, {"_id": 0, "receipt_token": 1}) or {}
        # one receipt per booking: a re-confirmation (after a change) keeps the same picture link
        upd.update({"status": "confirmed", "receipt_token": cur.get("receipt_token") or secrets.token_urlsafe(18)})
    else:
        upd.update({"status": "cancelled", "cancel_reason": "staff"})
    b = await db.reservations.find_one_and_update({"id": rid, "status": "pending"}, {"$set": upd}, projection={"_id": 0},
                                                  return_document=True)
    if not b:
        return False, await db.reservations.find_one({"id": rid}, {"_id": 0})
    if not b.get("code"):
        b["code"] = bk.booking_code(b["id"])
        await db.reservations.update_one({"id": rid}, {"$set": {"code": b["code"]}})
    word = "подтверждена" if decision == "confirm" else "отменена"
    await audit("booking.status", f"Бронь {b['category_name']} {b['start_local'].replace('T', ' ')} {word} администратором ({who}, {via})",
                actor=who, details={"reservation_id": rid, "conversation_id": b.get("conversation_id")})
    await _tell_client(b, decision, base)
    await notify_staff(b, "update")
    return True, await db.reservations.find_one({"id": rid}, {"_id": 0})


async def _tell_client(b: dict, decision: str, base: str) -> None:
    from services.bookings import receipt
    from services.conversations import service as cs
    if not b.get("conversation_id"):
        return
    conv = await db.conversations.find_one({"id": b["conversation_id"]}, {"_id": 0})
    if not conv:
        return
    if conv["channel"] == "instagram" and not cs.in_window(conv):
        await db.reservations.update_one({"id": b["id"]}, {"$set": {"receipt_state": "skipped_window"}})
        return
    templates = await settings_store.get("templates")
    fmt = dict(category=b["category_name"], quantity=b["quantity"], date=ru_date(b["start_local"][:10]),
               start=b["start_local"][11:16], end=b["end_local"][11:16], code=b.get("code") or "")
    if decision == "confirm":
        if b.get("receipt_sent"):
            return  # the receipt goes to the client only once per booking
        await db.reservations.update_one({"id": b["id"]}, {"$set": {"receipt_lang": receipt.RECEIPT_LANG, "receipt_state": "sent",
                                                                    "receipt_sent": True}})
        # by default the client gets ONLY the receipt picture; an owner-written caption is sent with it if set
        text = render(templates.get("booking_staff_confirmed"), **fmt) if (templates.get("booking_staff_confirmed") or "").strip() else ""
        await cs.queue_outbound(conv, text, sender="system", kind="receipt", dedupe_key=f"receipt:{b['id']}",
                                meta={"reservation_id": b["id"]},
                                attachments=[{"type": "image", "url": receipt_url(base, b["receipt_token"]), "kind": "receipt"}])
    else:
        text = render(templates.get("booking_staff_cancelled"), **fmt)
        await cs.queue_outbound(conv, text, sender="system", kind="booking_update", dedupe_key=f"staff-cancel:{b['id']}",
                                meta={"reservation_id": b["id"]})


async def receipt_png(token: str) -> bytes | None:
    from services.bookings import receipt
    b = await db.reservations.find_one({"receipt_token": token}, {"_id": 0})
    if not b or b.get("status") not in ("confirmed", "completed"):
        return None  # the picture says CONFIRMED — it exists only for a booking the staff confirmed
    business = await settings_store.get("business")
    rules = await settings_store.get("booking_rules")
    cat = await db.resource_categories.find_one({"id": b["category_id"]}, {"_id": 0, "kind": 1, "name": 1, "name_en": 1}) or {}
    b = {**b, "zone_en": receipt.zone_name(cat, b.get("category_name", ""))}
    money = fmt_money(b["estimated_total"], business) if b.get("estimated_total") else ""
    return receipt.render(b, club=business.get("club_name") or business.get("business_name") or "Club",
                          address=business.get("address", ""), instagram=business.get("instagram_handle", ""), money=money,
                          lang=receipt.RECEIPT_LANG, hold_minutes=int(rules.get("late_hold_minutes", 15)),
                          is_console=cat.get("kind") == "console")
