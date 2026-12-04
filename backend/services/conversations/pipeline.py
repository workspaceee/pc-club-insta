"""Message processing (spec §5.3):
manual-mode check -> intent/extraction by the model -> relevant data -> risk
checks -> exactly one outcome: reply / clarify / backend action / handoff ->
everything (input, model output, decision, reply) is stored in ai_runs.
"""
import logging
from datetime import timezone
import time

from core.db import db
from core.locks import LockBusy
from core.money import fmt_money
from core.utils import new_id, now_utc
from services import settings_store
from services.ai import brain, llm, prompt
from services.ai.contract import AIResult, parse_result
from services.bookings import service as bk
from services.conversations import manage
from services.conversations import service as cs
from services.knowledge import rag
from tasks.queue import Retry

log = logging.getLogger("pipeline")
FIELDS = ["category", "quantity", "date", "start_time", "duration_minutes"]
from services.conversations.common import RU_MONTHS, Outcome, render, ru_date  # noqa: F401  (re-exported)


async def _call_model(ai: dict, system: str, user: str) -> tuple[AIResult | None, str, str]:
    from services.ai import health
    raw, err = "", ""
    for _ in range(2):
        try:
            raw = await llm.complete(ai["llm"], system, user)
            await health.record_ok()
            return parse_result(raw), raw, ""
        except llm.LLMError as exc:
            err = str(exc)
            log.warning("LLM error (%s): %s", exc.kind, exc.detail or err)
            await health.record_error(exc.kind, err)
            break
        except Exception as exc:  # malformed JSON -> one more try
            err = f"Некорректный ответ модели: {llm.redact(str(exc))[:200]}"
    return None, raw, err


