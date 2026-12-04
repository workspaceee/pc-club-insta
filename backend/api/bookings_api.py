"""Бронирования: список, ручное создание (та же защищённая операция), статусы, загрузка."""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from api.deps import actor_of, staff
from core.audit import audit
from core.db import db
from core.locks import LockBusy
from core.utils import clean, now_utc
from services import settings_store
from services.bookings import service as bk

router = APIRouter(prefix="/api/bookings")


class BookingIn(BaseModel):
    category_id: str
    quantity: int = Field(ge=1)
    date: str
    start_time: str
    duration_minutes: int = Field(ge=15)
    customer_name: str = ""
    customer_contact: str = ""
    note: str = ""
    status: str = "confirmed"


class StatusIn(BaseModel):
    status: str


async def _category(cid: str) -> dict:
    cat = await db.resource_categories.find_one({"id": cid}, {"_id": 0})
    if not cat:
        raise HTTPException(404, "Категория не найдена")
    return cat


@router.get("")
async def list_bookings(date: str = "", status: str = "", category_id: str = "", scope: str = "", _=Depends(staff)):
    q: dict = {}
    if date:
        nxt = (datetime.strptime(date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
        q["start_local"] = {"$lt": f"{nxt}T00:00"}
        q["end_local"] = {"$gt": f"{date}T00:00"}
    if status:
        q["status"] = {"$in": status.split(",")}
    if category_id:
        q["category_id"] = category_id
    if scope == "upcoming":
        rules = await settings_store.get("booking_rules")
        q["end_local"] = {"$gt": bk.fmt(bk.club_now(rules["timezone"]))}
    return clean(await db.reservations.find(q, {"_id": 0}).sort("start_local", 1).to_list(1000))


@router.get("/availability")
async def check_availability(category_id: str, date: str, start_time: str, duration_minutes: int, quantity: int = 1,
                             exclude_id: str = "", _=Depends(staff)):
    cat = await _category(category_id)
    rules = await settings_store.get("booking_rules")
    try:
        start, end = bk.build_interval(date, start_time, duration_minutes)
    except ValueError:
        raise HTTPException(422, "Неверная дата или время")
    free = await bk.availability(cat, start, end, exclude_id=exclude_id or None)
    tariffs = await db.tariffs.find({"active": True, "deleted": {"$ne": True}}, {"_id": 0}).to_list(300)
    return {"category": cat["name"], "capacity": cat["capacity"], "free": free, "start": start, "end": end,
            "within_hours": bk.within_hours(start, end, rules),
            "in_past": bk.to_local(start) < bk.club_now(rules.get("timezone", "Europe/Moscow")),
            "estimated_total": bk.estimate_total(cat["id"], max(1, quantity), duration_minutes, tariffs, start)}


@router.get("/day-load")
async def day_load(date: str, _=Depends(staff)):
    cats = await db.resource_categories.find({"active": True}, {"_id": 0}).sort("sort", 1).to_list(100)
    return await bk.day_load(date, cats)


@router.get("/floor")
async def hall_floor(at: str = "", _=Depends(staff)):
    """Hall planner: occupancy of every zone at a moment (default — club time now)."""
    rules = await settings_store.get("booking_rules")
    now = bk.fmt(bk.club_now(rules.get("timezone", "Europe/Moscow")))
    if at:
        try:
            at = bk.fmt(datetime.strptime(at[:16], bk.FMT))
        except ValueError:
            raise HTTPException(422, "Неверная дата или время")
    cats = await db.resource_categories.find({"active": True, "deleted": {"$ne": True}}, {"_id": 0}).sort("sort", 1).to_list(100)
    return {**await bk.floor(at or now, cats), "now": now}


@router.post("")
async def create_booking(body: BookingIn, member=Depends(staff)):
    cat = await _category(body.category_id)
    rules = await settings_store.get("booking_rules")
    tariffs = await db.tariffs.find({"active": True}, {"_id": 0}).to_list(300)
    if body.status not in ("pending", "confirmed"):
        raise HTTPException(422, "Недопустимый статус")
    try:
        start, end = bk.build_interval(body.date, body.start_time, body.duration_minutes)
        doc = await bk.create_reservation(category=cat, quantity=body.quantity, start=start, end=end, rules=rules,
                                          status=body.status, source="manual", note=body.note, tariffs=tariffs,
                                          customer={"name": body.customer_name, "contact": body.customer_contact})
    except ValueError:
        raise HTTPException(422, "Неверная дата или время")
    except LockBusy:
        raise HTTPException(409, "Категория сейчас бронируется другим запросом, повторите")
    except bk.BookingError as e:
        raise HTTPException(409, {"code": e.code, "message": e.message, "available": e.available})
    await audit("booking.created", f"Ручная бронь: {cat['name']} × {body.quantity}, {start.replace('T', ' ')}–{end[11:16]}",
                actor=actor_of(member), details={"reservation_id": doc["id"]})
    return clean(doc)


@router.patch("/{rid}")
async def set_status(rid: str, body: StatusIn, request: Request, member=Depends(staff)):
    if body.status not in bk.STATUSES:
        raise HTTPException(422, "Недопустимый статус")
    cur = await db.reservations.find_one({"id": rid}, {"_id": 0})
    if not cur:
        raise HTTPException(404, "Не найдено")
    if cur["status"] == "pending" and body.status in ("confirmed", "cancelled"):
        # staff decision on a request: same path as the Telegram buttons (receipt / cancellation to the client)
        from api.integrations_api import base_url
        from services.bookings import confirm
        changed, doc = await confirm.decide(rid, "confirm" if body.status == "confirmed" else "cancel",
                                            who=actor_of(member), base=base_url(request), via="panel")
        if not changed:
            raise HTTPException(409, "Бронь уже не ожидает подтверждения — обновите страницу")
        return clean(doc)
    if body.status in bk.ACTIVE_STATUSES and cur["status"] not in bk.ACTIVE_STATUSES:
        cat = await _category(cur["category_id"])
        try:
            async with __import__("core.locks", fromlist=["lease"]).lease(f"booking:{cat['id']}"):
                if await bk.availability(cat, cur["start_local"], cur["end_local"], exclude_id=rid) < cur["quantity"]:
                    raise HTTPException(409, "Недостаточно свободных мест, чтобы вернуть бронь")
                await db.reservations.update_one({"id": rid}, {"$set": {"status": body.status, "updated_at": now_utc()}})
        except LockBusy:
            raise HTTPException(409, "Повторите попытку")
    else:
        await db.reservations.update_one({"id": rid}, {"$set": {"status": body.status, "updated_at": now_utc()}})
    await audit("booking.status", f"Бронь {cur['category_name']} {cur['start_local'].replace('T', ' ')}: {cur['status']} → {body.status}",
                actor=actor_of(member), details={"reservation_id": rid})
    doc = await db.reservations.find_one({"id": rid}, {"_id": 0})
    if doc.get("tg_message_id"):
        from services.bookings import confirm
        await confirm.notify_staff(doc, "update")
    return clean(doc)


class BookingEditIn(BaseModel):
    category_id: str
    quantity: int = Field(ge=1)
    date: str
    start_time: str
    duration_minutes: int = Field(ge=15)
    customer_name: str = ""
    customer_contact: str = ""
    note: str = ""
    status: str = "confirmed"
    notify_client: bool = False


def _render(tpl: str, **kw) -> str:
    try:
        return (tpl or "").format(**kw)
    except (KeyError, IndexError, ValueError):
        return tpl or ""


@router.put("/{rid}")
async def edit_booking(rid: str, body: BookingEditIn, request: Request, member=Depends(staff)):
    """Full edit of a booking from the panel: time, category, seats, client, note, status."""
    from services.bookings import edit as bke
    from services.conversations import service as cs
    if body.status not in bk.STATUSES:
        raise HTTPException(422, "Недопустимый статус")
    cur = await db.reservations.find_one({"id": rid}, {"_id": 0})
    if not cur:
        raise HTTPException(404, "Бронь не найдена")
    cat = await _category(body.category_id)
    rules = await settings_store.get("booking_rules")
    tariffs = await db.tariffs.find({"active": True, "deleted": {"$ne": True}}, {"_id": 0}).to_list(300)
    decide = "confirm" if body.status == "confirmed" else "cancel" if body.status == "cancelled" else None
    decide = decide if cur["status"] == "pending" else None
    try:
        start, end = bk.build_interval(body.date, body.start_time, body.duration_minutes)
        doc, warnings = await bke.update_reservation(cur, category=cat, quantity=body.quantity, start=start, end=end, rules=rules,
                                                     status="pending" if decide else body.status, note=body.note, tariffs=tariffs,
                                                     customer={"name": body.customer_name, "contact": body.customer_contact})
    except ValueError:
        raise HTTPException(422, "Неверная дата или время")
    except LockBusy:
        raise HTTPException(409, "Категория сейчас бронируется другим запросом, повторите")
    except bk.BookingError as e:
        raise HTTPException(409, {"code": e.code, "message": e.message, "available": e.available})
    if decide:  # staff decided a request from the edit sheet: receipt / cancellation like the Telegram buttons
        from api.integrations_api import base_url
        from services.bookings import confirm
        _changed, doc = await confirm.decide(rid, decide, who=actor_of(member), base=base_url(request), via="panel")
        body.notify_client = False  # the decision message already went out
    changes = bke.describe_changes(cur, doc)
    if doc.get("tg_message_id") and not decide:
        from services.bookings import confirm
        await confirm.notify_staff(doc, "update")
    notified = None
    if body.notify_client and changes and doc.get("conversation_id"):
        conv = await db.conversations.find_one({"id": doc["conversation_id"]}, {"_id": 0})
        if not conv or (conv["channel"] == "instagram" and not cs.in_window(conv)):
            notified = "skipped_window"
        else:
            templates = await settings_store.get("templates")
            key = "booking_cancelled" if doc["status"] == "cancelled" else "booking_changed"
            text = _render(templates.get(key), category=doc["category_name"], quantity=doc["quantity"], date=doc["start_local"][:10],
                           start=doc["start_local"][11:16], end=doc["end_local"][11:16])
            await cs.queue_outbound(conv, text, sender="system", kind="booking_update", meta={"reservation_id": rid})
            notified = "sent"
    await audit("booking.edited", f"Бронь изменена: {cat['name']} {start.replace('T', ' ')}–{end[11:16]}"
                + (f" ({'; '.join(changes)})" if changes else " (без изменений)"),
                actor=actor_of(member), details={"reservation_id": rid, "changes": changes})
    return {**clean(doc), "warnings": warnings, "changes": changes, "notified": notified}


@router.post("/{rid}/remind")
async def remind_now(rid: str, member=Depends(staff)):
    """Send the booking reminder to the client right now (also if one was already sent)."""
    from services.bookings.reminders import send_due
    b = await db.reservations.find_one({"id": rid}, {"_id": 0})
    if not b:
        raise HTTPException(404, "Бронь не найдена")
    if not b.get("conversation_id"):
        raise HTTPException(409, "Бронь создана вручную без диалога — напоминание некуда отправить")
    await db.reservations.update_one({"id": rid}, {"$set": {"reminder_sent_at": None}})
    res = await send_due(force_ids=[rid])
    if not res.get("sent"):
        raise HTTPException(409, "Не удалось отправить: у Instagram закрыто 24-часовое окно переписки")
    await audit("booking.reminder", "Напоминание отправлено вручную", actor=actor_of(member), details={"reservation_id": rid})
    return res
