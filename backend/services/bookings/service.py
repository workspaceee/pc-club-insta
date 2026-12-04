"""Bookings by resource category and capacity (never by physical device).

Availability = category capacity - peak concurrent usage inside the requested
interval. Creation runs inside a per-category lease lock so two simultaneous
requests for the last seats cannot both succeed (PostgreSQL version: a single
transaction with SELECT ... FOR UPDATE on the category row).
All times are club-local wall-clock strings "YYYY-MM-DDTHH:MM" (fixed width,
so lexicographic comparison == chronological).
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from core.db import db
from core.locks import lease
from core.utils import new_id, now_utc

FMT = "%Y-%m-%dT%H:%M"
ACTIVE_STATUSES = ["pending", "confirmed"]
STATUSES = ["pending", "confirmed", "cancelled", "completed"]
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def to_local(dt_str: str) -> datetime:
    return datetime.strptime(dt_str, FMT)


def fmt(dt: datetime) -> str:
    return dt.strftime(FMT)


def club_now(tz: str) -> datetime:
    try:
        z = ZoneInfo(tz)
    except Exception:
        z = ZoneInfo("Europe/Moscow")
    return datetime.now(z).replace(tzinfo=None, second=0, microsecond=0)


def build_interval(date: str, start_time: str, duration_minutes: int) -> tuple[str, str]:
    start = datetime.strptime(f"{date}T{start_time}", FMT)
    end = start + timedelta(minutes=int(duration_minutes))
    return fmt(start), fmt(end)


def peak_usage(reservations: list[dict], start: str, end: str) -> int:
    events = []
    for r in reservations:
        s = max(r["start_local"], start)
        e = min(r["end_local"], end)
        if s < e:
            events.append((s, 1, r["quantity"]))
            events.append((e, 0, -r["quantity"]))
    events.sort(key=lambda x: (x[0], x[1]))  # ends (0) before starts (1) at same instant
    cur = peak = 0
    for _, _, q in events:
        cur += q
        peak = max(peak, cur)
    return peak


async def overlapping(category_id: str, start: str, end: str, exclude_id: str | None = None) -> list[dict]:
    q = {"category_id": category_id, "status": {"$in": ACTIVE_STATUSES},
         "start_local": {"$lt": end}, "end_local": {"$gt": start}}
    if exclude_id:
        q["id"] = {"$ne": exclude_id}
    return await db.reservations.find(q, {"_id": 0}).to_list(2000)


async def availability(category: dict, start: str, end: str, exclude_id: str | None = None) -> int:
    used = peak_usage(await overlapping(category["id"], start, end, exclude_id), start, end)
    return max(0, int(category.get("capacity", 0)) - used)


def hours_for(date: str, rules: dict) -> tuple[str, str] | None:
    """Opening interval (local strings) for a calendar date, or None if closed."""
    if rules.get("open_24_7"):
        return f"{date}T00:00", fmt(datetime.strptime(date, "%Y-%m-%d") + timedelta(days=1))
    day = WEEKDAYS[datetime.strptime(date, "%Y-%m-%d").weekday()]
    h = (rules.get("working_hours") or {}).get(day) or {}
    if h.get("closed") or not h.get("open") or not h.get("close"):
        return None
    open_dt = datetime.strptime(f"{date}T{h['open']}", FMT)
    close_dt = datetime.strptime(f"{date}T{h['close']}", FMT)
    if close_dt <= open_dt:
        close_dt += timedelta(days=1)
    return fmt(open_dt), fmt(close_dt)


def within_hours(start: str, end: str, rules: dict) -> bool:
    d = to_local(start)
    for date in (d.date(), (d - timedelta(days=1)).date()):  # overnight shift from the previous day
        iv = hours_for(date.isoformat(), rules)
        if iv and iv[0] <= start and end <= iv[1]:
            return True
    return False


def fit_in_hours(start: str, rules: dict) -> dict | None:
    """If `start` is inside an opening interval, return its closing time and the minutes left until close."""
    d = to_local(start)
    for date in (d.date(), (d - timedelta(days=1)).date()):
        iv = hours_for(date.isoformat(), rules)
        if iv and iv[0] <= start < iv[1]:
            mins = int((datetime.strptime(iv[1], FMT) - datetime.strptime(start, FMT)).total_seconds() // 60)
            return {"close": iv[1], "minutes": mins}
    return None


def _hm(v: str | None) -> int | None:
    try:
        h, m = str(v or "").strip().split(":")
        return (int(h) % 24) * 60 + int(m)
    except ValueError:
        return None


def tariff_window(t: dict) -> tuple[int, int] | None:
    """(from, to) minutes of the day when a tariff applies; None = any time. to <= from wraps past midnight."""
    a, b = _hm(t.get("time_from")), _hm(t.get("time_to"))
    if a is None or b is None or a == b:
        return None
    return a, b


def _in_window(minute: int, win: tuple[int, int] | None) -> bool:
    if win is None:
        return True
    a, b = win
    m = minute % 1440
    return a <= m < b if a < b else (m >= a or m < b)


def _session_in_window(start_min: int, duration: int, win: tuple[int, int] | None) -> bool:
    """The whole session [start, start+duration) lies inside one occurrence of the window."""
    if win is None:
        return True
    a, b = win
    length = (b - a) % 1440 or 1440
    offset = (start_min - a) % 1440
    return offset + duration <= length


PACKAGE_EXTRA_MAX = 180  # a package may give more time than asked ("3+1"): pay the package for 3 h, get 4 h


def estimate_total(category_id: str, quantity: int, duration_minutes: int, tariffs: list[dict],
                   start: str | None = None) -> float | None:
    """Cheapest of: hourly rates by time of day × duration, or a package that covers the duration
    (and, if limited to hours like 15:00–06:00, fits into them). Estimate only.
    Without a start time, time-limited tariffs are skipped (the price depends on the hour)."""
    mine = [t for t in tariffs if t.get("active", True) and t.get("category_id") == category_id]
    dur = int(duration_minutes or 0)
    if dur <= 0:
        return None
    start_min = None
    if start:
        try:
            s = to_local(start)
            start_min = s.hour * 60 + s.minute
        except ValueError:
            start_min = None
    options: list[float] = []
    hourly = [t for t in mine if t.get("unit") == "hour"]
    if hourly:
        if start_min is None:
            plain = [t for t in hourly if tariff_window(t) is None]
            options += [float(t.get("price") or 0) * quantity * dur / 60 for t in plain]
        else:
            total, ok, step = 0.0, True, 5
            for off in range(0, dur, step):
                chunk = min(step, dur - off)
                rates = [float(t.get("price") or 0) for t in hourly if _in_window(start_min + off, tariff_window(t))]
                if not rates:
                    ok = False
                    break
                total += min(rates) * chunk / 60
            if ok:
                options.append(total * quantity)
    for t in mine:
        if t.get("unit") != "package" or not t.get("duration_minutes"):
            continue
        pd = int(t["duration_minutes"])
        if not (dur <= pd <= dur + PACKAGE_EXTRA_MAX):
            continue
        win = tariff_window(t)
        if win is not None and (start_min is None or not _session_in_window(start_min, dur, win)):
            continue  # the asked time must fit the package hours (e.g. 15:00–06:00)
        options.append(float(t.get("price") or 0) * quantity)
    return round(min(options), 2) if options else None


class BookingError(Exception):
    def __init__(self, code: str, message: str, available: int | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.available = available


async def validate_request(category: dict, quantity: int, start: str, end: str, rules: dict) -> None:
    if not category or not category.get("active", True):
        raise BookingError("category", "Категория недоступна")
    if quantity < 1:
        raise BookingError("quantity", "Количество должно быть не меньше 1")
    if quantity > int(category.get("capacity", 0)):
        raise BookingError("capacity", "Запрошено больше мест, чем есть в категории", int(category.get("capacity", 0)))
    dur = (to_local(end) - to_local(start)).total_seconds() / 60
    if dur < int(rules.get("min_duration_minutes", 60)):
        raise BookingError("duration_min", "Слишком короткая длительность")
    if dur > int(rules.get("max_duration_minutes", 720)):
        raise BookingError("duration_max", "Слишком долгая длительность")
    now = club_now(rules.get("timezone", "Europe/Moscow"))
    if to_local(start) < now + timedelta(minutes=int(rules.get("min_lead_minutes", 0))):
        raise BookingError("past", "Время уже прошло или слишком близко")
    if to_local(start) > now + timedelta(days=int(rules.get("max_days_ahead", 30))):
        raise BookingError("too_far", "Слишком далеко вперёд")
    if not within_hours(start, end, rules):
        raise BookingError("hours", "Вне часов работы клуба")


def booking_code(rid: str) -> str:
    """Short human booking number from the id, e.g. "B-7K2Q9X" (no 0/O/1/I to avoid confusion)."""
    import hashlib
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    n = int(hashlib.sha256(rid.encode()).hexdigest(), 16)
    out = ""
    for _ in range(6):
        n, r = divmod(n, len(alphabet))
        out += alphabet[r]
    return f"B-{out}"


async def create_reservation(*, category: dict, quantity: int, start: str, end: str, rules: dict,
                             status: str = "confirmed", customer: dict | None = None,
                             conversation_id: str | None = None, source: str = "ai",
                             note: str = "", tariffs: list[dict] | None = None,
                             idempotency_key: str | None = None) -> dict:
    """Check capacity and write the reservation as one protected operation."""
    await validate_request(category, quantity, start, end, rules)
    async with lease(f"booking:{category['id']}"):
        if idempotency_key:
            existing = await db.reservations.find_one({"idempotency_key": idempotency_key}, {"_id": 0})
            if existing:
                return existing
        free = await availability(category, start, end)
        if quantity > free:
            raise BookingError("unavailable", "Недостаточно свободных мест", free)
        dur = int((to_local(end) - to_local(start)).total_seconds() / 60)
        rid = new_id()
        doc = {
            "id": rid, "code": booking_code(rid), "category_id": category["id"], "category_name": category["name"],
            "quantity": quantity, "start_local": start, "end_local": end, "duration_minutes": dur,
            "status": status, "source": source, "conversation_id": conversation_id,
            "customer": customer or {}, "note": note,
            "estimated_total": estimate_total(category["id"], quantity, dur, tariffs or [], start),
            "idempotency_key": idempotency_key, "created_at": now_utc(), "updated_at": now_utc(),
        }
        await db.reservations.insert_one(doc)
        doc.pop("_id", None)
        return doc


async def find_alternatives(category: dict, quantity: int, start: str, end: str, rules: dict,
                            categories: list[dict], max_items: int = 3) -> dict:
    """Actual free quantity, nearby start times for the same category, other categories."""
    free_now = await availability(category, start, end)
    dur = to_local(end) - to_local(start)
    step = timedelta(minutes=int(rules.get("slot_step_minutes", 30)))
    times = []
    s0 = to_local(start)
    now = club_now(rules.get("timezone", "Europe/Moscow"))
    offsets = []
    for i in range(1, 9):
        offsets += [i, -i]
    for i in offsets:
        s = s0 + step * i
        if s < now:
            continue
        ss, ee = fmt(s), fmt(s + dur)
        if not within_hours(ss, ee, rules):
            continue
        if await availability(category, ss, ee) >= quantity:
            times.append(ss[11:16] if ss[:10] == start[:10] else ss.replace("T", " "))
        if len(times) >= max_items:
            break
    others = []
    for c in categories:
        if c["id"] == category["id"] or not c.get("active", True):
            continue
        f = await availability(c, start, end)
        if f >= quantity:
            others.append({"name": c["name"], "free": f})
    return {"free_now": free_now, "times": sorted(times), "categories": others[:max_items]}


async def day_load(date: str, categories: list[dict], step_minutes: int = 60) -> list[dict]:
    """Per-category hourly occupancy for the bookings timeline / heatmap."""
    out = []
    start_day = datetime.strptime(date, "%Y-%m-%d")
    for c in categories:
        cells = []
        rs = await overlapping(c["id"], fmt(start_day), fmt(start_day + timedelta(days=1)))
        for h in range(0, 24 * 60, step_minutes):
            s = fmt(start_day + timedelta(minutes=h))
            e = fmt(start_day + timedelta(minutes=h + step_minutes))
            cells.append({"time": s[11:16], "used": peak_usage(rs, s, e)})
        out.append({"category_id": c["id"], "name": c["name"], "capacity": c.get("capacity", 0), "cells": cells})
    return out


async def floor(at: str, categories: list[dict], soon_minutes: int = 120) -> dict:
    """Hall planner: who sits where right now (or at `at`, local "YYYY-MM-DDTHH:MM").
    Pending bookings hold seats exactly like confirmed ones (two clients can never get the same seat)."""
    at_dt = datetime.strptime(at, FMT)
    soon = fmt(at_dt + timedelta(minutes=soon_minutes))
    out, tot_cap, tot_used = [], 0, 0
    for c in categories:
        cap = int(c.get("capacity", 0) or 0)
        live = await db.reservations.find({"category_id": c["id"], "status": {"$in": ACTIVE_STATUSES},
                                           "start_local": {"$lte": at}, "end_local": {"$gt": at}}, {"_id": 0}).sort("start_local", 1).to_list(500)
        nxt = await db.reservations.find({"category_id": c["id"], "status": {"$in": ACTIVE_STATUSES},
                                          "start_local": {"$gt": at, "$lt": soon}}, {"_id": 0}).sort("start_local", 1).to_list(50)
        confirmed = sum(int(b["quantity"]) for b in live if b["status"] == "confirmed")
        pending = sum(int(b["quantity"]) for b in live if b["status"] == "pending")
        used = confirmed + pending
        frees = sorted({b["end_local"] for b in live})

        def brief(b):
            cust = b.get("customer") or {}
            return {"id": b["id"], "status": b["status"], "quantity": b["quantity"], "start": b["start_local"], "end": b["end_local"],
                    "who": (cust.get("username") and f"@{cust['username']}") or cust.get("name") or "", "code": b.get("code") or "",
                    "late_eta": b.get("late_eta")}
        out.append({"category_id": c["id"], "name": c["name"], "kind": c.get("kind", "pc"), "capacity": cap,
                    "confirmed": confirmed, "pending": pending, "used": min(used, cap) if cap else used,
                    "free": max(0, cap - used), "overbooked": max(0, used - cap),
                    "bookings": [brief(b) for b in live], "next": [brief(b) for b in nxt],
                    "frees_at": frees[0] if frees else None})
        tot_cap += cap
        tot_used += min(used, cap) if cap else used
    return {"at": at, "categories": out, "capacity": tot_cap, "used": tot_used}