async def decide(conv: dict, texts: list[str], dedupe: str) -> tuple[Outcome, dict]:
    ai = await settings_store.get("ai")
    business = await settings_store.get("business")
    rules = await settings_store.get("booking_rules")
    risk = await settings_store.get("risk")
    templates = await settings_store.get("templates")
    brain_cfg = await settings_store.get("brain")
    hand_on = risk.get("handoff_on", {})
    joined = "\n".join(texts)
    low = joined.lower()
    trace: dict = {"texts": texts}

    for kw in [*risk.get("forced_keywords", []), *risk.get("forced_topics", [])]:
        if kw and kw.lower() in low:
            return Outcome("handoff", reason=f"Тема требует участия человека: «{kw}»", code="forced_topic"), trace

    categories = await db.resource_categories.find({"active": True}, {"_id": 0}).sort("sort", 1).to_list(100)
    tariffs = await db.tariffs.find({"active": True}, {"_id": 0}).sort("sort", 1).to_list(300)
    history = await db.messages.find({"conversation_id": conv["id"], "processing": {"$ne": "pending"}},
                                     {"_id": 0, "direction": 1, "text": 1, "sender": 1, "kind": 1}).sort("created_at", -1).to_list(int(ai.get("history_messages", 14)))
    history.reverse()
    kb = await rag.search(joined + " " + " ".join(m.get("text") or "" for m in history[-2:] if m["direction"] == "in"),
                          k=int(ai.get("knowledge_top_k", 5)))
    now_local = bk.club_now(rules.get("timezone", "Europe/Moscow"))
    draft = {k: v for k, v in (conv.get("booking_draft") or {}).items() if v is not None}
    active = await db.reservations.find({"conversation_id": conv["id"], "status": {"$in": list(bk.ACTIVE_STATUSES)},
                                         "end_local": {"$gt": bk.fmt(now_local)}}, {"_id": 0}).sort("created_at", -1).to_list(10)
    pre = brain.pre_rules(texts, history, conv, active, brain_cfg, templates, render, ru_date)
    if pre:
        trace["rule"] = pre.code
        return pre, trace
    from services.ai import language
    system = prompt.build_system(ai, business, rules, brain_cfg)
    user = prompt.build_user(business=business, rules=rules, categories=categories, tariffs=tariffs, knowledge=kb,
                             history=history, draft=draft, offered=conv.get("offered"), now_local=now_local, new_messages=texts,
                             active_bookings=active, language_pref=conv.get("lang_pref") or "",
                             language_hint=language.prompt_hint(ai, conv))
    t0 = time.time()
    result, raw, err = await _call_model(ai, system, user)
    trace.update({"model": ai["llm"].get("model"), "provider": ai["llm"].get("provider"), "latency_ms": int((time.time() - t0) * 1000),
                  "raw": raw[:4000], "knowledge": [{"item_id": k["item_id"], "title": k["title"], "score": k["score"]} for k in kb],
                  "error": err})
    if result is None:
        if hand_on.get("api_error", True):
            return Outcome("handoff", reason=f"AI не ответил: {err}", code="ai_error"), trace
        return Outcome("skip", reason=err, code="ai_error"), trace
    trace["result"] = result.model_dump()
    trace["language"] = {k: conv.get(k) for k in ("client_lang", "reply_lang", "lang_pref")}
    await language.remember_model_language(conv, result.reply_language, result.language_request)
    threshold = float(risk.get("confidence_threshold", 0.7))
    clar = int(conv.get("clarify_count", 0))
    max_clar = int(risk.get("max_clarifications", 3))

    if result.intent == "complaint" and hand_on.get("complaint", True):
        return Outcome("handoff", reason=result.handoff_reason or "Жалоба или конфликт", code="complaint"), trace
    if result.intent == "human_request" and hand_on.get("human_request", True):
        return Outcome("handoff", reason="Клиент просит сотрудника", code="human_request"), trace

    if result.intent == "late" or result.action == "late_notice":
        return await _late(conv, result, active, rules, templates, tariffs, now_local), trace

    routed = await _route_rules(conv, result, texts, history, draft, active, categories, tariffs, rules, risk, brain_cfg,
                                business, templates, now_local, hand_on)
    if routed:
        return await _with_side(routed, result, tariffs, business, history, brain_cfg), trace

    ext = result.extracted.model_dump()
    booking_mode = result.intent == "booking" or result.action in ("check_availability", "create_booking") or \
        (draft and any(ext.get(f) is not None for f in FIELDS))
    if booking_mode:
        out = await _booking(conv, result, draft, ext, categories, tariffs, rules, risk, templates, business,
                             clar, max_clar, hand_on, dedupe, active)
        if out.kind == "clarify" and not out.code:  # the model's own clarification text
            blocked = brain.guard(out.text, tariffs=tariffs, business=business, history=history, brain=brain_cfg)
            if blocked:
                return blocked, trace
        return await _with_side(out, result, tariffs, business, history, brain_cfg), trace

    if result.action == "handoff" or result.handoff_required:
        if hand_on.get("unknown", True):
            return Outcome("handoff", reason=result.handoff_reason or "Нет подтверждённой информации", code="unknown"), trace
    if result.confidence < threshold:
        if result.action == "ask_clarification" and clar < max_clar and result.reply_draft:
            return _guarded(Outcome("clarify", text=result.reply_draft, code="low_confidence"), tariffs, business, history, brain_cfg), trace
        return Outcome("handoff", reason=f"Низкая уверенность ({result.confidence:.2f} < {threshold:.2f})", code="low_confidence"), trace
    if result.intent == "business_question" and (not result.answer_found or not result.sources) and hand_on.get("unknown", True):
        return Outcome("handoff", reason=result.handoff_reason or "Нет подтверждённого ответа в базе", code="unknown"), trace
    if result.action == "ask_clarification" and result.reply_draft:
        if clar >= max_clar and hand_on.get("ambiguous", True):
            return Outcome("handoff", reason="Запрос остаётся неясным после уточнений", code="ambiguous"), trace
        return _guarded(Outcome("clarify", text=result.reply_draft), tariffs, business, history, brain_cfg), trace
    if not result.reply_draft.strip():
        return Outcome("handoff", reason="Модель не сформировала ответ", code="empty"), trace
    return _guarded(Outcome("reply", text=result.reply_draft.strip()), tariffs, business, history, brain_cfg), trace


