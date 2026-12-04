"""Editing an existing reservation from the panel (staff).

Hard rules (never broken): category exists, 1 <= quantity <= capacity, sane duration and
no overbooking (checked under the same per-category lease as creation, excluding the
reservation itself). Club rules that a manager may knowingly override (working hours,
lead time, too far ahead) come back as warnings instead of errors.
"""
from datetime import timedelta

from core.db import db
from core.locks import lease
from core.utils import now_utc
from services.bookings import service as bk


async def update_reservation(cur: dict, *, category: dict, quantity: int, start: str, end: str, rules: dict,
                             status: str, customer: dict, note: str, tariffs: list[dict]) -> tuple[dict, list[str]]:
    if quantity < 1:
        raise bk.BookingError("quantity", "Количество должно быть не меньше 1")
    if quantity > int(category.get("capacity", 0)):
        raise bk.BookingError("capacity", "Запрошено больше мест, чем есть в категории", int(category.get("capacity", 0)))
    dur = int((bk.to_local(end) - bk.to_local(start)).total_seconds() / 60)
    if dur < 15:
        raise bk.BookingError("duration_min", "Слишком короткая длительность")
    if dur > 24 * 60:
        raise bk.BookingError("duration_max", "Бронь не может быть длиннее суток")

    warnings: list[str] = []
    if not bk.within_hours(start, end, rules):
        warnings.append("Время выходит за часы работы клуба")
    now = bk.club_now(rules.get("timezone", "Europe/Moscow"))
    if bk.to_local(end) < now:
        warnings.append("Бронь уже в прошлом")
    if bk.to_local(start) > now + timedelta(days=int(rules.get("max_days_ahead", 30))):
        warnings.append("Дальше, чем разрешено правилами бронирования")
    if not category.get("active", True):
        warnings.append("Категория выключена")

    time_changed = start != cur["start_local"] or end != cur["end_local"]
    upd = {
        "category_id": category["id"], "category_name": category["name"], "quantity": quantity,
        "start_local": start, "end_local": end, "duration_minutes": dur, "status": status,
        "customer": {**(cur.get("customer") or {}), **customer}, "note": note,
        "estimated_total": bk.estimate_total(category["id"], quantity, dur, tariffs, start),
        "updated_at": now_utc(),
    }
    if time_changed:  # a new time means a new reminder and the old lateness no longer applies
        upd.update({"reminder_sent_at": None, "reminder_state": None, "late_eta": None})

    async with lease(f"booking:{category['id']}"):
        if status in bk.ACTIVE_STATUSES:
            free = await bk.availability(category, start, end, exclude_id=cur["id"])
            if quantity > free:
                raise bk.BookingError("unavailable", "Недостаточно свободных мест на это время", free)
        await db.reservations.update_one({"id": cur["id"]}, {"$set": upd})
    doc = await db.reservations.find_one({"id": cur["id"]}, {"_id": 0})
    return doc, warnings


def describe_changes(cur: dict, new: dict) -> list[str]:
    out = []
    if cur["category_id"] != new["category_id"]:
        out.append(f"категория: {cur['category_name']} → {new['category_name']}")
    if cur["quantity"] != new["quantity"]:
        out.append(f"мест: {cur['quantity']} → {new['quantity']}")
    if cur["start_local"] != new["start_local"] or cur["end_local"] != new["end_local"]:
        out.append(f"время: {cur['start_local'].replace('T', ' ')}–{cur['end_local'][11:16]} → "
                   f"{new['start_local'].replace('T', ' ')}–{new['end_local'][11:16]}")
    if cur["status"] != new["status"]:
        out.append(f"статус: {cur['status']} → {new['status']}")
    if (cur.get("customer") or {}) != (new.get("customer") or {}):
        out.append("данные клиента")
    if (cur.get("note") or "") != (new.get("note") or ""):
        out.append("комментарий")
    return out
