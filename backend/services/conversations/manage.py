"""Rule-driven actions on the client's own bookings + facts the system computes itself
(free seats, price quotes). The model only says WHAT the client wants; these handlers decide."""
from datetime import timedelta

from core.audit import audit
from core.db import db
from core.locks import LockBusy
from core.money import fmt_money
from core.utils import now_utc
from services.bookings import edit as bedit
from services.bookings import service as bk
from services.conversations.common import Outcome, render, ru_date
from tasks.queue import Retry

STATUS_RU = {"confirmed": "подтверждена", "pending": "ожидает подтверждения"}


def booking_line(b: dict, n: int | None = None) -> str:
    head = f"{n}) " if n else ""
    return (f"{head}{b['category_name']} × {b['quantity']}, {ru_date(b['start_local'][:10])} "
            f"{b['start_local'][11:16]}–{b['end_local'][11:16]} ({STATUS_RU.get(b['status'], b['status'])})")


def fmt_of(b: dict) -> dict:
    return dict(category=b["category_name"], quantity=b["quantity"], date=ru_date(b["start_local"][:10]),
                start=b["start_local"][11:16], end=b["end_local"][11:16])


def hours_txt(minutes: int) -> str:
    h = minutes / 60
    return f"{int(h)} ч" if h == int(h) else f"{str(round(h, 1)).replace('.', ',')} ч"


def pick(active: list[dict], ref: int | None, templates: dict) -> tuple[dict | None, Outcome | None]:
    if not active:
        return None, Outcome("reply", code="booking_none", text=render(templates.get("booking_none")))
    if ref and 1 <= ref <= len(active):
        return active[ref - 1], None
    if len(active) == 1:
        return active[0], None
    lst = "; ".join(booking_line(b, i + 1) for i, b in enumerate(active[:5]))
    return None, Outcome("clarify", code="booking_which", text=render(templates.get("booking_which"), bookings=lst))


def minutes_to_start(b: dict, now_local) -> float:
    return (bk.to_local(b["start_local"]) - now_local.replace(tzinfo=None)).total_seconds() / 60


# ------------------------------------------------------------------ info

def booking_info(active: list[dict], templates: dict) -> Outcome:
    if not active:
        return Outcome("reply", code="booking_none", text=render(templates.get("booking_none")))
    lst = "; ".join(booking_line(b, i + 1 if len(active) > 1 else None) for i, b in enumerate(active[:5]))
    return Outcome("reply", code="booking_info", text=render(templates.get("booking_info"), bookings=lst))


# ------------------------------------------------------------------ cancel

async def cancel(conv: dict, result, active: list[dict], brain: dict, templates: dict, now_local) -> Outcome:
    if not brain.get("client_cancel", True):
        return Outcome("handoff", code="cancel_disabled", reason="Клиент просит отменить бронь (отмена в чате выключена правилами)")
    b, alt = pick(active, result.booking_ref, templates)
    if alt:
        return alt
    left = minutes_to_start(b, now_local)
    if left <= 0:
        return Outcome("handoff", code="cancel_started", booking=b,
                       reason=f"Клиент просит отменить уже начавшуюся бронь: {booking_line(b)}")
    lim = int(brain.get("cancel_min_minutes_before", 0) or 0)
    if lim and left < lim:
        return Outcome("handoff", code="cancel_late", booking=b,
                       reason=f"Поздняя отмена (за {int(left)} мин, правило — не позже чем за {lim} мин): {booking_line(b)}")
    await db.reservations.update_one({"id": b["id"]}, {"$set": {"status": "cancelled", "cancel_reason": "client", "updated_at": now_utc()}})
    await db.conversations.update_one({"id": conv["id"]}, {"$set": {"booking_draft": {}, "offered": None}})
    await audit("booking.status", f"Бронь {b['category_name']} {b['start_local'].replace('T', ' ')}: отменена клиентом в чате",
                actor="ai", details={"reservation_id": b["id"], "conversation_id": conv["id"]})
    if b.get("tg_message_id"):
        from services.bookings import confirm
        rules_now = bk.fmt(now_local.replace(tzinfo=None))
        await db.reservations.update_one({"id": b["id"]}, {"$set": {"decided_at_local": rules_now}})
        await confirm.notify_staff(b, "update")
    return Outcome("booking", code="booking_cancelled_client", booking={**b, "status": "cancelled"},
                   text=render(templates.get("cancel_ok"), **fmt_of(b)))


# ------------------------------------------------------------------ modify (move / extend / seats / category)