def _guarded(out: Outcome, tariffs, business, history, brain_cfg) -> Outcome:
    return brain.guard(out.text, tariffs=tariffs, business=business, history=history, brain=brain_cfg) or out


async def _with_side(out: Outcome, result, tariffs, business, history, brain_cfg) -> Outcome:
    """A booking/system answer + the model's short answer to an extra question from the same message."""
    side = (result.side_answer or "").strip()
    if not side or out.kind == "handoff" or not brain_cfg.get("side_answers", True) or not result.answer_found:
        return out
    if brain.guard(side, tariffs=tariffs, business=business, history=[], brain=brain_cfg):
        return out  # an unverifiable extra answer is simply dropped; the main answer still goes out
    out.text = f"{out.text} {side}".strip()
    return out


async def _route_rules(conv, result, texts, history, draft, active, categories, tariffs, rules, risk, brain_cfg,
                       business, templates, now_local, hand_on) -> Outcome | None:
    """Situations decided by the rules brain, not by the model's text."""
    act, intent = result.action, result.intent
    if intent == "abuse":
        n = int(conv.get("abuse_count", 0)) + 1
        await db.conversations.update_one({"id": conv["id"]}, {"$set": {"abuse_count": n}})
        limit = int(brain_cfg.get("abuse_handoff_after", 2) or 0)
        if limit and n >= limit:
            return Outcome("handoff", code="abuse", reason=f"Клиент грубит ({n}-й раз) — нужен сотрудник")
        return Outcome("reply", code="abuse", text=render(templates.get("abuse")))
    if act == "cancel_booking":
        return await manage.cancel(conv, result, active, brain_cfg, templates, now_local)
    if act == "modify_booking":
        return await manage.modify(conv, result, active, categories, tariffs, rules, risk, brain_cfg, business, templates, now_local)
    if act == "booking_info" and brain_cfg.get("answer_booking_info", True):
        return manage.booking_info(active, templates)
    if act == "availability_info" or (intent == "availability" and act not in ("create_booking", "ask_clarification", "handoff")):
        out = await manage.availability(conv, result, draft, categories, rules, brain_cfg, templates, now_local)
        if out:
            return out
    if act == "price_quote" or intent == "price":
        out = manage.price_quote(result, draft, categories, tariffs, business, brain_cfg, templates)
        if out:
            return out
    if (act == "close" or intent == "thanks") and brain_cfg.get("thanks_replies", True) and act != "create_booking":
        return brain.thanks_outcome(active, templates, render, ru_date)
    if intent == "offtopic" and brain_cfg.get("offtopic_reply", True):
        return Outcome("reply", code="offtopic", text=render(templates.get("offtopic")))
    return None


async def _booking(conv, result, draft, ext, categories, tariffs, rules, risk, templates, business,
                   clar, max_clar, hand_on, dedupe, active=None) -> Outcome:
    cat_ids = {c["id"]: c for c in categories}
    merged = dict(draft)
    for f in FIELDS + ["customer_name", "customer_phone"]:
        if ext.get(f) is not None:
            merged[f] = ext[f]
    if merged.get("category") not in cat_ids:
        merged.pop("category", None)
    if result.existing_booking:
        merged["existing_booking"] = result.existing_booking
    # Progress (a new or corrected booking field) resets the "unclear after N clarifications" counter:
    # a client who keeps answering is not ambiguous, they are just giving details piece by piece.
    progress = any(merged.get(f) is not None and merged.get(f) != draft.get(f) for f in FIELDS)
    upd = {"booking_draft": merged}
    if progress:
        clar = 0
        upd["clarify_count"] = 0
    await db.conversations.update_one({"id": conv["id"]}, {"$set": upd})
    if merged.get("quantity") and int(merged["quantity"]) > int(risk.get("max_quantity", 999)):
        # a big company is handed over at once — no need to ask the remaining details first
        return Outcome("handoff", reason=f"Крупная бронь: {merged['quantity']} мест (лимит {risk.get('max_quantity')})", code="limit_quantity")
    missing = [f for f in FIELDS if merged.get(f) in (None, "")]
    if missing:
        if clar >= max_clar and hand_on.get("ambiguous", True):
            return Outcome("handoff", reason="Параметры брони остаются неясными после уточнений", code="ambiguous")
        if result.action == "ask_clarification" and result.reply_draft.strip():
            text = result.reply_draft.strip()
        else:
            names = " или ".join(c["name"] for c in categories)
            text = render(templates.get(f"clarify_{'time' if missing[0] == 'start_time' else 'duration' if missing[0] == 'duration_minutes' else missing[0]}"), categories=names)
        return Outcome("clarify", text=text, code="booking_missing:" + ",".join(missing))

    cat = cat_ids[merged["category"]]
    qty, dur = int(merged["quantity"]), int(merged["duration_minutes"])
    total = bk.estimate_total(cat["id"], qty, dur, tariffs, f"{merged.get('date')}T{merged.get('start_time')}")
    if qty > int(risk.get("max_quantity", 999)):
        return Outcome("handoff", reason=f"Крупная бронь: {qty} мест (лимит {risk.get('max_quantity')})", code="limit_quantity")
    if dur > int(risk.get("max_duration_minutes", 99999)):
        return Outcome("handoff", reason=f"Длительная бронь: {dur} мин (лимит {risk.get('max_duration_minutes')})", code="limit_duration")
    if total is not None and total > float(risk.get("max_total", 1e12)):
        return Outcome("handoff", reason=f"Сумма брони {total:g} превышает лимит {risk.get('max_total')}", code="limit_total")
    try:
        start, end = bk.build_interval(merged["date"], merged["start_time"], dur)
    except ValueError:
        merged.pop("date", None)
        await db.conversations.update_one({"id": conv["id"]}, {"$set": {"booking_draft": merged}})
        return Outcome("clarify", text=render(templates.get("clarify_date")), code="bad_date")
    cust = dict(conv.get("customer") or {})
    if merged.get("customer_name"):
        cust["name"] = merged["customer_name"]
    if merged.get("customer_phone"):
        cust["contact"] = merged["customer_phone"]
    # Idempotency per conversation + slot: a follow-up "да, подтверждаю" must not create a second identical booking
    same = await db.reservations.find_one({"conversation_id": conv["id"], "category_id": cat["id"], "start_local": start,
                                           "end_local": end, "quantity": qty, "status": {"$in": list(bk.ACTIVE_STATUSES)}}, {"_id": 0})
    if same:
        await db.conversations.update_one({"id": conv["id"]}, {"$set": {"booking_draft": {}, "offered": None}})
        state = "подтверждена" if same["status"] == "confirmed" else "ожидает подтверждения администратора"
        return Outcome("reply", text=f"Эта бронь уже оформлена и {state}: {cat['name']} × {qty}, {ru_date(merged['date'])} "
                                     f"с {start[11:16]} до {end[11:16]}. Если нужно что-то изменить — напишите.", code="booking_exists")
    others = [b for b in (active or []) if b["id"] != (same or {}).get("id")]
    choice = merged.get("existing_booking")
    if others and choice not in ("replace", "add"):
        old_txt = "; ".join(f"{b['category_name']} × {b['quantity']}, {b['start_local'][11:16]}–{b['end_local'][11:16]} ({ru_date(b['start_local'][:10])})" for b in others[:2])
        return Outcome("clarify", code="booking_existing_choice", text=(
            f"У вас уже есть бронь: {old_txt}. Новую — {cat['name']} × {qty}, {ru_date(merged['date'])} с {start[11:16]} до {end[11:16]} — "
            f"оформить вместо неё или дополнительно?"))
    replaced: list[dict] = []
    if others and choice == "replace":
        replaced = others[:1]  # the most recent active booking of this dialog
        for b in replaced:
            await db.reservations.update_one({"id": b["id"]}, {"$set": {"status": "cancelled", "updated_at": now_utc(), "cancel_reason": "replaced_by_client"}})
    try:
        booking = await bk.create_reservation(
            category=cat, quantity=qty, start=start, end=end, rules=rules, status=rules.get("default_status", "confirmed"),
            customer={**cust, "customer_id": conv["customer_id"], "channel": conv["channel"]}, conversation_id=conv["id"],
            source="ai", tariffs=tariffs, idempotency_key=f"bk:{dedupe}")
    except LockBusy:
        await _restore(replaced)
        raise Retry(1.5)
    except bk.BookingError as e:
        await _restore(replaced)  # new booking failed — the booking the client wanted to replace stays as it was
        return await _booking_failed(e, conv, cat, qty, start, end, merged, rules, categories, templates)
    return await _booking_done(booking, conv, cat, qty, start, end, merged, business, templates, replaced)