async def modify(conv: dict, result, active: list[dict], categories: list[dict], tariffs: list[dict], rules: dict,
                 risk: dict, brain: dict, business: dict, templates: dict, now_local) -> Outcome:
    if not brain.get("client_modify", True):
        return Outcome("handoff", code="modify_disabled", reason="Клиент просит изменить бронь (изменение в чате выключено правилами)")
    b, alt = pick(active, result.booking_ref, templates)
    if alt:
        return alt
    ext = result.extracted
    cats = {c["id"]: c for c in categories}
    cat = cats.get(ext.category) or cats.get(b["category_id"])
    if not cat:
        return Outcome("handoff", code="modify_category", reason="Категория брони недоступна", booking=b)
    qty = ext.quantity or b["quantity"]
    cur_start, cur_end = bk.to_local(b["start_local"]), bk.to_local(b["end_local"])
    cur_dur = int((cur_end - cur_start).total_seconds() / 60)
    start = cur_start
    if ext.start_time or ext.date:
        date = ext.date or b["start_local"][:10]
        t = ext.start_time or b["start_local"][11:16]
        if not ext.date and t < "07:00" and b["start_local"][11:16] >= "12:00":
            date = (cur_start + timedelta(days=1)).strftime("%Y-%m-%d")  # «перенесите на 2 ночи» — the following night
        start = bk.to_local(f"{date}T{t}")
    if ext.extend_minutes:
        dur = cur_dur + ext.extend_minutes
    elif ext.end_time:
        end_c = bk.to_local(f"{start:%Y-%m-%d}T{ext.end_time}")
        if end_c <= start:
            end_c += timedelta(days=1)
        dur = int((end_c - start).total_seconds() / 60)
    elif ext.duration_minutes:
        dur = ext.duration_minutes
    else:
        dur = cur_dur  # a move keeps the length
    end = start + timedelta(minutes=dur)
    s, e = bk.fmt(start), bk.fmt(end)
    if (cat["id"], qty, s, e) == (b["category_id"], b["quantity"], b["start_local"], b["end_local"]):
        return Outcome("clarify", code="modify_nothing", text=render(templates.get("modify_nothing")))

    left = minutes_to_start(b, now_local)
    started = left <= 0
    if started and s != b["start_local"]:
        return Outcome("handoff", code="modify_started", booking=b, reason=f"Клиент просит перенести уже начавшуюся бронь: {booking_line(b)}")
    lim = int(brain.get("modify_min_minutes_before", 0) or 0)
    if lim and not started and left < lim:
        return Outcome("handoff", code="modify_late", booking=b,
                       reason=f"Изменение брони менее чем за {lim} мин до начала: {booking_line(b)}")
    # owner limits (same as for a new booking)
    if qty > int(risk.get("max_quantity", 99)) or dur > int(risk.get("max_duration_minutes", 10_000)):
        return Outcome("handoff", code="modify_risk", booking=b,
                       reason=f"Изменение брони выходит за лимиты: {cat['name']} × {qty}, {hours_txt(dur)} ({booking_line(b)})")
    fmt_new = dict(category=cat["name"], quantity=qty, date=ru_date(s[:10]), start=s[11:16], end=e[11:16])
    reason = None
    if dur < int(rules.get("min_duration_minutes", 60)):
        reason = f"минимальная длительность — {hours_txt(int(rules.get('min_duration_minutes', 60)))}"
    elif dur > int(rules.get("max_duration_minutes", 720)):
        reason = f"максимальная длительность — {hours_txt(int(rules.get('max_duration_minutes', 720)))}"
    elif s != b["start_local"] and start < now_local.replace(tzinfo=None) + timedelta(minutes=int(rules.get("min_lead_minutes", 0))):
        reason = "это время уже прошло или слишком близко"
    elif qty > int(cat.get("capacity", 0)):
        reason = f"в категории «{cat['name']}» всего {cat.get('capacity')} мест"
    elif not bk.within_hours(s, e, rules):
        fit = bk.fit_in_hours(s, rules)
        reason = f"клуб работает до {fit['close'][11:16]}" if fit else "это время вне часов работы клуба"
    if reason:
        return Outcome("clarify", code="modify_invalid", text=(
            f"Так изменить не получится: {reason}. Ваша бронь остаётся прежней: {booking_line(b)}. Подберём другой вариант?"))
    from services.bookings import confirm
    new_status = "pending" if confirm.staff_required(rules) else b["status"]  # a changed booking is confirmed by staff again
    try:
        doc, _warn = await bedit.update_reservation(b, category=cat, quantity=qty, start=s, end=e, rules=rules, status=new_status,
                                                    customer={}, note=b.get("note") or "", tariffs=tariffs)
    except LockBusy:
        raise Retry(1.5)
    except bk.BookingError as err:
        if err.code in ("unavailable", "capacity"):
            free = err.available if err.available is not None else 0
            alts = await bk.find_alternatives(cat, qty, s, e, rules, categories)
            extra = (" Свободно в другое время: " + ", ".join(alts["times"]) + ".") if alts.get("times") else ""
            return Outcome("clarify", code="modify_unavailable", text=render(templates.get("modify_unavailable"), free=free,
                                                                         alternatives=extra, **fmt_of(b)))
        return Outcome("clarify", code="modify_invalid", text=f"Так изменить не получится: {err.message.lower()}. Ваша бронь остаётся прежней.")
    changes = bedit.describe_changes(b, doc)
    await audit("booking.updated", f"Клиент изменил бронь в чате: {', '.join(changes)}", actor="ai",
                details={"reservation_id": b["id"], "conversation_id": conv["id"], "changes": changes})
    total = f" Ориентировочная стоимость: {fmt_money(doc['estimated_total'], business)}." if doc.get("estimated_total") else ""
    text = render(templates.get("modify_ok"), total_line=total, **fmt_new)
    if doc.get("status") == "pending":
        await db.reservations.update_one({"id": doc["id"]}, {"$unset": {"receipt_token": "", "receipt_sent": "", "decided_by": ""}})
        last = await db.messages.find_one({"conversation_id": conv["id"], "direction": "in"}, {"_id": 0, "text": 1}, sort=[("created_at", -1)])
        await confirm.notify_staff(doc, "changed", (last or {}).get("text") or "")
        text += " Администратор подтвердит изменения, и мы пришлём новый чек."
    return Outcome("booking", code="booking_modified", booking=doc, text=text)