async def _late(conv, result, active, rules, templates, tariffs, now_local) -> Outcome:
    """Client is running late: hold the seat for `late_hold_minutes`, otherwise move the start (end stays) or hand off."""
    from datetime import datetime, timedelta
    from core.audit import audit
    now_s = bk.fmt(now_local)
    soon = [b for b in (active or []) if b["end_local"] > now_s and b["start_local"] <= bk.fmt(now_local + timedelta(hours=8))]
    if not soon:
        return Outcome("handoff", reason="Клиент сообщает об опоздании, но активной брони в этом диалоге нет", code="late_no_booking")
    b = min(soon, key=lambda x: x["start_local"])
    start = datetime.strptime(b["start_local"], bk.FMT)
    end = datetime.strptime(b["end_local"], bk.FMT)
    fmt = {"category": b["category_name"], "quantity": b["quantity"], "start": b["start_local"][11:16], "end": b["end_local"][11:16]}
    if not result.late_minutes:
        return Outcome("clarify", code="late_ask", text=render(templates.get("late_ask"), **fmt))
    now_naive = datetime.strptime(now_s, bk.FMT)
    eta = max(start, now_naive) + timedelta(minutes=int(result.late_minutes))
    hold = int(rules.get("late_hold_minutes", 15))
    hold_until = start + timedelta(minutes=hold)
    if eta <= hold_until:
        await db.reservations.update_one({"id": b["id"]}, {"$set": {"late_eta": bk.fmt(eta), "updated_at": now_utc()}})
        await audit("booking.late", f"Клиент опаздывает к {eta:%H:%M}, бронь {b['category_name']} {b['start_local'][11:16]} удерживается",
                    actor="ai", details={"reservation_id": b["id"], "conversation_id": conv["id"]})
        return Outcome("reply", code="late_ok", booking=b,
                       text=render(templates.get("late_ok"), eta=f"{eta:%H:%M}", hold_until=f"{hold_until:%H:%M}", **fmt))
    step = int(rules.get("slot_step_minutes", 30)) or 30
    mins = eta.hour * 60 + eta.minute
    new_start = eta + timedelta(minutes=(-mins) % step)  # round the new start up to the slot step
    left = int((end - new_start).total_seconds() // 60)
    if rules.get("late_policy", "shift") == "shift" and left >= int(rules.get("min_duration_minutes", 30)):
        upd = {"start_local": bk.fmt(new_start), "duration_minutes": left, "original_start_local": b.get("original_start_local") or b["start_local"],
               "late_eta": bk.fmt(eta), "updated_at": now_utc()}
        total = bk.estimate_total(b["category_id"], b["quantity"], left, tariffs, bk.fmt(new_start))
        if total is not None:
            upd["estimated_total"] = total
        # shrinking an interval inside the old one can never exceed capacity, so no availability re-check is needed
        await db.reservations.update_one({"id": b["id"]}, {"$set": upd})
        await audit("booking.late", f"Начало брони {b['category_name']} сдвинуто {b['start_local'][11:16]} → {new_start:%H:%M} (опоздание)",
                    actor="ai", details={"reservation_id": b["id"], "conversation_id": conv["id"]})
        return Outcome("reply", code="late_shifted", booking={**b, **upd},
                       text=render(templates.get("late_shifted"), **{**fmt, "start": f"{new_start:%H:%M}"}))
    return Outcome("handoff", code="late_over_hold",
                   reason=f"Клиент опаздывает на {result.late_minutes} мин (бронь {b['category_name']} × {b['quantity']} в {b['start_local'][11:16]}), "
                          f"это больше допустимых {hold} мин")


async def _restore(replaced: list[dict]) -> None:
    for b in replaced:
        await db.reservations.update_one({"id": b["id"]}, {"$set": {"status": b["status"], "updated_at": now_utc()}, "$unset": {"cancel_reason": ""}})


async def _booking_failed(e, conv, cat, qty, start, end, merged, rules, categories, templates) -> Outcome:
    if True:  # noqa: SIM108 — keeps the original block indentation
        fmt = dict(category=cat["name"], quantity=qty, date=ru_date(merged["date"]), start=start[11:16], end=end[11:16])
        if e.code == "unavailable" or e.code == "capacity":
            alt = await bk.find_alternatives(cat, qty, start, end, rules, categories)
            parts = []
            if alt["times"]:
                parts.append(" Свободное время для этой категории: " + ", ".join(alt["times"]) + ".")
            if alt["categories"]:
                parts.append(" Доступно в то же время: " + ", ".join(f"{c['name']} (свободно {c['free']})" for c in alt["categories"]) + ".")
            await db.conversations.update_one({"id": conv["id"]}, {"$set": {"offered": {"for": fmt, **alt}}})
            return Outcome("unavailable", text=render(templates.get("booking_unavailable"), free=alt["free_now"],
                                                      alternatives="".join(parts), **fmt), code="unavailable")
        reason = e.message.lower()
        if e.code == "hours":
            fit = bk.fit_in_hours(start, rules)
            if fit and fit["minutes"] >= int(rules.get("min_duration_minutes", 30)):
                hrs = fit["minutes"] / 60
                hrs_txt = f"{hrs:g} ч" if hrs != int(hrs) else f"{int(hrs)} ч"
                merged.pop("duration_minutes", None)
                await db.conversations.update_one({"id": conv["id"]}, {"$set": {"booking_draft": merged, "offered": {
                    "for": fmt, "fit_until_close": {"start_time": start[11:16], "end_time": fit["close"][11:16],
                                                    "duration_minutes": fit["minutes"]}}}})
                return Outcome("clarify", code="booking_hours_fit", text=(
                    f"Клуб закрывается в {fit['close'][11:16]}, поэтому до {end[11:16]} не получится. "
                    f"Могу забронировать {cat['name']} × {qty} с {start[11:16]} до {fit['close'][11:16]} ({hrs_txt}) — оформить?"))
            day_h = bk.hours_for(merged["date"], rules)
            reason += f" (в этот день клуб работает {day_h[0][11:16]}–{day_h[1][11:16]})" if day_h else " (в этот день клуб закрыт)"
            merged.pop("start_time", None)
        elif e.code in ("past", "too_far"):
            merged.pop("date", None)
            merged.pop("start_time", None)
        elif e.code.startswith("duration"):
            merged.pop("duration_minutes", None)
        await db.conversations.update_one({"id": conv["id"]}, {"$set": {"booking_draft": merged}})
        return Outcome("clarify", text=render(templates.get("booking_invalid"), reason=reason, **fmt), code=f"booking_{e.code}")


async def _booking_done(booking, conv, cat, qty, start, end, merged, business, templates, replaced) -> Outcome:
    total_line = f" Ориентировочная стоимость: {fmt_money(booking['estimated_total'], business)}." if booking.get("estimated_total") else ""
    tpl = templates.get("booking_confirmed") if booking["status"] == "confirmed" else templates.get("booking_pending")
    total_row = f"\n💶 Ориентировочно: {fmt_money(booking['estimated_total'], business)}" if booking.get("estimated_total") else ""
    text = render(tpl, category=cat["name"], quantity=qty, date=ru_date(merged["date"]), start=start[11:16],
                  end=end[11:16], total_line=total_line, total_row=total_row)
    if replaced:
        b = replaced[0]
        text = f"Предыдущую бронь ({b['category_name']} × {b['quantity']}, {b['start_local'][11:16]}–{b['end_local'][11:16]}) отменил. {text}"
    await db.conversations.update_one({"id": conv["id"]}, {"$set": {"booking_draft": {}, "offered": None, "last_booking_id": booking["id"]}})
    from core.audit import audit
    for b in replaced:
        await audit("booking.status", f"Бронь {b['category_name']} {b['start_local'].replace('T', ' ')}: заменена клиентом", actor="ai",
                    details={"reservation_id": b["id"], "conversation_id": conv["id"]})
    await audit("booking.created", f"Бронь: {cat['name']} × {qty}, {start.replace('T', ' ')}–{end[11:16]}", actor="ai",
                details={"reservation_id": booking["id"], "conversation_id": conv["id"]})
    if booking["status"] == "pending":
        from services.bookings import confirm
        last = await db.messages.find_one({"conversation_id": conv["id"], "direction": "in"}, {"_id": 0, "text": 1}, sort=[("created_at", -1)])
        await confirm.notify_staff(booking, "new", (last or {}).get("text") or "")
    for b in replaced:
        if b.get("tg_message_id"):
            from services.bookings import confirm
            await confirm.notify_staff({**b, "status": "cancelled", "cancel_reason": "client"}, "update")
    return Outcome("booking", text=text, booking=booking, code="booking_created")


async def process_conversation(conversation_id: str) -> None:
    from core.locks import lease
    try:
        async with lease(f"conv:{conversation_id}", wait=0.5, ttl=120):
            await _process(conversation_id)
    except LockBusy:
        raise Retry(2.0)


async def _auto_resume_if_stale(conv: dict) -> bool:
    """A handed-off chat goes back to AI when staff have been silent for `auto_resume_hours` and the client writes again
    (e.g. returns the next day). 0 disables it."""
    risk = await settings_store.get("risk")
    hours = float(risk.get("auto_resume_hours", 12) or 0)
    if hours <= 0:
        return False
    last_human = await db.messages.find_one({"conversation_id": conv["id"], "direction": "out", "sender": "human"},
                                            {"_id": 0, "created_at": 1}, sort=[("created_at", -1)])
    marks = [t for t in (conv.get("status_changed_at"), (last_human or {}).get("created_at")) if t]
    last = max(marks) if marks else None
    if last is None:
        return False
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    if (now_utc() - last).total_seconds() < hours * 3600:
        return False
    await db.conversations.update_one({"id": conv["id"]}, {"$set": {
        "status": cs.AUTO, "handoff": None, "clarify_count": 0, "assignee": None,
        "status_changed_at": now_utc(), "status_changed_by": "system"}})
    from core.audit import audit
    await audit("conversation.status", f"Диалог вернулся к AI: сотрудники не отвечали {hours:g} ч, клиент написал снова",
                actor="system", details={"conversation_id": conv["id"]})
    return True


async def _process(conversation_id: str) -> None:
    conv = await db.conversations.find_one({"id": conversation_id}, {"_id": 0})
    if not conv:
        return
    pending = await db.messages.find({"conversation_id": conversation_id, "direction": "in", "processing": "pending"},
                                     {"_id": 0}).sort("created_at", 1).to_list(50)
    if not pending:
        return
    ids = [m["id"] for m in pending]

    async def mark(state: str, **extra):
        await db.messages.update_many({"id": {"$in": ids}}, {"$set": {"processing": state, "processed_at": now_utc(), **extra}})

    if conv["status"] != cs.AUTO:
        if not await _auto_resume_if_stale(conv):
            await mark("skipped", skip_reason="manual_mode")
            return
        conv = await db.conversations.find_one({"id": conversation_id}, {"_id": 0})
    ai = await settings_store.get("ai")
    if not ai.get("auto_reply_enabled", True):
        await mark("skipped", skip_reason="auto_reply_disabled")
        return
    if conv["channel"] == "instagram":
        ig = await settings_store.get("instagram")
        if not ig.get("enabled", True):
            await mark("skipped", skip_reason="instagram_disabled")
            return

    dedupe = pending[-1]["id"]
    texts = [m["text"] for m in pending if m.get("text")]
    run_id = new_id()
    if not texts:
        risk = await settings_store.get("risk")
        templates = await settings_store.get("templates")
        outcome = Outcome("handoff", reason="Вложение без текста", code="attachment") if risk["handoff_on"].get("attachment") \
            else Outcome("reply", text=templates.get("attachment", ""), code="attachment")
        trace = {"texts": []}
    else:
        outcome, trace = await decide(conv, texts, dedupe)

    # status may have changed while the model was thinking: never answer over a human
    fresh = await db.conversations.find_one({"id": conversation_id}, {"_id": 0})
    if fresh["status"] != cs.AUTO:
        outcome = Outcome("skip", reason="Диалог перешёл в ручной режим во время обработки", code="manual_mode")

    await db.ai_runs.insert_one({"id": run_id, "conversation_id": conversation_id, "message_ids": ids,
                                 "outcome": outcome.dict(), "trace": trace, "created_at": now_utc()})
    await mark("processed", ai_run_id=run_id, outcome=outcome.kind)

    if outcome.kind == "skip":
        return
    if outcome.kind == "handoff":
        collected = {k: v for k, v in (fresh.get("booking_draft") or {}).items() if v is not None}
        if collected.get("category"):
            cat = await db.resource_categories.find_one({"id": collected["category"]}, {"_id": 0, "name": 1})
            collected["category"] = (cat or {}).get("name", collected["category"])
        await cs.handoff(fresh, reason=outcome.reason, code=outcome.code, last_message="\n".join(texts) or "[вложение]",
                         collected=collected, dedupe_key=f"run:{dedupe}")
        return

    text = outcome.text
    first = not await db.messages.find_one({"conversation_id": conversation_id, "direction": "out", "sender": "ai"})
    if first and ai.get("greet_first_message"):
        templates = await settings_store.get("templates")
        business = await settings_store.get("business")
        greet = render(templates.get("greeting"), manager_name=ai.get("manager_name", ""),
                       club_name=business.get("club_name") or business.get("business_name") or "клуба")
        if greet and not text.lower().startswith(("здравствуйте", "добрый", "привет", "hello", "hi", "hey", "good ")):
            text = f"{greet} {text}"
    # only count clarifications caused by misunderstanding; rule checks (hours, past, capacity) are not the client's ambiguity
    system_check = (outcome.code or "").startswith(("booking_", "unavailable", "bad_date", "late_"))
    inc = {"clarify_count": 1} if outcome.kind in ("clarify", "unavailable") and not system_check else {}
    reset = {"clarify_count": 0} if outcome.kind in ("reply", "booking") else {}
    if inc:
        await db.conversations.update_one({"id": conversation_id}, {"$inc": inc})
    if reset:
        await db.conversations.update_one({"id": conversation_id}, {"$set": reset})
    await cs.queue_outbound(fresh, text, sender="ai", kind=outcome.kind, dedupe_key=f"reply:{dedupe}",
                            meta={"ai_run_id": run_id, "booking_id": (outcome.booking or {}).get("id")})