# ------------------------------------------------------------------ availability (counted by the system)

async def availability(conv: dict, result, draft: dict, categories: list[dict], rules: dict, brain: dict,
                       templates: dict, now_local) -> Outcome | None:
    if not brain.get("availability_answers", True) or not categories:
        return None
    ext = result.extracted
    now = now_local.replace(tzinfo=None, second=0, microsecond=0)
    date = ext.date or draft.get("date")
    t = ext.start_time or draft.get("start_time")
    if date and t:
        start = bk.to_local(f"{date}T{t}")
    elif t:
        start = bk.to_local(f"{now:%Y-%m-%d}T{t}")
        if start < now - timedelta(hours=1):
            start += timedelta(days=1)
    elif date and date != f"{now:%Y-%m-%d}":
        h = bk.hours_for(date, rules)
        start = bk.to_local(h[0]) if h else bk.to_local(f"{date}T12:00")
    else:
        start = now
    start = max(start, now)
    dur = ext.duration_minutes or draft.get("duration_minutes") or 60
    s, e = bk.fmt(start), bk.fmt(start + timedelta(minutes=int(dur)))
    when = ("Сейчас" if start - now < timedelta(minutes=15) else f"{ru_date(s[:10])} с {s[11:16]}") + f" на {hours_txt(int(dur))}"
    if not bk.within_hours(s, e, rules):
        from services.ai.prompt import hours_text
        fit = bk.fit_in_hours(s, rules)
        if not fit or fit["minutes"] < 30:
            return Outcome("reply", code="availability_closed", text=render(templates.get("availability_closed"), when=when, hours=hours_text(rules)))
        e = fit["close"]
    cat_id = ext.category or draft.get("category")
    pool = [c for c in categories if c["id"] == cat_id] or categories
    parts = []
    for c in pool:
        free = await bk.availability(c, s, e)
        parts.append(f"{c['name']} — {free} из {c.get('capacity')}")
    keep = {k: v for k, v in {"category": cat_id if len(pool) == 1 else None, "date": s[:10], "start_time": s[11:16]}.items() if v}
    await db.conversations.update_one({"id": conv["id"]}, {"$set": {"booking_draft": {**draft, **keep}}})
    return Outcome("reply", code="availability", text=render(templates.get("availability"), when=when, free="; ".join(parts)))


# ------------------------------------------------------------------ price quote (calculated by tariffs)

def price_quote(result, draft: dict, categories: list[dict], tariffs: list[dict], business: dict, brain: dict,
                templates: dict) -> Outcome | None:
    if not brain.get("price_quotes", True):
        return None
    ext = result.extracted
    cats = {c["id"]: c for c in categories}
    cat = cats.get(ext.category or draft.get("category"))
    dur = ext.duration_minutes or draft.get("duration_minutes")
    qty = ext.quantity or draft.get("quantity") or 1
    if not cat or not dur:
        return None  # not enough to calculate — the model answers from the tariff list (guarded)
    date = ext.date or draft.get("date")
    stime = ext.start_time or draft.get("start_time")
    start = f"{date}T{stime}" if date and stime else None
    total = bk.estimate_total(cat["id"], int(qty), int(dur), tariffs, start)
    if not total:
        return None
    return Outcome("reply", code="price_quote", text=render(templates.get("price_quote"), category=cat["name"], quantity=qty,
                                                            hours=hours_txt(int(dur)), total=fmt_money(total, business)))
